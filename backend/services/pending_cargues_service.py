# -*- coding: utf-8 -*-
"""
Servicio de Caché de Cargues Pendientes
=======================================
Guarda las órdenes recién registradas en un archivo JSON local.
Su propósito es ocultar temporalmente las piezas del buffer para evitar duplicados
hasta que la base de datos oficial (SF_Cargue_SAP_Hornos) o el Calendario
se actualicen.

Tolerancia: 90 minutos (para cubrir el gap de 15 min de SAP y 60 min de Calendario)
"""

import json
import os
import time
from datetime import datetime, timedelta
from typing import List, Set
from backend.utils.time_utils import get_colombia_now
import pandas as pd
from sqlalchemy import create_engine

from backend.config import db_configs
from backend.utils.logger import system_logger

_MODULE_DIR = os.path.dirname(os.path.abspath(__file__))
# Usaremos el mismo dir de xlsx_db por conveniencia
_CACHE_FILE = os.path.join(_MODULE_DIR, "..", "smart_buffer", "xlsx_db", "pending_cargues.json")
MAX_AGE_MINUTES = 90

def _load_cache() -> List[dict]:
    if not os.path.exists(_CACHE_FILE):
        return []
    try:
        with open(_CACHE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        system_logger.error(f"Error leyendo pending_cargues.json: {e}")
        return []

def _save_cache(data: List[dict]):
    try:
        os.makedirs(os.path.dirname(_CACHE_FILE), exist_ok=True)
        with open(_CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        system_logger.error(f"Error guardando pending_cargues.json: {e}")

def purgar_antiguos():
    """Elimina las entradas > 90 minutos del JSON"""
    cache = _load_cache()
    if not cache:
        return
    
    cutoff_time = get_colombia_now() - timedelta(minutes=MAX_AGE_MINUTES)
    new_cache = []
    purged = 0
    
    for entry in cache:
        try:
            reg_time = datetime.fromisoformat(entry.get("registrado_en", ""))
            if reg_time >= cutoff_time:
                new_cache.append(entry)
            else:
                purged += 1
        except Exception:
            # Entrada corrupta, descartar
            purged += 1

    if purged > 0:
        _save_cache(new_cache)
        system_logger.info(f"Purgados {purged} registros antiguos de pending_cargues.json")

def agregar_ordenes_pendientes(ordenes: List[str], cargue_unico: str):
    """
    Agrega nuevas órdenes al caché y luego purga los pasados de 90 min.
    """
    if not ordenes:
        return

    cache = _load_cache()
    now_iso = get_colombia_now().isoformat()
    
    for ord_num in ordenes:
        ord_num_str = str(ord_num).strip()
        if ord_num_str:
            cache.append({
                "orden": ord_num_str,
                "cargue_unico": cargue_unico,
                "registrado_en": now_iso
            })
            
    _save_cache(cache)
    purgar_antiguos()

def get_ordenes_pendientes(incluir_db: bool = True) -> Set[str]:
    """
    Retorna un set con todas las órdenes que están en caché local y no han expirado.
    Si `incluir_db` es True, también consulta SF_Cargue_SAP_Hornos para traer
    las órdenes registradas en los últimos 90 minutos (para cubrir el gap completo
    entre el cargue, la macro SAP y el Calendario).
    """
    purgar_antiguos()
    cache = _load_cache()
    ordenes_pendientes = {str(entry["orden"]) for entry in cache if "orden" in entry}
    
    if incluir_db:
        try:
            cfg = db_configs.smartfactory
            engine = create_engine(cfg.connection_string, connect_args={"timeout": 10})
            
            # Consultar registros hechos en los últimos MAX_AGE_MINUTES minutos
            query = f"""
                SELECT Orden 
                FROM dbo.SF_Cargue_SAP_Hornos
                WHERE Fecha_cargue_PowerAPP >= DATEADD(minute, -{MAX_AGE_MINUTES}, GETDATE())
            """
            with engine.connect() as conn:
                df = pd.read_sql(query, conn)
                
            for _, row in df.iterrows():
                ord_str = str(row.get("Orden", "")).strip()
                if ord_str:
                    ordenes_pendientes.add(ord_str)
                    
            system_logger.info(f"Caché pendiente doble capa: {len(cache)} locales + DB. Total únicas bloquedas: {len(ordenes_pendientes)}")
        except Exception as e:
            system_logger.error(f"Error consultando capa 2 (SF_Cargue_SAP_Hornos) de ordenes pendientes: {e}")
            
    return ordenes_pendientes
