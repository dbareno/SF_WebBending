# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any
from pydantic import BaseModel

from backend.services.auth_service import get_auth_service, AuthService
from backend.utils.logger import api_logger

router = APIRouter(
    tags=["auth"],
    responses={404: {"description": "Not found"}},
)

# ── Request/Response Models ───────────────────────
class LoginRequest(BaseModel):
    nombre: str
    clave: str

class LoginResponse(BaseModel):
    success: bool
    data: Dict[str, Any]
    token: str

class VerifyResponse(BaseModel):
    success: bool
    data: Dict[str, Any]

# ── Endpoints ─────────────────────────────────────
@router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    service: AuthService = Depends(get_auth_service)
) -> Dict[str, Any]:
    """Endpoint de autenticación RBAC."""
    try:
        api_logger.info(f"Intento de login para usuario: {request.nombre}")
        user_data = service.authenticate_user(request.nombre, request.clave)
        
        if not user_data:
            api_logger.warning(f"Login fallido para {request.nombre}")
            raise HTTPException(status_code=401, detail="Credenciales incorrectas")
            
        token = service.create_access_token(data={"sub": user_data["nombre"], "rol": user_data["rol"], "id": user_data["id"]})
        
        return {
            "success": True,
            "data": user_data,
            "token": token
        }
    except HTTPException:
        raise
    except Exception as e:
        api_logger.error(f"Error en /auth/login: {e}")
        raise HTTPException(status_code=500, detail=str(e))
