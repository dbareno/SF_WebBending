# -*- coding: utf-8 -*-
"""
API Router para Control Estadístico de Procesos (SPC)
======================================================
Endpoints para análisis estadístico de calidad industrial
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict, Any
from backend.services.spc_service import analizar_columna, consultar_orden, CONFIG_TABLAS
from backend.utils.logger import system_logger

router = APIRouter()


# ========== MODELS ==========

class AnalyzeRequest(BaseModel):
    """Request para análisis de columna"""
    tabla: str  # 'agua', 'gasp', 'curvbomb'
    columna: str


class QueryOrderRequest(BaseModel):
    """Request para consulta por orden"""
    numero_orden: str


class AnalyzeResponse(BaseModel):
    """Response de análisis de columna"""
    success: bool
    columna: Optional[str] = None
    tipo_tabla: Optional[str] = None
    tabla_nombre: Optional[str] = None
    limites_estadisticos: Optional[Dict[str, Any]] = None
    limites_proceso: Optional[Dict[str, Any]] = None
    violaciones: Optional[Dict[str, List]] = None
    total_violaciones: Optional[int] = None
    grafico_data: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class QueryOrderResponse(BaseModel):
    """Response de consulta por orden"""
    success: bool
    numero_orden: Optional[str] = None
    total_tablas_con_datos: Optional[int] = None
    resultados: Optional[Dict[str, Any]] = None
    config_tablas: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


# ========== ENDPOINTS ==========

@router.get("/tables")
async def get_tables():
    """Obtiene lista de tablas disponibles y sus columnas"""
    try:
        tablas_info = {}
        for key, config in CONFIG_TABLAS.items():
            tablas_info[key] = {
                'nombre': config['nombre'],
                'columnas': config['columnas'],
                'tipo_limite': config.get('tipo_limite'),
                'limite_superior': config.get('limite_superior'),
                'limite_inferior': config.get('limite_inferior')
            }
        
        return {
            'success': True,
            'tablas': tablas_info
        }
    except Exception as e:
        system_logger.error(f"Error obteniendo tablas: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_column(request: AnalyzeRequest):
    """
    Analiza una columna específica de una tabla
    
    Args:
        request: Contiene tabla y columna a analizar
    
    Returns:
        Análisis estadístico completo con límites y violaciones
    """
    try:
        # Validar tabla
        if request.tabla not in CONFIG_TABLAS:
            raise HTTPException(
                status_code=400,
                detail=f"Tabla '{request.tabla}' no válida. Opciones: {list(CONFIG_TABLAS.keys())}"
            )
        
        
        # Validar columna (permitir "Todas" para análisis combinado)
        if request.columna != 'Todas' and request.columna not in CONFIG_TABLAS[request.tabla]['columnas']:
            raise HTTPException(
                status_code=400,
                detail=f"Columna '{request.columna}' no válida para tabla '{request.tabla}'"
            )
        
        system_logger.info(f"Analizando columna {request.columna} de tabla {request.tabla}")
        
        # Ejecutar análisis
        resultado = analizar_columna(request.tabla, request.columna)
        
        if not resultado.get('success'):
            raise HTTPException(status_code=500, detail=resultado.get('error', 'Error desconocido'))
        
        return AnalyzeResponse(**resultado)
        
    except HTTPException:
        raise
    except Exception as e:
        system_logger.error(f"Error en análisis SPC: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/query-order", response_model=QueryOrderResponse)
async def query_order(request: QueryOrderRequest):
    """
    Consulta una orden específica en las tres tablas
    
    Args:
        request: Contiene número de orden a buscar
    
    Returns:
        Registros encontrados en cada tabla
    """
    try:
        if not request.numero_orden or not request.numero_orden.strip():
            raise HTTPException(status_code=400, detail="Debe proporcionar un número de orden")
        
        system_logger.info(f"Consultando orden: {request.numero_orden}")
        
        # Ejecutar consulta
        resultado = consultar_orden(request.numero_orden)
        
        return QueryOrderResponse(**resultado)
        
    except HTTPException:
        raise
    except Exception as e:
        system_logger.error(f"Error en consulta de orden: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
