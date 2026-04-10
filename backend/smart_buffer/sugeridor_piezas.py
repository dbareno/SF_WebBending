# -*- coding: utf-8 -*-
"""
Motor de Sugerencias de Piezas
================================
Permite buscar dentro de la cola de OP pendientes aquellas que 
encajan en una posición fallida, priorizando las de mayor puntaje 
y filtrando los moldes en estado Crítico (Alerta).
"""
import os
import json
import re
import pandas as pd
from typing import List, Dict, Any

from backend.smart_buffer.prioridad_piezas import (
    obtener_datos_sql,
    cargar_archivos_excel,
    determinar_molde,
    obtener_opcion_horno,
    obtener_hornos_por_zfer,
    aplicar_override_hornos_db,
    calcular_prioridades
)

def normalize_mold_str(base: str = "", version: str = "", pieza: str = "") -> str:
    full = f"{base} {version} {pieza}"
    tokens = re.findall(r"\d+", full)
    if not tokens:
        return ""
    return "-".join(str(int(t)) for t in tokens)

def load_moldes_en_alerta() -> set:
    cache_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), "xlsx_db", "molds_cache.json")
    alertas = set()
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                for item in data:
                    if item.get("estadoContador", "").upper() == "ALERTA" or item.get("alertaNivelAlto", False):
                        # Norm strings based on the 2 ways frontend does it
                        s1 = normalize_mold_str(item.get("codHerNorm", ""), item.get("version", ""), item.get("pieza", ""))
                        s2 = normalize_mold_str(item.get("codHer", ""), item.get("version", ""), item.get("pieza", ""))
                        if s1: alertas.add(s1)
                        if s2: alertas.add(s2)
        except Exception as e:
            print(f"Error cargando molds_cache.json: {e}")
    return alertas

def sugerir_piezas(horno: str, tipo_pieza_cod: str = None, vehiculo: str = None, zfer_ref: str = None) -> List[Dict[str, Any]]:
    df = obtener_datos_sql()
    if df is None or df.empty:
        return []
        
    xls_pzhornos, xls_zfercomplejos, xls_tamano_hornos = cargar_archivos_excel()
    if xls_pzhornos is None:
        return []
        
    # Limpiar columnas base
    df["Alto"]  = pd.to_numeric(df["Alto"],  errors="coerce").fillna(0).astype(int)
    df["Largo"] = pd.to_numeric(df["Largo"], errors="coerce").fillna(0).astype(int)
    df["Area"]  = pd.to_numeric(df["Area"],  errors="coerce").fillna(0)
    df["SetArea"] = df["Area"] / 4.5
    df["NivelAGP_Numerico"] = pd.to_numeric(df["NivelAGP"], errors="coerce").fillna(0).astype(int)
    df["Molde"] = df["MoldeCurvado"].apply(determinar_molde)
    
    # Pre-Filtro rápido para no evaluar absolutamente todas las combinaciones sí pasaron parámetros clave
    if vehiculo and str(vehiculo).strip():
        # Filtro laxo por si hay variaciones de nombre de vehiculo
        v_upper = str(vehiculo).strip().upper()
        # Cortamos algo como 'AUDI Q5' en sus palabras y exigimos al menos coincidencias.
        # Pero para ser seguros, solo pedimos si coincide al menos una subcadena fundamental
        v_tokens = v_upper.split()
        if len(v_tokens) > 0:
            token_clave = v_tokens[0] if len(v_tokens)==1 else v_tokens[1] # e.g. Q5
            df = df[df["Vehiculo"].fillna("").str.upper().str.contains(token_clave)]
            
    if tipo_pieza_cod and str(tipo_pieza_cod).strip():
        tipo = str(tipo_pieza_cod).strip()
        df = df[df["CodTipoPieza"] == tipo]
        
    if df.empty:
        return []
        
    # Calcular prioridades
    df = calcular_prioridades(df)
    
    # Identificar hornos (Solo OP1 y OP2 por simplicidad, los hornos primarios)
    for i in range(1, 3):
        col = f"Opcion_{i}"
        df[col] = df.apply(lambda row: obtener_opcion_horno(row, xls_pzhornos, xls_zfercomplejos, col), axis=1)

    override_map = obtener_hornos_por_zfer()
    df = aplicar_override_hornos_db(df, override_map)
    
    # Filtrar solo piezas dirigidas al HORNO solicitado
    mask_horno = (df["Opcion_1"] == horno) | (df["Opcion_2"] == horno)
    df = df[mask_horno]
    
    # Excluir las de Molde en Alerta
    alertas_moldes = load_moldes_en_alerta()
    
    def is_healthy_mold(molde_raw):
        if not molde_raw or str(molde_raw).strip() in ("", "N/A", "nan"):
            return True
        norm = normalize_mold_str(str(molde_raw))
        if not norm:
            return True
        return norm not in alertas_moldes
        
    df["Mold_Sano"] = df["MoldeCurvado"].apply(is_healthy_mold)
    df = df[df["Mold_Sano"] == True]
    
    if df.empty:
        return []
        
    # Sort order: primero coincidencias exactas de ZFER (sustituto directo), luego por Prioridad
    if zfer_ref and str(zfer_ref).strip():
        zfer_ref_clean = str(zfer_ref).strip()
        df["_zfer_match"] = (df["ZFER"].fillna("").str.strip() == zfer_ref_clean).astype(int)
        df = df.sort_values(by=["_zfer_match", "Prioridad"], ascending=[False, True])
    else:
        df = df.sort_values(by="Prioridad", ascending=True)
    top_df = df.head(30)
    
    result = []
    for _, row in top_df.iterrows():
        result.append({
            "orden": str(row["Orden"]),
            "zfer": str(row["ZFER"]) if pd.notna(row["ZFER"]) else "",
            "vehiculo": str(row["Vehiculo"]) if pd.notna(row["Vehiculo"]) else "",
            "tipo_pieza_cod": str(row["CodTipoPieza"]) if pd.notna(row["CodTipoPieza"]) else "",
            "color_toc": str(row["ColorTOC"]) if pd.notna(row["ColorTOC"]) else "",
            "nivel": int(row["NivelAGP_Numerico"]),
            "molde_curvado": str(row["MoldeCurvado"]) if pd.notna(row["MoldeCurvado"]) else "",
            "prioridad": int(row["Prioridad"])
        })
        
    return result
