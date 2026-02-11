# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any

from backend.services.buffer_service import get_buffer_service, BufferService
from backend.utils.logger import api_logger

router = APIRouter(
    tags=["buffer"],
    responses={404: {"description": "Not found"}},
)

@router.get("/analysis")
async def analyze_buffer(
    service: BufferService = Depends(get_buffer_service)
) -> Dict[str, Any]:
    """
    Realiza un análisis completo del buffer de hornos.
    Retorna KPIs, datos para gráficas y la tabla completa.
    """
    try:
        api_logger.info("Iniciando análisis de buffer de hornos")
        result = service.get_buffer_analysis()
        return result
    except Exception as e:
        api_logger.error(f"Error en endpoint /buffer/analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
