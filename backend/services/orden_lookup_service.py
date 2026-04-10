# -*- coding: utf-8 -*-
"""
Servicio de Búsqueda de Órdenes de Producción
===============================================
Dado un número de orden, intenta enriquecerlo con datos de pieza desde:
  1) TCAL_CALENDARIO_COLOMBIA_DIRECT (fuente primaria)
  2) VW_CAMBIOESTADO (fallback, para órdenes antiguas)

Se usa en el flujo de Cargue Manual para que el operario pueda ingresar
una OP y ver automáticamente el vehículo, tipo, molde, etc. antes de
registrar el cargue.
"""

import re
from typing import Optional

import pandas as pd
from sqlalchemy import create_engine, text

from backend.config import db_configs


# ─── Helpers ──────────────────────────────────────────────────────────────────

def _to_int(val) -> Optional[int]:
    try:
        return int(float(str(val))) if val is not None and str(val) not in ('', 'nan', 'None') else None
    except (ValueError, TypeError):
        return None


def _to_float(val) -> Optional[float]:
    try:
        return float(str(val)) if val is not None and str(val) not in ('', 'nan', 'None') else None
    except (ValueError, TypeError):
        return None


def _clean_str(val) -> str:
    if val is None:
        return ''
    s = str(val).strip()
    return '' if s in ('nan', 'None', 'NaN') else s


def _exec_sql(query: str, db_cfg) -> Optional[pd.DataFrame]:
    """Ejecuta una query SQL y devuelve un DataFrame, o None si falla."""
    try:
        engine = create_engine(db_cfg.connection_string, connect_args={"timeout": 15})
        with engine.connect() as conn:
            return pd.read_sql(text(query), conn)
    except Exception as e:
        print(f"[OrdenLookup] Error SQL: {e}")
        return None


# ─── Función principal ────────────────────────────────────────────────────────

def buscar_datos_orden(orden: str) -> dict:
    """
    Busca los datos de una pieza dado su número de orden de producción.

    Fuentes:
        1. TCAL_CALENDARIO_COLOMBIA_DIRECT (fuente primaria)
        2. VW_CAMBIOESTADO (fallback)

    Retorna:
        {
            "encontrada": bool,
            "orden": str,
            "zfer": str,
            "tipo_pieza": str,
            "tipo_pieza_cod": str,
            "nivel": int | None,
            "cliente": str,
            "vehiculo": str,
            "alto": float | None,
            "largo": float | None,
            "molde_curvado": str,
            "set_area": float | None,
            "color_toc": str,
        }
    """
    orden_clean = str(orden).strip()
    resultado = {
        "encontrada": False,
        "orden": orden_clean,
        "zfer": "",
        "tipo_pieza": "",
        "tipo_pieza_cod": "",
        "nivel": None,
        "cliente": "",
        "vehiculo": "",
        "alto": None,
        "largo": None,
        "molde_curvado": "",
        "set_area": None,
        "color_toc": "",
    }

    # ── 1. Fuente primaria: TCAL_CALENDARIO_COLOMBIA_DIRECT ──────────────────
    query_tcal = f"""
        SELECT
            CAST([Orden] AS VARCHAR(50)) AS Orden,
            MAX([ZFER])          AS ZFER,
            MAX([TipoPieza])     AS TipoPieza,
            MAX([CodTipoPieza])  AS CodTipoPieza,
            MAX([NivelAGP])      AS NivelAGP,
            MAX([Cliente])       AS Cliente,
            MAX([Vehiculo])      AS Vehiculo,
            MAX([Alto])          AS Alto,
            MAX([Largo])         AS Largo,
            MAX([MoldeCurvado])  AS MoldeCurvado,
            MAX([ColorTOC])      AS ColorTOC,
            MAX([Area])          AS Area
        FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
        WHERE CAST([Orden] AS VARCHAR(50)) = '{orden_clean}'
        GROUP BY [Orden]
    """
    df = _exec_sql(query_tcal, db_configs.calendario)

    if df is not None and not df.empty:
        row = df.iloc[0]
        area = _to_float(row.get("Area"))
        set_area = round(area / 4.5, 4) if area else None

        resultado.update({
            "encontrada": True,
            "zfer":          _clean_str(row.get("ZFER")),
            "tipo_pieza":    _clean_str(row.get("TipoPieza")).upper(),
            "tipo_pieza_cod": _clean_str(row.get("CodTipoPieza")),
            "nivel":         _to_int(row.get("NivelAGP")),
            "cliente":       _clean_str(row.get("Cliente")).upper(),
            "vehiculo":      _clean_str(row.get("Vehiculo")).upper(),
            "alto":          _to_float(row.get("Alto")),
            "largo":         _to_float(row.get("Largo")),
            "molde_curvado": _clean_str(row.get("MoldeCurvado")),
            "set_area":      set_area,
            "color_toc":     _clean_str(row.get("ColorTOC")),
        })
        return resultado

    # ── 2. Fallback: VW_CAMBIOESTADO ─────────────────────────────────────────
    query_ce = f"""
        SELECT
            CAST([ORDEN] AS VARCHAR(50)) AS Orden,
            MAX([ZFER])         AS ZFER,
            MAX(CAST([PartName] AS VARCHAR(255))) AS TipoPieza,
            MAX(CAST([PartCod]  AS VARCHAR(255))) AS CodTipoPieza,
            MAX([AGPLevel])     AS NivelAGP,
            MAX([DESC_CLIENTE]) AS Cliente,
            MAX([VehModel])     AS Vehiculo,
            MAX([LONGITUD])     AS Largo,
            MAX([ALTURA])       AS Alto,
            MAX([ColorTOC])     AS ColorTOC
        FROM [dbo].[VW_CAMBIOESTADO] WITH (NOLOCK)
        WHERE CAST([ORDEN] AS VARCHAR(50)) = '{orden_clean}'
          AND [TIPO_NOTIF] = 'APROBADO'
        GROUP BY [ORDEN]
    """
    df2 = _exec_sql(query_ce, db_configs.comercial)

    if df2 is not None and not df2.empty:
        row = df2.iloc[0]
        resultado.update({
            "encontrada": True,
            "zfer":          _clean_str(row.get("ZFER")),
            "tipo_pieza":    _clean_str(row.get("TipoPieza")).upper(),
            "tipo_pieza_cod": _clean_str(row.get("CodTipoPieza")),
            "nivel":         _to_int(row.get("NivelAGP")),
            "cliente":       _clean_str(row.get("Cliente")).upper(),
            "vehiculo":      _clean_str(row.get("Vehiculo")).upper(),
            "alto":          _to_float(row.get("Alto")),
            "largo":         _to_float(row.get("Largo")),
            "molde_curvado": "",  # VW_CAMBIOESTADO no trae molde
            "set_area":      None,
            "color_toc":     _clean_str(row.get("ColorTOC")),
        })
        return resultado

    return resultado
