from fastapi import APIRouter, HTTPException
from typing import List, Optional
from pydantic import BaseModel
from backend.services.production_service import ProductionService

router = APIRouter()
service = ProductionService()

class ProductionFilterRequest(BaseModel):
    start_date: str
    end_date: str
    cv_rep_filters: Optional[List[str]] = ["Regular", "Reprocesos"]

@router.post("/dashboard")
async def get_production_dashboard(req: ProductionFilterRequest):
    try:
        data = service.get_production_dashboard(
            start_date=req.start_date,
            end_date=req.end_date,
            cv_rep_filters=req.cv_rep_filters
        )
        return data
    except Exception as e:
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error analizando datos de producción: {str(e)}")
