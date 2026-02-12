# -*- coding: utf-8 -*-
"""
Sistema de Configuración Centralizada
======================================
Carga todas las configuraciones desde archivos .env y proporciona
acceso tipado a través de Pydantic Settings.

Integra múltiples bases de datos SQL Server existentes:
- datosplanta.env: Ciclos térmicos de hornos
- productivity.env: Curvatura y bomba
- SF_GASP.env: Análisis GASP
- SmartFactory.env: Gaps internos
"""

import os
from pathlib import Path
from typing import List, Optional
from pydantic import Field
from pydantic_settings import BaseSettings
from dotenv import dotenv_values


class SQLServerConfig(BaseSettings):
    """Configuración genérica para SQL Server"""
    SERVER: str
    DB: str
    USER: str
    PASSWORD: str
    DRIVER: str = "ODBC Driver 18 for SQL Server"
    
    @property
    def connection_string(self) -> str:
        """
        Genera cadena de conexión SQLAlchemy con parámetros optimizados para SQL Server 2022
        
        Parámetros críticos:
        - Encrypt=no: Deshabilita encriptación para red interna
        - TrustServerCertificate=yes: Acepta certificados auto-firmados
        - Connection Timeout=30: Timeout de conexión extendido
        """
        from urllib.parse import quote_plus
        
        # URL encode del password para manejar caracteres especiales
        encoded_password = quote_plus(self.PASSWORD)
        encoded_user = quote_plus(self.USER)
        
        # Driver con espacios reemplazados por '+'
        actual_driver = self.DRIVER
        # En Linux (Docker), 'SQL Server' no existe, debe ser 'ODBC Driver 18 for SQL Server'
        import platform
        if actual_driver == 'SQL Server' and platform.system() != 'Windows':
            actual_driver = 'ODBC Driver 18 for SQL Server'
            
        driver_encoded = actual_driver.replace(' ', '+')
        
        # Detectar si es Azure para forzar Encrypt=yes
        encrypt_val = "no"
        if "database.windows.net" in self.SERVER.lower():
            encrypt_val = "yes"
            
        return (
            f"mssql+pyodbc://{encoded_user}:{encoded_password}@{self.SERVER}/"
            f"{self.DB}?driver={driver_encoded}"
            "&TrustServerCertificate=yes"
            f"&Encrypt={encrypt_val}"
            "&Connection+Timeout=30"
        )


class Settings(BaseSettings):
    """Configuración global del sistema"""
    
    # ========== PATHS ==========
    BASE_DIR: Path = Path(__file__).resolve().parent
    CONFIG_DIR: Path = BASE_DIR / "config"
    
    # ========== GOOGLE GEMINI AI ==========
    GOOGLE_API_KEY: str
    GEMINI_MODEL: str = "gemini-2.0-flash-exp"
    GEMINI_TEMPERATURE: float = 0.7
    GEMINI_MAX_TOKENS: int = 2048
    
    # ========== HUGGING FACE ==========
    HF_TOKEN: str
    
    # ========== PLC MODBUS ==========
    PLC_IP: str
    PLC_PORT: int
    PLC_MODBUS_ANOMALY_ADDRESS: int = 2550
    PLC_MODBUS_BREAK_ADDRESS: int = 2548
    PLC_TIMEOUT: int = 5
    PLC_RECONNECT_INTERVAL: int = 10
    
    # ========== SECURITY ==========
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # ========== SERVER ==========
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8200
    BACKEND_RELOAD: bool = True
    LOG_LEVEL: str = "INFO"
    
    # ========== CORS ==========
    CORS_ORIGINS: str
    # ========== API / WEBSOCKET PATHS ==========
    API_PREFIX: str = "/api"
    WEBSOCKET_PATH: str = "/ws"
    
    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",")]
    
    # ========== VISION SYSTEM ==========
    CAMERA_1_IP: Optional[str] = None
    CAMERA_1_PORT: Optional[int] = None
    CAMERA_2_IP: Optional[str] = None
    CAMERA_2_PORT: Optional[int] = None
    VISION_MODEL_PATH: str = "models/vision_model.onnx"
    
    # ========== INDUSTRIAL SAFETY LIMITS ==========
    MAX_FURNACE_TEMP: float = 700.0
    MIN_FURNACE_TEMP: float = 0.0
    MAX_TEMP_GRADIENT: float = 50.0
    ALERT_TEMP_DEVIATION: float = 10.0
    
    class Config:
        # Prefer the repository root .env (if present) so global project
        # environment variables (like BACKEND_PORT set in ./ .env) are
        # respected when starting from the repo root or via helper scripts.
        root_env = Path(__file__).resolve().parents[1] / ".env"
        backend_env = Path(__file__).resolve().parent / ".env"
        env_file = str(root_env if root_env.exists() else backend_env)
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"


# ========== SINGLETON PATTERN ==========
_settings: Optional[Settings] = None


def get_settings() -> Settings:
    """Obtiene la configuración global (singleton)"""
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings


# ========== SQL SERVER CONFIGURATIONS ==========

def load_sql_config(env_filename: str) -> SQLServerConfig:
    """
    Carga configuración SQL Server desde archivo .env específico
    
    Args:
        env_filename: Nombre del archivo (ej: 'datosplanta.env')
    
    Returns:
        SQLServerConfig con credenciales
    """
    config_path = get_settings().CONFIG_DIR / env_filename
    
    if not config_path.exists():
        raise FileNotFoundError(
            f"Archivo de configuración no encontrado: {config_path}\n"
            f"Asegúrese de copiar los archivos .env de DataLoader a backend/config/"
        )
    
    cred = dotenv_values(config_path)
    
    # Algunos .env usan PWD, otros usan PASSWORD
    password = cred.get('PWD') or cred.get('PASSWORD', '')
    
    return SQLServerConfig(
        SERVER=cred.get('SERVER', ''),
        DB=cred.get('DB', ''),
        USER=cred.get('USER', ''),
        PASSWORD=password,
        DRIVER=cred.get('DRIVER', 'ODBC Driver 18 for SQL Server')
    )


# ========== PRE-CARGADAS (lazy loading) ==========

class DatabaseConfigs:
    """Contenedor para todas las configuraciones de BD"""
    
    _planta: Optional[SQLServerConfig] = None
    _productivity: Optional[SQLServerConfig] = None
    _gasp: Optional[SQLServerConfig] = None
    _smartfactory: Optional[SQLServerConfig] = None
    _comercial: Optional[SQLServerConfig] = None
    _zfer: Optional[SQLServerConfig] = None
    _calendario: Optional[SQLServerConfig] = None
    
    @property
    def planta(self) -> SQLServerConfig:
        """Base de datos de ciclos térmicos (datosplanta.env)"""
        if self._planta is None:
            self._planta = load_sql_config("datosplanta.env")
        return self._planta
    
    @property
    def productivity(self) -> SQLServerConfig:
        """Base de datos de curvatura y bomba (productivity.env)"""
        if self._productivity is None:
            self._productivity = load_sql_config("productivity.env")
        return self._productivity
    
    @property
    def gasp(self) -> SQLServerConfig:
        """Base de datos de análisis GASP (SF_GASP.env)"""
        if self._gasp is None:
            self._gasp = load_sql_config("SF_GASP.env")
        return self._gasp
    
    @property
    def smartfactory(self) -> SQLServerConfig:
        """Base de datos SmartFactory - gaps (SmartFactory.env)"""
        if self._smartfactory is None:
            self._smartfactory = load_sql_config("SmartFactory.env")
        return self._smartfactory
    
    @property
    def comercial(self) -> SQLServerConfig:
        """Base de datos comercial - cambio estado (comercial.env)"""
        if self._comercial is None:
            self._comercial = load_sql_config("comercial.env")
        return self._comercial
    
    @property
    def zfer(self) -> SQLServerConfig:
        """Base de datos ZFER SAP - materiales (agpcolSAP.env)"""
        if self._zfer is None:
            self._zfer = load_sql_config("agpcolSAP.env")
        return self._zfer
    
    @property
    def calendario(self) -> SQLServerConfig:
        """Base de datos calendario producción (calendario.env)"""
        if self._calendario is None:
            self._calendario = load_sql_config("calendario.env")
        return self._calendario


# Instancia global
db_configs = DatabaseConfigs()


if __name__ == "__main__":
    # Test de configuración
    settings = get_settings()
    print("✓ Configuración cargada correctamente")
    print(f"  - Gemini Model: {settings.GEMINI_MODEL}")
    print(f"  - PLC IP: {settings.PLC_IP}:{settings.PLC_PORT}")
    print(f"  - Max Furnace Temp: {settings.MAX_FURNACE_TEMP}°C")
    
    try:
        print("\n✓ Configuraciones SQL Server:")
        print(f"  - Planta DB: {db_configs.planta.DB}")
        print(f"  - Productivity DB: {db_configs.productivity.DB}")
        print(f"  - GASP DB: {db_configs.gasp.DB}")
        print(f"  - SmartFactory DB: {db_configs.smartfactory.DB}")
    except FileNotFoundError as e:
        print(f"\n⚠ {e}")
