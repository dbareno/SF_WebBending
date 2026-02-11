# -*- coding: utf-8 -*-
"""
SAP Query API Router
====================
Endpoints para consultas SAP de ORDEN y ZFER
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
import pandas as pd

from backend.services.sap_query_service import (
    get_factory_app,
    get_search_results_dict
)
from backend.utils.logger import system_logger


router = APIRouter()


# ========== REQUEST/RESPONSE MODELS ==========

class SearchRequest(BaseModel):
    """Modelo de solicitud de búsqueda"""
    value: int = Field(..., description="Número de ORDEN o ZFER")
    search_type: str = Field(
        default="auto",
        description="Tipo de búsqueda: 'op', 'zfer', o 'auto'"
    )


class SearchResponse(BaseModel):
    """Modelo de respuesta de búsqueda"""
    success: bool
    search_type: str
    search_value: int
    dataframes: Dict[str, Any]
    drawing_base64: Optional[str] = None
    message: Optional[str] = None


class CalendarResponse(BaseModel):
    """Modelo de respuesta de calendario"""
    success: bool
    zfer: int
    calendar_data: list
    message: Optional[str] = None


# ========== ENDPOINTS ==========

@router.post("/search", response_model=SearchResponse)
async def search_sap(request: SearchRequest):
    """
    Realiza búsqueda por ORDEN o ZFER en SAP
    
    Args:
        request: Objeto con value (número) y search_type ('op', 'zfer', 'auto')
    
    Returns:
        SearchResponse con todos los DataFrames encontrados
    """
    try:
        system_logger.info(f"SAP Search: {request.search_type.upper()} = {request.value}")
        
        # Validar tipo de búsqueda
        if request.search_type.lower() not in ['op', 'zfer', 'auto']:
            raise HTTPException(
                status_code=400,
                detail="search_type debe ser 'op', 'zfer' o 'auto'"
            )
        
        # Obtener app y realizar búsqueda
        app = get_factory_app()
        resultado = app.search(request.value, request.search_type)
        
        # Convertir resultados a diccionario JSON
        dataframes_dict = get_search_results_dict(resultado)
        
        # Determinar tipo de búsqueda real
        actual_search_type = request.search_type
        if actual_search_type == "auto":
            actual_search_type = "zfer" if len(str(request.value)) >= 9 else "op"
        
        # Mensaje de resultado
        message = None
        if not dataframes_dict:
            message = f"No se encontraron datos para {actual_search_type.upper()}: {request.value}"
        
        return SearchResponse(
            success=True,
            search_type=actual_search_type,
            search_value=request.value,
            dataframes=dataframes_dict,
            drawing_base64=resultado.figure_base64,
            message=message
        )
    
    except Exception as e:
        system_logger.error(f"Error en búsqueda SAP: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al realizar búsqueda: {str(e)}"
        )


@router.get("/calendar/{zfer}", response_model=CalendarResponse)
async def get_calendar(zfer: int):
    """
    Obtiene calendario de producción por ZFER
    
    Args:
        zfer: Número ZFER
    
    Returns:
        CalendarResponse con datos de calendario
    """
    try:
        system_logger.info(f"Obteniendo calendario para ZFER: {zfer}")
        
        app = get_factory_app()
        df_calendar = app.get_calendar_summary(zfer)
        
        # Convertir a lista de diccionarios
        calendar_data = []
        if not df_calendar.empty:
            df_copy = df_calendar.copy()
            # Convertir timestamps
            for col in df_copy.columns:
                if pd.api.types.is_datetime64_any_dtype(df_copy[col]):
                    df_copy[col] = df_copy[col].astype(str)
            calendar_data = df_copy.to_dict(orient='records')
        
        message = None
        if not calendar_data:
            message = f"No se encontró calendario para ZFER: {zfer}"
        
        return CalendarResponse(
            success=True,
            zfer=zfer,
            calendar_data=calendar_data,
            message=message
        )
    
    except Exception as e:
        system_logger.error(f"Error obteniendo calendario: {e}")
        raise HTTPException(
            status_code=500,
            detail=f"Error al obtener calendario: {str(e)}"
        )


@router.get("/health")
async def health_check():
    """Health check del servicio SAP"""
    try:
        app = get_factory_app()
        return {
            "status": "healthy",
            "service": "SAP Query Service",
            "initialized": app is not None
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e)
        }
