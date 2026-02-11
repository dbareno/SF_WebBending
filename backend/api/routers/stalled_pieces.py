# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any

from backend.services.stalled_pieces_service import get_stalled_pieces_service, StalledPiecesService
from backend.utils.logger import api_logger

router = APIRouter(
    tags=["stalled_pieces"],
    responses={404: {"description": "Not found"}},
)

@router.get("/analyze")
async def analyze_stalled_pieces(
    service: StalledPiecesService = Depends(get_stalled_pieces_service)
) -> Dict[str, Any]:
    """
    Analiza las piezas quietas en hornos y empalme.
    Retorna datos categorizados y estadísticas.
    """
    try:
        api_logger.info("Iniciando análisis de piezas quietas")
        result = service.get_stalled_pieces()
        return result
    except Exception as e:
        api_logger.error(f"Error en endpoint /stalled-pieces/analyze: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
