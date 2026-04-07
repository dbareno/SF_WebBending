# -*- coding: utf-8 -*-
"""
Auth Service
============
Sistema de autenticación y manejo de RBAC contra la tabla SB_USERS en la BD productivity.
"""
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from jose import jwt
import pandas as pd
from sqlalchemy import text

from backend.config import get_settings, db_configs
from backend.services.database_service import get_database_service
from backend.utils.logger import system_logger

_service = None

class AuthService:
    """Servicio singleton para Autenticación y RBAC."""

    def __init__(self):
        self.settings = get_settings()

    def authenticate_user(self, nombre: str, clave: str) -> Optional[Dict[str, Any]]:
        """
        Valida las credenciales contra la BD productivity (SB_USERS).
        Retorna el perfil del usuario si es exitoso, None en caso contrario.
        """
        try:
            db = get_database_service()
            engine = db._get_engine(db_configs.productivity)
            with engine.connect() as conn:
                query = text("SELECT ID, NOMBRE, ROLL FROM SB_USERS WHERE NOMBRE = :nombre AND CLAVE = :clave")
                df = pd.read_sql(query, conn, params={"nombre": nombre, "clave": clave})

            if df is not None and not df.empty:
                row = df.iloc[0]
                rol = str(row["ROLL"]).strip().upper()
                return {
                    "id": int(row["ID"]),
                    "nombre": str(row["NOMBRE"]),
                    "rol": rol
                }
            return None
        except Exception as e:
            system_logger.error(f"Error autenticando usuario {nombre}: {e}")
            raise

    def create_access_token(self, data: dict, expires_delta: Optional[timedelta] = None) -> str:
        """Genera el token JWT a partir de los datos pasados."""
        to_encode = data.copy()
        if expires_delta:
            expire = datetime.utcnow() + expires_delta
        else:
            expire = datetime.utcnow() + timedelta(minutes=self.settings.ACCESS_TOKEN_EXPIRE_MINUTES)
        
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, self.settings.SECRET_KEY, algorithm=self.settings.ALGORITHM)
        return encoded_jwt

def get_auth_service() -> AuthService:
    """Obtiene la instancia singleton del servicio de auth."""
    global _service
    if _service is None:
        _service = AuthService()
    return _service
