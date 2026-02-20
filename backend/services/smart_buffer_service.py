# -*- coding: utf-8 -*-
"""
Smart Buffer Service - Wrapper para el Armador de Cargues
=========================================================
Expone la funcionalidad del módulo smart_buffer como servicio
reutilizable en la API de la web SmartBending.

Incluye:
  - run()    : Ejecución completa del algoritmo de armado de cargues.
  - reject() : Registro del rechazo de piezas → persiste en Rechazos_Buffer.xlsx
               (dinámico) y en Rechazos_buffer_hist.xlsx (histórico permanente).
  - enable() : Re-habilita una pieza rechazada → la elimina del activo y añade
               entrada al histórico con timestamp de habilitación.
  - reset()  : Limpieza del estado de sesión actual.

Archivos de persistencia:
  - Rechazos_Buffer.xlsx      : Estado dinámico – solo piezas actualmente rechazadas.
  - Rechazos_buffer_hist.xlsx : Log histórico permanente con todos los eventos.
"""

import os
from datetime import datetime
from typing import Optional, Dict, Any, List

import pandas as pd

from backend.smart_buffer.armador_cargues import ejecutar_armado

# ─── Rutas de archivos ────────────────────────────────────────────────────────
_MODULE_DIR   = os.path.dirname(os.path.abspath(__file__))
_XLSX_DB_DIR  = os.path.join(_MODULE_DIR, "..", "smart_buffer", "xlsx_db")
RECHAZOS_XLSX = os.path.join(_XLSX_DB_DIR, "Rechazos_Buffer.xlsx")
HIST_XLSX     = os.path.join(_XLSX_DB_DIR, "Rechazos_buffer_hist.xlsx")

# ─── Esquemas de columnas ─────────────────────────────────────────────────────

# Rechazos_Buffer.xlsx  →  estado dinámico (solo rechazos activos)
RECHAZOS_COLUMNS = [
    "Timestamp_Rechazo",    # Fecha y hora en que se rechazó la pieza
    "Orden",
    "Vehiculo",
    "Tipo_Pieza",
    "Color_TOC",
    "Motivo_Pieza",
    "Comentario_General",
    "Carro_ID",
    "ID_Cargue",
    "Horno",
    "Tipo_Rechazo",         # TOTAL | PARCIAL
    "Posicion",
    "Nivel",
    "Molde",
    "Composicion",
    "Set_Area",
]

# Rechazos_buffer_hist.xlsx  →  histórico permanente (rechazos + habilitaciones)
HIST_COLUMNS = [
    "Timestamp_Evento",     # Fecha y hora del evento (rechazo O habilitación)
    "Tipo_Evento",          # RECHAZO | HABILITACION
    "Orden",
    "Vehiculo",
    "Tipo_Pieza",
    "Color_TOC",
    "Motivo_Pieza",
    "Comentario_General",
    "Timestamp_Rechazo",    # Timestamp original del rechazo (para habilitaciones)
    "Carro_ID",
    "ID_Cargue",
    "Horno",
    "Tipo_Rechazo",
    "Nivel",
    "Molde",
    "Composicion",
    "Set_Area",
]


class SmartBufferService:
    """
    Servicio singleton que encapsula la lógica del armador de cargues.
    Mantiene estado de sesión con exclusiones y datos enriquecidos por pieza.
    """

    def __init__(self):
        self.excluded_ordenes: set = set()
        self.rejection_log: List[Dict] = []
        # Caché de metadatos por orden → para usar en enable()
        self._pieza_meta: Dict[str, Dict] = {}

    # ─────────────────────────────────────────────────────────────
    # Operaciones principales
    # ─────────────────────────────────────────────────────────────

    def run(self) -> Dict[str, Any]:
        """
        Ejecuta el proceso completo de armado respetando exclusiones actuales.
        """
        result = ejecutar_armado(excluded_ordenes=self.excluded_ordenes)
        result["log_rechazos"]     = self.rejection_log
        result["piezas_excluidas"] = self._build_excluded_list()
        return result

    def reject(
        self,
        carro_id: int,
        id_cargue: int,
        horno: str,
        comentario_general: str,
        piezas_cargue: List[Dict],
        piezas_rechazadas: List[Dict],
    ) -> Dict[str, Any]:
        """
        Registra el rechazo de piezas, actualiza Rechazos_Buffer.xlsx (dinámico)
        y Rechazos_buffer_hist.xlsx (histórico), y re-ejecuta el armado.
        """
        timestamp = datetime.now()
        ordenes_rechazadas = {p["orden"] for p in piezas_rechazadas}
        tipo_rechazo = "TOTAL" if not piezas_rechazadas else "PARCIAL"

        # Determinar qué órdenes excluir
        if tipo_rechazo == "TOTAL":
            ordenes_a_excluir = {
                str(p["orden"]) for p in piezas_cargue if p.get("orden")
            }
        else:
            ordenes_a_excluir = {str(o) for o in ordenes_rechazadas}

        for orden in ordenes_a_excluir:
            self.excluded_ordenes.add(orden)

        motivos = {p["orden"]: p.get("motivo", "") for p in piezas_rechazadas}

        # Construir metadatos enriquecidos por pieza rechazada
        pieza_map = {str(p["orden"]): p for p in piezas_cargue if p.get("orden")}

        for orden in ordenes_a_excluir:
            pieza = pieza_map.get(orden, {})
            self._pieza_meta[orden] = {
                "timestamp_rechazo": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "orden":             orden,
                "vehiculo":          pieza.get("vehiculo", ""),
                "tipo_pieza":        pieza.get("tipo", ""),
                "color_toc":         pieza.get("color_toc", ""),
                "motivo_pieza":      motivos.get(orden, ""),
                "comentario_general": comentario_general,
                "carro_id":          carro_id,
                "id_cargue":         id_cargue,
                "horno":             horno,
                "tipo_rechazo":      tipo_rechazo,
                "posicion":          pieza.get("posicion", ""),
                "nivel":             pieza.get("nivel", ""),
                "molde":             pieza.get("molde", ""),
                "composicion":       pieza.get("composicion", ""),
                "set_area":          pieza.get("set_area", ""),
            }

        # Log en memoria
        log_entry = {
            "timestamp":         timestamp.isoformat(),
            "carro_id":          carro_id,
            "id_cargue":         id_cargue,
            "horno":             horno,
            "tipo_rechazo":      tipo_rechazo,
            "comentario_general": comentario_general,
            "piezas_rechazadas": [
                {
                    "orden":  o,
                    "motivo": motivos.get(o, ""),
                    **{k: self._pieza_meta[o].get(k, "")
                       for k in ("vehiculo", "tipo_pieza", "color_toc")}
                }
                for o in ordenes_a_excluir
            ],
        }
        self.rejection_log.append(log_entry)

        # Persistir en Excel
        try:
            self._write_rechazos_xlsx()
            self._append_hist(
                tipo_evento="RECHAZO",
                ordenes=ordenes_a_excluir,
                timestamp_evento=timestamp,
                timestamp_rechazo=timestamp,
            )
        except Exception as e:
            print(f"⚠️  Error escribiendo Excel de rechazos: {e}")

        result = ejecutar_armado(excluded_ordenes=self.excluded_ordenes)
        result["log_rechazos"]     = self.rejection_log
        result["piezas_excluidas"] = self._build_excluded_list()
        return result

    def enable(self, orden: str) -> Dict[str, Any]:
        """
        Re-habilita una pieza previamente rechazada.
        - Elimina de excluded_ordenes y _pieza_meta
        - Actualiza Rechazos_Buffer.xlsx dinámico (la quita)
        - Agrega entrada HABILITACION al histórico
        - Re-ejecuta el armado incluyendo la pieza
        """
        orden = str(orden)
        meta  = self._pieza_meta.get(orden, {})
        ts_rechazo = meta.get("timestamp_rechazo", "")
        ts_ahora   = datetime.now()

        self.excluded_ordenes.discard(orden)
        self._pieza_meta.pop(orden, None)

        # Limpiar del log en memoria (eliminar esa orden de piezas_rechazadas)
        for entry in self.rejection_log:
            entry["piezas_rechazadas"] = [
                p for p in entry.get("piezas_rechazadas", [])
                if str(p.get("orden")) != orden
            ]

        try:
            self._write_rechazos_xlsx()
            self._append_hist(
                tipo_evento="HABILITACION",
                ordenes={orden},
                timestamp_evento=ts_ahora,
                timestamp_rechazo=None,
                ts_rechazo_str=ts_rechazo,
                meta_override=meta,
            )
        except Exception as e:
            print(f"⚠️  Error actualizando Excel en habilitación: {e}")

        result = ejecutar_armado(excluded_ordenes=self.excluded_ordenes)
        result["log_rechazos"]     = self.rejection_log
        result["piezas_excluidas"] = self._build_excluded_list()
        return result

    def reset(self) -> None:
        """Limpia estado de sesión (exclusiones, log y metadatos)."""
        self.excluded_ordenes.clear()
        self.rejection_log.clear()
        self._pieza_meta.clear()
        print("ℹ️  Estado de sesión de Buffer Smart reiniciado.")

    # ─────────────────────────────────────────────────────────────
    # Helpers
    # ─────────────────────────────────────────────────────────────

    def _build_excluded_list(self) -> List[Dict]:
        """Lista de piezas excluidas actualmente con metadatos para la UI."""
        result = []
        for orden in self.excluded_ordenes:
            meta = self._pieza_meta.get(orden, {})
            result.append({
                "orden":              orden,
                "vehiculo":           meta.get("vehiculo", ""),
                "tipo_pieza":         meta.get("tipo_pieza", ""),
                "color_toc":          meta.get("color_toc", ""),
                "motivo_pieza":       meta.get("motivo_pieza", ""),
                "comentario_general": meta.get("comentario_general", ""),
                "timestamp_rechazo":  meta.get("timestamp_rechazo", ""),
            })
        return sorted(result, key=lambda x: x["timestamp_rechazo"], reverse=True)

    # ─────────────────────────────────────────────────────────────
    # Persistencia en Excel
    # ─────────────────────────────────────────────────────────────

    def _write_rechazos_xlsx(self) -> None:
        """
        Reescribe Rechazos_Buffer.xlsx con el estado actual de exclusiones.
        (archivo dinámico — refleja solo las piezas actualmente rechazadas)
        """
        os.makedirs(_XLSX_DB_DIR, exist_ok=True)
        filas = []
        for orden in self.excluded_ordenes:
            m = self._pieza_meta.get(orden, {})
            filas.append({
                "Timestamp_Rechazo":  m.get("timestamp_rechazo", ""),
                "Orden":              orden,
                "Vehiculo":           m.get("vehiculo", ""),
                "Tipo_Pieza":         m.get("tipo_pieza", ""),
                "Color_TOC":          m.get("color_toc", ""),
                "Motivo_Pieza":       m.get("motivo_pieza", ""),
                "Comentario_General": m.get("comentario_general", ""),
                "Carro_ID":           m.get("carro_id", ""),
                "ID_Cargue":          m.get("id_cargue", ""),
                "Horno":              m.get("horno", ""),
                "Tipo_Rechazo":       m.get("tipo_rechazo", ""),
                "Posicion":           m.get("posicion", ""),
                "Nivel":              m.get("nivel", ""),
                "Molde":              m.get("molde", ""),
                "Composicion":        m.get("composicion", ""),
                "Set_Area":           m.get("set_area", ""),
            })

        df = pd.DataFrame(filas, columns=RECHAZOS_COLUMNS)
        df.to_excel(RECHAZOS_XLSX, index=False)
        print(f"✅  Rechazos_Buffer.xlsx actualizado ({len(filas)} piezas rechazadas activas)")

    def _append_hist(
        self,
        tipo_evento: str,
        ordenes: set,
        timestamp_evento: datetime,
        timestamp_rechazo,
        ts_rechazo_str: str = "",
        meta_override: Dict = None,
    ) -> None:
        """
        Agrega filas al histórico permanente Rechazos_buffer_hist.xlsx.
        """
        os.makedirs(_XLSX_DB_DIR, exist_ok=True)
        ts_evento_str  = timestamp_evento.strftime("%Y-%m-%d %H:%M:%S")
        ts_rechazo_col = (
            timestamp_rechazo.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(timestamp_rechazo, datetime)
            else ts_rechazo_str
        )

        filas = []
        for orden in ordenes:
            m = meta_override if meta_override else self._pieza_meta.get(orden, {})
            filas.append({
                "Timestamp_Evento":   ts_evento_str,
                "Tipo_Evento":        tipo_evento,
                "Orden":              orden,
                "Vehiculo":           m.get("vehiculo", ""),
                "Tipo_Pieza":         m.get("tipo_pieza", ""),
                "Color_TOC":          m.get("color_toc", ""),
                "Motivo_Pieza":       m.get("motivo_pieza", ""),
                "Comentario_General": m.get("comentario_general", ""),
                "Timestamp_Rechazo":  ts_rechazo_col,
                "Carro_ID":           m.get("carro_id", ""),
                "ID_Cargue":          m.get("id_cargue", ""),
                "Horno":              m.get("horno", ""),
                "Tipo_Rechazo":       m.get("tipo_rechazo", ""),
                "Nivel":              m.get("nivel", ""),
                "Molde":              m.get("molde", ""),
                "Composicion":        m.get("composicion", ""),
                "Set_Area":           m.get("set_area", ""),
            })

        df_nuevo = pd.DataFrame(filas, columns=HIST_COLUMNS)

        if os.path.exists(HIST_XLSX):
            df_existente = pd.read_excel(HIST_XLSX)
            df_final = pd.concat([df_existente, df_nuevo], ignore_index=True)
        else:
            df_final = df_nuevo

        df_final.to_excel(HIST_XLSX, index=False)
        print(f"✅  Rechazos_buffer_hist.xlsx: evento '{tipo_evento}' registrado ({len(filas)} órdenes)")


# ─────────────────────────────────────────────────────────────
# Singleton
# ─────────────────────────────────────────────────────────────

_smart_buffer_service: Optional[SmartBufferService] = None


def get_smart_buffer_service() -> SmartBufferService:
    """Obtiene la instancia singleton del servicio."""
    global _smart_buffer_service
    if _smart_buffer_service is None:
        _smart_buffer_service = SmartBufferService()
    return _smart_buffer_service
