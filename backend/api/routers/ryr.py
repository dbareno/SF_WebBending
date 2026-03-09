# -*- coding: utf-8 -*-
"""
RyR Planta Router
=================
API endpoints for RyR Planta operations.
"""

from fastapi import APIRouter, HTTPException
from backend.services.ryr_service import get_ryr_service
from backend.utils.logger import api_logger

router = APIRouter()

@router.get("/data")
async def get_ryr_planta_data():
    """
    Returns the complete structured data for the RyR Planta dashboard.
    """
    try:
        service = get_ryr_service()
        result = service.get_ryr_data()
        
        if not result.get('success'):
            raise HTTPException(status_code=500, detail=result.get('error', 'Unknown error'))
            
        return result
    except Exception as e:
        api_logger.error(f"Error in RyR router: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
