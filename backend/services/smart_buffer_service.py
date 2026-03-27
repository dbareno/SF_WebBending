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
import re
from datetime import datetime
from typing import Optional, Dict, Any, List

import pandas as pd

from backend.smart_buffer.armador_cargues import ejecutar_armado
from backend.services.pending_cargues_service import get_ordenes_pendientes
from backend.utils.time_utils import get_colombia_now

# ─── Rutas de archivos ────────────────────────────────────────────────────────
_MODULE_DIR   = os.path.dirname(os.path.abspath(__file__))
_XLSX_DB_DIR  = os.path.join(_MODULE_DIR, "..", "smart_buffer", "xlsx_db")
RECHAZOS_XLSX = os.path.join(_XLSX_DB_DIR, "Rechazos_Buffer.xlsx")
HIST_XLSX     = os.path.join(_XLSX_DB_DIR, "Historial_Decisiones_Cargues.xlsx")

# ─── Lista de operarios válidos ───────────────────────────────────────────────
_OPERARIOS_TXT = os.path.join(_XLSX_DB_DIR, "Lista ID_Operario.txt")


def cargar_operarios() -> Dict[str, str]:
    """
    Parsea Lista ID_Operario.txt con formato custom:
        {Código: 100723; Nombre: "CASTELLANOS CARDOZO NESTOR FABIAN"};
    Retorna {id_str: nombre}.
    """
    resultado: Dict[str, str] = {}
    if not os.path.exists(_OPERARIOS_TXT):
        print(f"⚠️  No se encontró el archivo de operarios: {_OPERARIOS_TXT}")
        return resultado
    try:
        with open(_OPERARIOS_TXT, "r", encoding="utf-8") as f:
            contenido = f.read()
        # Captura: {Código: <num>; Nombre: "<nombre>"}
        patron = re.compile(r'\{[Cc]ódigo:\s*(\d+)\s*;\s*[Nn]ombre:\s*"([^"]+)"\s*\}')
        for match in patron.finditer(contenido):
            id_op  = match.group(1).strip()
            nombre = match.group(2).strip()
            resultado[id_op] = nombre
        print(f"ℹ️  Operarios cargados: {len(resultado)}")
    except Exception as e:
        print(f"⚠️  Error cargando operarios: {e}")
    return resultado


# Cargado una sola vez al importar el módulo
OPERARIOS_VALIDOS: Dict[str, str] = cargar_operarios()


# ─── Esquemas de columnas ─────────────────────────────────────────────────────

# Rechazos_Buffer.xlsx  →  estado dinámico (solo rechazos activos)
RECHAZOS_COLUMNS = [
    "Timestamp_Rechazo",    # Fecha y hora en que se rechazó la pieza
    "UID_Instancia",        # ID único por cargue / decisión
    "Orden",
    "Vehiculo",
    "Tipo_Pieza",
    "Color_TOC",
    "Motivo_Pieza",
    "Comentario_General",
    "Categoria_Rechazo",    # HORNO_INCORRECTO | PIEZAS_INCOMPATIBLES | TIPO_CARGUE_INCORRECTO | PRIORIDAD_INCORRECTA | MOLDE_NO_DISPONIBLE | POSICION_INCORRECTA | PIEZA_FUERA_DE_ESTADO | DEFECTO_PIEZA | OTRO
    "Carro_ID",
    "ID_Cargue",
    "Nombre_Cargue",
    "Horno",
    "Tipo_Rechazo",         # TOTAL | PARCIAL
    "Posicion",
    "Nivel",
    "Molde",
    "Composicion",
    "Set_Area",
    "Score_Total",
    "Set_Area_Cargue",
    "TOC_Mix",
    "Espesores_Concat",     # Espesores de capas de vidrio, ej: "2.1,0.76,2.1"
    "Tipos_Concat",         # Tipos por capa, ej: "SL,SL,BORO"
    "Posiciones_Concat",    # Posiciones por capa, ej: "Ext,Int,Int"
    "ZFER",                 # Código de material SAP
    "Cliente",
    "Molde_Disponible",     # Cantidad de herramental
    "Ordenes_Cargue",       # Contexto: Órdenes hermanas
    "Vehiculos_Cargue",     # Contexto: Vehículos hermanos
    "Moldes_Disp_Cargue",   # Contexto: Disponibilidad herramental macro
]

# Historial_Decisiones_Cargues.xlsx  →  histórico permanente (rechazos + habilitaciones + aceptaciones)
HIST_COLUMNS = [
    "Timestamp_Evento",
    "Tipo_Evento",          # RECHAZO | HABILITACION | ACEPTACION
    "UID_Instancia",
    "Orden",
    "Vehiculo",
    "Tipo_Pieza",
    "Color_TOC",
    "Motivo_Pieza",
    "Comentario_General",
    "Categoria_Rechazo",
    "Timestamp_Rechazo",
    "Carro_ID",
    "ID_Cargue",
    "Nombre_Cargue",
    "Horno",
    "Tipo_Rechazo",
    "Posicion",
    "Nivel",
    "Molde",
    "Composicion",
    "Set_Area",
    "Score_Total",
    "Set_Area_Cargue",
    "TOC_Mix",
    "Espesores_Concat",
    "Tipos_Concat",
    "Posiciones_Concat",
    "ZFER",
    "Cliente",
    "Molde_Disponible",
    "Ordenes_Cargue",
    "Vehiculos_Cargue",
    "Moldes_Disp_Cargue",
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
        Ejecuta el proceso completo de armado respetando exclusiones actuales
        y deduplicando órdenes recién registradas (capa local + BD).
        """
        pendientes = get_ordenes_pendientes(incluir_db=True)
        # Combinamos las excluidas manualmente con las recién procesadas
        exclusiones_totales = self.excluded_ordenes.union(pendientes)
        
        result = ejecutar_armado(excluded_ordenes=exclusiones_totales)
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
        categoria_rechazo: str = None,
    ) -> Dict[str, Any]:
        """
        Registra el rechazo de piezas, actualiza Rechazos_Buffer.xlsx (dinámico)
        y Rechazos_buffer_hist.xlsx (histórico), y re-ejecuta el armado.
        """
        timestamp = get_colombia_now()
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

        # ── Campos de resumen del cargue completo (desde el JSON serializado) ──
        piezas_pos = list(pieza_map.values())
        set_area_cargue = sum(p.get("set_area", 0.0) or 0.0 for p in piezas_pos)
        toc_mix = ",".join(str(p.get("color_toc", "")) for p in piezas_pos)
        score_total = None   # to_dict() no expone score aún; se rellenará cuando se agregue

        ordenes_cargue = ",".join(str(p.get("orden", "")) for p in piezas_pos)
        vehiculos_cargue = ",".join(str(p.get("vehiculo", "")) for p in piezas_pos)
        moldes_disp_cargue = ",".join(str(p.get("molde_disponible", 0)) for p in piezas_pos)

        for orden in ordenes_a_excluir:
            pieza = pieza_map.get(orden, {})
            self._pieza_meta[orden] = {
                "timestamp_rechazo":  timestamp.strftime("%Y-%m-%d %H:%M:%S"),
                "orden":              orden,
                "vehiculo":           pieza.get("vehiculo", ""),
                "tipo_pieza":         pieza.get("tipo", ""),
                "color_toc":          pieza.get("color_toc", ""),
                "motivo_pieza":       motivos.get(orden, ""),
                "comentario_general": comentario_general,
                "categoria_rechazo":  categoria_rechazo or "",
                "carro_id":           carro_id,
                "id_cargue":          id_cargue,
                "horno":              horno,
                "tipo_rechazo":       tipo_rechazo,
                "posicion":           "TODAS" if tipo_rechazo == "TOTAL" else pieza.get("posicion", ""),
                "nivel":              pieza.get("nivel", ""),
                "molde":              pieza.get("molde_curvado", pieza.get("molde", "")),
                "composicion":        pieza.get("composicion", ""),
                "set_area":           pieza.get("set_area", ""),
                "score_total":        score_total,
                "set_area_cargue":    set_area_cargue,
                "toc_mix":            toc_mix,
                # Campos invisibles para retroalimentación
                "espesores_concat":   pieza.get("espesores_concat", ""),
                "tipos_concat":       pieza.get("tipos_concat", ""),
                "posiciones_concat":  pieza.get("posiciones_concat", ""),
                "zfer":               pieza.get("zfer", ""),
                "cliente":            pieza.get("cliente", ""),
                "molde_disponible":   pieza.get("molde_disponible", 0),
                "ordenes_cargue":     ordenes_cargue,
                "vehiculos_cargue":   vehiculos_cargue,
                "moldes_disp_cargue": moldes_disp_cargue,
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
        meta  = self._pieza_meta.get(orden, {})\
        
        return self.enable_batch([orden])

    def enable_batch(self, ordenes: List[str]) -> Dict[str, Any]:
        """
        Re-habilita una o varias piezas previamente rechazadas en una sola operación.
        - Elimina cada orden de excluded_ordenes y _pieza_meta
        - Actualiza Rechazos_Buffer.xlsx una sola vez al final
        - Registra UN evento HABILITACION masivo en el histórico con todas las órdenes
        - Re-ejecuta el armado una sola vez incluyendo las piezas restauradas
        """
        ts_ahora = get_colombia_now()
        meta_mapping: Dict[str, Dict] = {}

        for orden in ordenes:
            orden = str(orden)
            meta = self._pieza_meta.get(orden, {})
            meta_mapping[orden] = dict(meta)  # guardar snapshot antes de borrar

            self.excluded_ordenes.discard(orden)
            self._pieza_meta.pop(orden, None)

            # Limpiar del log en memoria
            for entry in self.rejection_log:
                entry["piezas_rechazadas"] = [
                    p for p in entry.get("piezas_rechazadas", [])
                    if str(p.get("orden")) != orden
                ]

        try:
            self._write_rechazos_xlsx()
            self._append_hist(
                tipo_evento="HABILITACION",
                ordenes=set(meta_mapping.keys()),
                timestamp_evento=ts_ahora,
                timestamp_rechazo=None,
                meta_mapping=meta_mapping,
            )
        except Exception as e:
            print(f"⚠️  Error actualizando Excel en habilitación masiva: {e}")

        result = ejecutar_armado(excluded_ordenes=self.excluded_ordenes)
        result["log_rechazos"]     = self.rejection_log
        result["piezas_excluidas"] = self._build_excluded_list()
        return result


    def accept_cargue(
        self,
        carro_id: int,
        id_cargue: int,
        horno: str,
        piezas_cargue: List[Dict],
    ) -> Dict[str, Any]:
        """
        Registra la aceptación total de un cargue propuesto.
        """
        ts_ahora = get_colombia_now()
        ordenes = {str(p["orden"]) for p in piezas_cargue if p.get("orden")}

        piezas_pos = piezas_cargue
        set_area_cargue = sum(p.get("set_area", 0.0) or 0.0 for p in piezas_pos)
        toc_mix = ",".join(str(p.get("color_toc", "")) for p in piezas_pos)
        ordenes_cargue = ",".join(str(p.get("orden", "")) for p in piezas_pos)
        vehiculos_cargue = ",".join(str(p.get("vehiculo", "")) for p in piezas_pos)
        moldes_disp_cargue = ",".join(str(p.get("molde_disponible", 0)) for p in piezas_pos)

        meta_mapping = {}
        for p in piezas_cargue:
            orden = str(p.get("orden"))
            if not orden: continue
            meta_mapping[orden] = {
                "vehiculo":           p.get("vehiculo", ""),
                "tipo_pieza":         p.get("tipo", ""),
                "color_toc":          p.get("color_toc", ""),
                "carro_id":           carro_id,
                "id_cargue":          id_cargue,
                "horno":              horno,
                "posicion":           p.get("posicion", ""),
                "nivel":              p.get("nivel", ""),
                "molde":              p.get("molde_curvado", p.get("molde", "")),
                "composicion":        p.get("composicion", ""),
                "set_area":           p.get("set_area", ""),
                "set_area_cargue":    set_area_cargue,
                "toc_mix":            toc_mix,
                "espesores_concat":   p.get("espesores_concat", ""),
                "tipos_concat":       p.get("tipos_concat", ""),
                "posiciones_concat":  p.get("posiciones_concat", ""),
                "zfer":               p.get("zfer", ""),
                "cliente":            p.get("cliente", ""),
                "molde_disponible":   p.get("molde_disponible", 0),
                "ordenes_cargue":     ordenes_cargue,
                "vehiculos_cargue":   vehiculos_cargue,
                "moldes_disp_cargue": moldes_disp_cargue,
            }

        try:
            self._append_hist(
                tipo_evento="ACEPTACION",
                ordenes=ordenes,
                timestamp_evento=ts_ahora,
                timestamp_rechazo=None,
                meta_mapping=meta_mapping
            )
        except Exception as e:
            print(f"⚠️  Error actualizando Excel en aceptación: {e}")

        return {"status": "ok", "message": "Cargue aceptado correctamente"}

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
            carro_id = m.get("carro_id", "")
            id_cargue = m.get("id_cargue", "")
            ts_rechazo = m.get("timestamp_rechazo", "")
            ts_clean = ts_rechazo.replace(':', '').replace('-', '').replace(' ', '_') if ts_rechazo else "NA"
            uid_instancia = f"{ts_clean}_C{carro_id}_ID{id_cargue}" if carro_id else ""
            
            filas.append({
                "Timestamp_Rechazo":  m.get("timestamp_rechazo", ""),
                "UID_Instancia":      uid_instancia,
                "Orden":              orden,
                "Vehiculo":           m.get("vehiculo", ""),
                "Tipo_Pieza":         m.get("tipo_pieza", ""),
                "Color_TOC":          m.get("color_toc", ""),
                "Motivo_Pieza":       m.get("motivo_pieza", ""),
                "Comentario_General": m.get("comentario_general", ""),
                "Categoria_Rechazo":  m.get("categoria_rechazo", ""),
                "Carro_ID":           carro_id,
                "ID_Cargue":          id_cargue,
                "Nombre_Cargue":      f"Cargue {id_cargue}" if id_cargue else "",
                "Horno":              m.get("horno", ""),
                "Tipo_Rechazo":       m.get("tipo_rechazo", ""),
                "Posicion":           m.get("posicion", ""),
                "Nivel":              m.get("nivel", ""),
                "Molde":              m.get("molde", ""),
                "Composicion":        m.get("composicion", ""),
                "Set_Area":           m.get("set_area", ""),
                "Score_Total":        m.get("score_total", None),
                "Set_Area_Cargue":    m.get("set_area_cargue", ""),
                "TOC_Mix":            m.get("toc_mix", ""),
                "Espesores_Concat":   m.get("espesores_concat", ""),
                "Tipos_Concat":       m.get("tipos_concat", ""),
                "Posiciones_Concat":  m.get("posiciones_concat", ""),
                "ZFER":               m.get("zfer", ""),
                "Cliente":            m.get("cliente", ""),
                "Molde_Disponible":   m.get("molde_disponible", ""),
                "Ordenes_Cargue":     m.get("ordenes_cargue", ""),
                "Vehiculos_Cargue":   m.get("vehiculos_cargue", ""),
                "Moldes_Disp_Cargue": m.get("moldes_disp_cargue", ""),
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
        meta_mapping: Dict[str, Dict] = None,
    ) -> None:
        """
        Agrega filas al histórico permanente Historial_Decisiones_Cargues.xlsx.
        """
        os.makedirs(_XLSX_DB_DIR, exist_ok=True)
        ts_evento_str  = timestamp_evento.strftime("%Y-%m-%d %H:%M:%S")
        ts_rechazo_col = (
            timestamp_rechazo.strftime("%Y-%m-%d %H:%M:%S")
            if isinstance(timestamp_rechazo, datetime)
            else ts_rechazo_str
        )

        guarda_contexto = tipo_evento in ("RECHAZO", "ACEPTACION")
        es_rechazo = (tipo_evento == "RECHAZO")

        filas = []
        for orden in ordenes:
            if meta_mapping:
                m = meta_mapping.get(orden, {})
            elif meta_override:
                m = meta_override
            else:
                m = self._pieza_meta.get(orden, {})

            carro_id = m.get("carro_id", "")
            id_cargue = m.get("id_cargue", "")
            ts_clean = ts_evento_str.replace(':', '').replace('-', '').replace(' ', '_')
            uid_instancia = f"{ts_clean}_C{carro_id}_ID{id_cargue}" if carro_id else ""

            filas.append({
                "Timestamp_Evento":   ts_evento_str,
                "Tipo_Evento":        tipo_evento,
                "UID_Instancia":      uid_instancia,
                "Orden":              orden,
                "Vehiculo":           m.get("vehiculo", ""),
                "Tipo_Pieza":         m.get("tipo_pieza", ""),
                "Color_TOC":          m.get("color_toc", ""),
                "Motivo_Pieza":       m.get("motivo_pieza", ""),
                "Comentario_General": m.get("comentario_general", ""),
                "Categoria_Rechazo":  m.get("categoria_rechazo", "") if es_rechazo else None,
                "Timestamp_Rechazo":  ts_rechazo_col,
                "Carro_ID":           carro_id,
                "ID_Cargue":          id_cargue,
                "Nombre_Cargue":      f"Cargue {id_cargue}" if id_cargue else "",
                "Horno":              m.get("horno", ""),
                "Tipo_Rechazo":       m.get("tipo_rechazo", ""),
                "Posicion":           m.get("posicion", ""),
                "Nivel":              m.get("nivel", ""),
                "Molde":              m.get("molde", ""),
                "Composicion":        m.get("composicion", ""),
                "Set_Area":           m.get("set_area", ""),
                # Conservamos el contexto para Rechazos y Aceptaciones; HABILITACION los deja vacíos
                "Score_Total":        m.get("score_total", None) if guarda_contexto else None,
                "Set_Area_Cargue":    m.get("set_area_cargue", "") if guarda_contexto else "",
                "TOC_Mix":            m.get("toc_mix", "")        if guarda_contexto else "",
                "Espesores_Concat":   m.get("espesores_concat", ""),
                "Tipos_Concat":       m.get("tipos_concat", ""),
                "Posiciones_Concat":  m.get("posiciones_concat", ""),
                "ZFER":               m.get("zfer", ""),
                "Cliente":            m.get("cliente", ""),
                "Molde_Disponible":   m.get("molde_disponible", ""),
                "Ordenes_Cargue":     m.get("ordenes_cargue", "") if guarda_contexto else "",
                "Vehiculos_Cargue":   m.get("vehiculos_cargue", "") if guarda_contexto else "",
                "Moldes_Disp_Cargue": m.get("moldes_disp_cargue", "") if guarda_contexto else "",
            })

        df_nuevo = pd.DataFrame(filas, columns=HIST_COLUMNS)

        if os.path.exists(HIST_XLSX):
            df_existente = pd.read_excel(HIST_XLSX)
            df_final = pd.concat([df_existente, df_nuevo], ignore_index=True)
        else:
            df_final = df_nuevo

        df_final.to_excel(HIST_XLSX, index=False)
        print(f"✅  Historial_Decisiones_Cargues.xlsx: evento '{tipo_evento}' registrado ({len(filas)} órdenes)")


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
