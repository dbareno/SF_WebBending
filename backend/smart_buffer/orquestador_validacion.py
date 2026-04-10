# -*- coding: utf-8 -*-
"""
orquestador_validacion.py
=========================
Orquestador de validación de cargues interactuando con SQL Server (SmartFactory).

PROPÓSITO:
    Recibe un ID de Cargue_Unico de forma manual (o invocada externamente),
    recupera sus piezas desde la base de datos [dbo].[SF_Cargue_SAP_Hornos],
    las somete al motor de reglas (validador_cargues.py), y finalmente
    escribe de vuelta los resultados.

MAPEADO DE COLUMNAS BD -> VALIDADOR:
    - Validador        (antes GO): 1 (Pasa reglas), 0 (Incumple reglas).
    - Resultado_Cargue (antes ReGO): 1 (Todo el cargue pasa), 0 (Alguna pieza falla).
    - Razon_Ajuste     (antes Razon_GO): Razón del fallo separada por ' | '.
    - Estado_final     (antes ESTADO): No se toca en este módulo, lo modifica otra parte.

USO (Manual por Cargue):
    from backend.smart_buffer.orquestador_validacion import orquestar
    res = orquestar("COD-20251212095257-01-HCV002-107583")
    print(res)
"""

import os
import traceback
import pandas as pd
import asyncio
from typing import Optional, Dict

from backend.config import db_configs
from backend.services.database_service import get_database_service
from backend.smart_buffer.validador_cargues import validar_cargue
from backend.utils.logger import orchestrator_logger

# ─── Configuración del Ciclo Automático ──────────────────────────────────────────
_FECHA_MINIMA_PROCESO = "2026-04-09"
_HORNO_OBJETIVO       = "01-HCV002"
_en_proceso: set[str] = set()


# Campos mínimos que debe aportar cada fila al validador
_CAMPOS_MINIMOS = ["Orden", "Horno", "Tipo_Cargue", "Posicion",
                   "Cargue_Unico", "Molde", "Repeticion"]


def _fila_a_dict(row: pd.Series) -> dict:
    """Convierte una fila del DataFrame en el dict que espera validar_cargue."""
    return {campo: row.get(campo, "") for campo in _CAMPOS_MINIMOS}


def orquestar(cargue_unico: str) -> dict:
    """
    Procesa un Cargue_Unico específico desde SMARTFACTORY.[dbo].[SF_Cargue_SAP_Hornos].
    Y actualiza las columnas: Validador, Resultado_Cargue, Razon_Ajuste.

    Args:
        cargue_unico: ID del cargue a validar.

    Returns:
        Dict con resumen de la operación.
    """
    svc = get_database_service()
    
    # 1. Obtener todas las piezas del cargue_unico
    query_select = f"""
        SELECT 
            ID, Orden, Horno, Tipo_Cargue, Posicion, Cargue_Unico, Molde, Repeticion,
            Validador, Resultado_Cargue, Estado_final, Razon_Ajuste
        FROM [dbo].[SF_Cargue_SAP_Hornos]
        WHERE Cargue_Unico = '{cargue_unico}'
    """
    try:
        df = svc.execute_query(query_select, db_configs.smartfactory)
    except Exception as e:
        print(f"[Orquestador] [!] Error leyendo BD para {cargue_unico}: {e}")
        return {"error": str(e)}

    if df is None or df.empty:
        print(f"[Orquestador] [!] Cargue no encontrado o sin piezas: {cargue_unico}")
        return {"error": "No records found"}

    print(f"\n[Orquestador] Procesando BD: {cargue_unico} ({len(df)} pieza(s))")

    # TODO: Podrías validar si Estado_final ya fue tocado si quisieras evitar sobreescritura, 
    # pero como es manual y de prueba, lo validamos siempre.

    # Convertir filas al formato esperado
    filas_validador = [_fila_a_dict(df.loc[idx]) for idx in df.index]
    
    # EJECUTAR VALIDADOR DIRECTO
    resultado = validar_cargue(filas_validador)

    fallos_por_orden = resultado.get("fallos_por_orden", {})
    fallos_grupo     = resultado.get("fallos_grupo", [])
    
    # 2. Asignar Validador individual (Antes llamado GO)
    for idx in df.index:
        orden = str(df.at[idx, "Orden"]).strip()
        razones_pieza = fallos_por_orden.get(orden, [])
        razones_todas = razones_pieza + (fallos_grupo if fallos_grupo and not razones_pieza else [])

        if razones_todas:
            df.at[idx, "Validador"]    = 0
            df.at[idx, "Razon_Ajuste"] = " | ".join(razones_todas)
        else:
            df.at[idx, "Validador"]    = 1
            df.at[idx, "Razon_Ajuste"] = ""

    # 3. Resultado_Cargue (Antes llamado ReGO) = 1 solo si todos tienen Validador=1
    go_values = [int(df.at[idx, "Validador"]) for idx in df.index]
    rego = 1 if all(g == 1 for g in go_values) else 0

    print(f"[Orquestador] {cargue_unico} --> Resultado_Cargue (ReGO): {rego}")

    updated_rows = 0
    try:
        import sqlalchemy as sa
        with svc._get_connection(db_configs.smartfactory) as conn:
            import re
            for idx in df.index:
                razon_raw = str(df.at[idx, "Razon_Ajuste"])
                razon_safe = re.sub(r"[^a-zA-Z0-9 _,.:/()\-]", "", razon_raw)
                
                params = {
                    "validador": int(df.at[idx, "Validador"]),
                    "resultado_cargue": int(rego),
                    "razon_ajuste": razon_safe[:150],
                    "id": int(df.at[idx, "ID"])
                }
                
                query_update = """
                    UPDATE [dbo].[SF_Cargue_SAP_Hornos]
                    SET [Validador] = :validador,
                        [Resultado_Cargue] = :resultado_cargue,
                        [Razon_Ajuste] = :razon_ajuste
                """
                if rego == 0:
                    query_update += ", [Estado_final] = 1\n"
                
                query_update += "WHERE [ID] = :id"

                res = conn.execute(sa.text(query_update), params)
                updated_rows += res.rowcount
    except Exception as e:
        print(f"[Orquestador] [!] Error actualizando BD para {cargue_unico}: {e}")
        traceback.print_exc()
        return {"error": str(e)}

    print(f"[Orquestador] Operación exitosa. Filas actualizadas: {updated_rows}")
    return {
        "cargue_unico": cargue_unico,
        "piezas": len(df),
        "rego": rego,
        "actualizadas": updated_rows
    }


def _verificar_columnas_bd() -> None:
    """Verifica que las columnas requeridas existen antes de arrancar."""
    svc = get_database_service()
    query = "SELECT TOP 0 Validador, Resultado_Cargue, Estado_final, Razon_Ajuste FROM [dbo].[SF_Cargue_SAP_Hornos]"
    try:
        svc.execute_query(query, db_configs.smartfactory)
    except Exception as e:
        msg = f"[Orquestador] CRÍTICO: Columnas faltantes para validación en BD: {e}"
        orchestrator_logger.critical(msg)
        raise RuntimeError(msg)


def _buscar_pendientes() -> list[str]:
    """Busca en BD los cargues con Estado_final=0 del horno objetivo."""
    svc = get_database_service()
    query = f"""
        SELECT DISTINCT Cargue_Unico
        FROM [dbo].[SF_Cargue_SAP_Hornos]
        WHERE Estado_final = 0
          AND Horno = '{_HORNO_OBJETIVO}'
          AND Fecha_cargue_PowerAPP >= '{_FECHA_MINIMA_PROCESO}'
    """
    try:
        df = svc.execute_query(query, db_configs.smartfactory)
        if df is None or df.empty:
            return []
        pendientes_bd = df["Cargue_Unico"].tolist()
        # Filtramos los que ya están en proceso actual
        return [c for c in pendientes_bd if c not in _en_proceso]
    except Exception as e:
        orchestrator_logger.error(f"Error consultando pendientes en orquestador: {e}")
        return []


async def iniciar_ciclo_validacion():
    """Bucle infinito que procesa cargues pendientes en segundo plano."""
    orchestrator_logger.info("Iniciando ciclo de validación de cargues inteligente...")
    _verificar_columnas_bd()
    
    loop = asyncio.get_event_loop()
    
    while True:
        try:
            pendientes = _buscar_pendientes()
            for cargue_id in pendientes:
                _en_proceso.add(cargue_id)
                orchestrator_logger.info(f"Validando automáticamente cargue: {cargue_id}")
                try:
                    await loop.run_in_executor(None, orquestar, cargue_id)
                except Exception as e:
                    orchestrator_logger.error(f"Fallo en validación de {cargue_id}: {e}", exc_info=True)
                finally:
                    _en_proceso.discard(cargue_id)
                    
        except Exception as e:
            orchestrator_logger.error(f"Error inesperado en el ciclo de validación: {e}")
            
        await asyncio.sleep(3)
