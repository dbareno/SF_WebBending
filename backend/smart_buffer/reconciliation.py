# -*- coding: utf-8 -*-
"""
Conciliación de Datos de Hornos
=================================
Módulo independiente dentro del ecosistema Smart Buffer.

Cruza información entre:
  - Origen A (Referencia): VW_CAMBIOESTADO  — Base comercial (SAP)
  - Origen B (Validación): SF_Cargue_SAP_Hornos — Power App (SmartFactory)

Identifica piezas ENTH/APROBADO que están en A pero NO en B,
asignándoles el turno correspondiente para retroalimentación al equipo.
"""

from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
import pandas as pd
import pyodbc

from backend.config import db_configs
from backend.utils.logger import system_logger
from backend.services.shifts_service import _get_logical_day_boundaries


# ─────────────────────────────────────────────────────────────────────────────
# Helpers de conexión
# ─────────────────────────────────────────────────────────────────────────────

def _build_conn_str(config_obj) -> str:
    """Construye una cadena de conexión pyodbc para un SQLServerConfig dado."""
    driver = config_obj.DRIVER
    import platform
    if platform.system() != "Windows" and driver == "SQL Server":
        driver = "ODBC Driver 18 for SQL Server"
    return (
        f"Driver={{{driver}}};"
        f"Server={config_obj.SERVER};"
        f"Database={config_obj.DB};"
        f"UID={config_obj.USER};"
        f"PWD={config_obj.PASSWORD};"
        "TrustServerCertificate=yes;"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Servicio principal
# ─────────────────────────────────────────────────────────────────────────────

class HornosReconciliationService:
    """
    Servicio de conciliación de piezas de hornos.
    No depende de SmartBufferService ni de ArmadorCargues.
    """

    def get_reconciliation(self, start_date_str: Optional[str] = None, end_date_str: Optional[str] = None) -> Dict[str, Any]:
        """
        Ejecuta la conciliación para un día lógico o rango de días lógicos.

        Args:
            start_date_str: Fecha inicial en formato 'YYYY-MM-DD'. Si es None, usa hoy.
            end_date_str: Fecha final en formato 'YYYY-MM-DD'. Si es None, usa start_date.

        Returns:
            Diccionario JSON-serializable con métricas y listado de excepciones.
        """
        if start_date_str:
            start_date = datetime.strptime(start_date_str, "%Y-%m-%d").date()
        else:
            start_date = datetime.now().date()
            
        if end_date_str:
            end_date = datetime.strptime(end_date_str, "%Y-%m-%d").date()
        else:
            end_date = start_date

        if end_date < start_date:
            end_date = start_date

        start_boundaries = _get_logical_day_boundaries(start_date)
        dia_inicio = start_boundaries["start"]
        
        end_boundaries = _get_logical_day_boundaries(end_date)
        dia_fin = end_boundaries["end"]
        
        all_shifts = []
        curr_date = start_date
        while curr_date <= end_date:
            bnd = _get_logical_day_boundaries(curr_date)
            for s in bnd["shifts"]:
                all_shifts.append(s)
            curr_date += timedelta(days=1)

        system_logger.info(
            f"[Conciliación Hornos] Rango lógico: {start_date} -> {end_date} "
            f"({dia_inicio.strftime('%Y-%m-%d %H:%M')} -> {dia_fin.strftime('%Y-%m-%d %H:%M')})"
        )

        # 2. Consultar Origen A (VW_CAMBIOESTADO — BD Comercial)
        df_a = self._query_origen_a(
            start_date=dia_inicio.date(),
            end_date=dia_fin.date(),
        )

        if df_a.empty:
            system_logger.warning("[Conciliación Hornos] Origen A sin registros para el rango.")
            return self._empty_response(start_date, end_date, dia_inicio, dia_fin, all_shifts)

        # 3. Combinar DATE_NOTIF + HRA_NOTIF en un solo datetime
        df_a["fecha_hora"] = pd.to_datetime(
            df_a["DATE_NOTIF"].astype(str) + " " + df_a["HRA_NOTIF"].astype(str),
            errors="coerce",
        )

        # Recorte fino dentro del día lógico (los bordes de fecha pueden incluir
        # registros de otros días lógicos si el turno T1 cruza la medianoche)
        mask_dia = (df_a["fecha_hora"] >= pd.Timestamp(dia_inicio)) & (
            df_a["fecha_hora"] < pd.Timestamp(dia_fin)
        )
        df_a = df_a[mask_dia].copy()

        if df_a.empty:
            return self._empty_response(start_date, end_date, dia_inicio, dia_fin, all_shifts)

        df_a["fecha_hora_fmt"] = df_a["fecha_hora"].dt.strftime("%Y-%m-%dT%H:%M:%S")

        # 4. Asignar turno a cada registro de Origen A
        df_a["turno"] = df_a["fecha_hora"].apply(
            lambda dt: self._assign_shift(dt, all_shifts)
        )

        # 5. Consultar Origen B (SF_Cargue_SAP_Hornos — BD SmartFactory)
        df_b = self._query_origen_b()  # solo columna 'Orden'

        # Normalizar claves para el join
        df_a["ORDEN"] = df_a["ORDEN"].astype(str).str.strip()
        if not df_b.empty:
            df_b["Orden"] = df_b["Orden"].astype(str).str.strip()
        else:
            df_b = pd.DataFrame(columns=["Orden"])

        # 6. Left Join: detectar qué OPs de A NO están en B
        df_merged = df_a.merge(
            df_b[["Orden"]],
            left_on="ORDEN",
            right_on="Orden",
            how="left",
            indicator=True,
        )

        df_excepciones = df_merged[df_merged["_merge"] == "left_only"]
        df_registrados = df_merged[df_merged["_merge"] == "both"]

        total_a      = len(df_merged)
        total_reg    = len(df_registrados)
        total_exc    = len(df_excepciones)
        pct          = round((total_reg / total_a * 100.0) if total_a > 0 else 100.0, 2)

        # 7. Resumen por turno
        resumen_por_turno = self._build_shift_summary(df_merged, all_shifts)

        # 8. Listado de excepciones
        excepciones = self._build_exceptions_list(df_excepciones)

        system_logger.info(
            f"[Conciliación Hornos] Total A={total_a}, Registrados={total_reg}, "
            f"Excepciones={total_exc}, Cumplimiento={pct}%"
        )

        return {
            "fecha_inicio": str(start_date),
            "fecha_fin": str(end_date),
            "dia_inicio": dia_inicio.strftime("%Y-%m-%dT%H:%M:%S"),
            "dia_fin": dia_fin.strftime("%Y-%m-%dT%H:%M:%S"),
            "total_origen_a": total_a,
            "total_registrados_en_b": total_reg,
            "cumplimiento_label": f"{total_reg} de {total_a} piezas registradas",
            "porcentaje_cumplimiento": pct,
            "resumen_por_turno": resumen_por_turno,
            "excepciones": excepciones,
        }

    # ── Consultas SQL ────────────────────────────────────────────────────────

    def _query_origen_a(self, start_date, end_date) -> pd.DataFrame:
        """Consulta VW_CAMBIOESTADO filtrando por fecha, CLV_MODEL=ENTH y TIPO_NOTIF=APROBADO."""
        query = """
            SELECT EMPLEADO, TXT_MATERIAL, ORDEN, HORNO, DATE_NOTIF, HRA_NOTIF
            FROM [dbo].[VW_CAMBIOESTADO]
            WHERE DATE_NOTIF >= CAST(? AS DATE)
              AND DATE_NOTIF <= CAST(? AS DATE)
              AND CLV_MODEL  = 'ENTH'
              AND TIPO_NOTIF = 'APROBADO'
        """
        try:
            # Convertir dates a string YYYY-MM-DD para evitar errores de pyodbc SQLBindParameter
            sd_str = start_date.strftime("%Y-%m-%d") if hasattr(start_date, 'strftime') else str(start_date)
            ed_str = end_date.strftime("%Y-%m-%d") if hasattr(end_date, 'strftime') else str(end_date)

            with pyodbc.connect(_build_conn_str(db_configs.comercial)) as conn:
                df = pd.read_sql(query, conn, params=(sd_str, ed_str))
            system_logger.info(f"[Conciliación] Origen A: {len(df)} registros encontrados.")
            return df
        except Exception as e:
            system_logger.error(f"[Conciliación] Error consultando Origen A: {e}", exc_info=True)
            return pd.DataFrame()

    def _query_origen_b(self) -> pd.DataFrame:
        """Carga la columna Orden completa de SF_Cargue_SAP_Hornos."""
        query = "SELECT Orden FROM [dbo].[SF_Cargue_SAP_Hornos]"
        try:
            with pyodbc.connect(_build_conn_str(db_configs.smartfactory)) as conn:
                df = pd.read_sql(query, conn)
            system_logger.info(f"[Conciliación] Origen B: {len(df)} registros encontrados.")
            return df
        except Exception as e:
            system_logger.error(f"[Conciliación] Error consultando Origen B: {e}", exc_info=True)
            return pd.DataFrame()

    # ── Helpers internos ─────────────────────────────────────────────────────

    @staticmethod
    def _assign_shift(dt_val, shifts: List[Dict]) -> str:
        """Devuelve el nombre del turno ('T1'/'T2'/'T3') al que pertenece dt_val."""
        if pd.isna(dt_val):
            return "Desconocido"
        ts = pd.Timestamp(dt_val)
        for s in shifts:
            if pd.Timestamp(s["inicio"]) <= ts < pd.Timestamp(s["fin"]):
                return s["turno"]
        return "Fuera de Rango"

    @staticmethod
    def _build_shift_summary(df_merged: pd.DataFrame, shifts: List[Dict]) -> List[Dict]:
        """Genera el resumen de cumplimiento desglosado por turno."""
        resumen = []
        turnos_del_dia = sorted({s["turno"] for s in shifts})
        for t in turnos_del_dia:
            df_t = df_merged[df_merged["turno"] == t]
            resumen.append({
                "turno": t,
                "total": len(df_t),
                "registrados": int((df_t["_merge"] == "both").sum()),
                "excepciones": int((df_t["_merge"] == "left_only").sum()),
            })
        return resumen

    @staticmethod
    def _build_exceptions_list(df_exc: pd.DataFrame) -> List[Dict]:
        """Convierte el DataFrame de excepciones a lista de dicts JSON-ready."""
        result = []
        for _, row in df_exc.iterrows():
            result.append({
                "empleado":     str(row["EMPLEADO"])     if pd.notna(row.get("EMPLEADO"))     else "",
                "txt_material": str(row["TXT_MATERIAL"]) if pd.notna(row.get("TXT_MATERIAL")) else "",
                "orden":        str(row["ORDEN"]),
                "horno":        str(row["HORNO"])        if pd.notna(row.get("HORNO"))        else "",
                "fecha_hora":   row.get("fecha_hora_fmt", ""),
                "turno":        row.get("turno", ""),
            })
        return result

    @staticmethod
    def _empty_response(start_date, end_date, dia_inicio, dia_fin, shifts) -> Dict[str, Any]:
        """Respuesta estándar cuando Origen A no tiene registros."""
        return {
            "fecha_inicio": str(start_date),
            "fecha_fin": str(end_date),
            "dia_inicio":   dia_inicio.strftime("%Y-%m-%dT%H:%M:%S"),
            "dia_fin":      dia_fin.strftime("%Y-%m-%dT%H:%M:%S"),
            "total_origen_a": 0,
            "total_registrados_en_b": 0,
            "cumplimiento_label": "0 de 0 piezas registradas",
            "porcentaje_cumplimiento": 100.0,
            "resumen_por_turno": [
                {"turno": s["turno"], "total": 0, "registrados": 0, "excepciones": 0}
                for s in shifts
            ],
            "excepciones": [],
        }


# ─────────────────────────────────────────────────────────────────────────────
# Singleton factory
# ─────────────────────────────────────────────────────────────────────────────

def get_hornos_reconciliation_service() -> HornosReconciliationService:
    """Retorna una instancia del servicio de conciliación (sin estado, stateless)."""
    return HornosReconciliationService()
