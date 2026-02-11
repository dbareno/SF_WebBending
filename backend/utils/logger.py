# -*- coding: utf-8 -*-
"""
Sistema de Logging Centralizado
================================
Configuración de logging para auditoría completa del sistema industrial.
Incluye rotación de archivos y diferentes niveles de log.
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime
from typing import Optional


# Directorio de logs
LOGS_DIR = Path(__file__).resolve().parent.parent / "logs"
LOGS_DIR.mkdir(exist_ok=True)


def setup_logger(
    name: str,
    log_file: Optional[str] = None,
    level: int = logging.INFO,
    max_bytes: int = 10_000_000,  # 10 MB
    backup_count: int = 5
) -> logging.Logger:
    """
    Configura un logger con handlers para archivo y consola
    
    Args:
        name: Nombre del logger
        log_file: Nombre del archivo de log (opcional)
        level: Nivel de logging
        max_bytes: Tamaño máximo del archivo antes de rotar
        backup_count: Número de archivos de backup
    
    Returns:
        Logger configurado
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Evitar duplicación de handlers
    if logger.handlers:
        return logger
    
    # Formato de log
    formatter = logging.Formatter(
        fmt='%(asctime)s | %(name)s | %(levelname)s | %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # Handler de consola
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(level)
    console_handler.setFormatter(formatter)
    logger.addHandler(console_handler)
    
    # Handler de archivo (si se especifica)
    if log_file:
        file_path = LOGS_DIR / log_file
        file_handler = RotatingFileHandler(
            file_path,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding='utf-8'
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
    
    return logger


# ========== LOGGERS PREDEFINIDOS ==========

# Logger principal del sistema
system_logger = setup_logger("system", "system.log")

# Logger de agentes
orchestrator_logger = setup_logger("orchestrator", "orchestrator.log")
production_logger = setup_logger("production", "production.log")
thermal_logger = setup_logger("thermal", "thermal.log")
analytics_logger = setup_logger("analytics", "analytics.log")

# Logger de servicios
plc_logger = setup_logger("plc", "plc.log")
vision_logger = setup_logger("vision", "vision.log")
gemini_logger = setup_logger("gemini", "gemini.log")
database_logger = setup_logger("database", "database.log")
api_logger = setup_logger("api", "api.log")

# Logger de auditoría (solo eventos críticos)
audit_logger = setup_logger("audit", "audit.log", level=logging.WARNING)


def log_decision(agent_name: str, decision: dict, confidence: float):
    """
    Registra una decisión de agente con formato estructurado
    
    Args:
        agent_name: Nombre del agente
        decision: Diccionario con la decisión tomada
        confidence: Nivel de confianza (0-1)
    """
    logger = logging.getLogger(agent_name.lower())
    logger.info(
        f"DECISION | Confidence: {confidence:.2f} | "
        f"Action: {decision.get('action', 'N/A')} | "
        f"Reason: {decision.get('reason', 'N/A')}"
    )


def log_plc_operation(operation: str, address: int, value: any, success: bool):
    """
    Registra operación con PLC
    
    Args:
        operation: Tipo de operación (READ/WRITE)
        address: Dirección Modbus
        value: Valor leído o escrito
        success: Si la operación fue exitosa
    """
    status = "SUCCESS" if success else "FAILED"
    plc_logger.info(
        f"PLC {operation} | Address: {address} | Value: {value} | {status}"
    )


def log_safety_violation(parameter: str, value: float, limit: float, severity: str):
    """
    Registra violación de límites de seguridad
    
    Args:
        parameter: Parámetro que violó el límite
        value: Valor actual
        limit: Límite violado
        severity: Severidad (WARNING/CRITICAL)
    """
    audit_logger.critical(
        f"SAFETY VIOLATION | {severity} | {parameter}: {value} "
        f"(Limit: {limit})"
    )


def log_thermal_cycle(horno: str, evento: str, temperatura: float, setpoint: float):
    """
    Registra evento de ciclo térmico
    
    Args:
        horno: Identificador del horno
        evento: Tipo de evento
        temperatura: Temperatura actual
        setpoint: Temperatura objetivo
    """
    thermal_logger.info(
        f"{horno} | {evento} | Temp: {temperatura}°C | "
        f"Setpoint: {setpoint}°C | Deviation: {abs(temperatura - setpoint):.1f}°C"
    )


if __name__ == "__main__":
    # Test del sistema de logging
    system_logger.info("Sistema de logging inicializado")
    log_decision("orchestrator", {"action": "load_furnace", "reason": "buffer full"}, 0.95)
    log_plc_operation("WRITE", 2550, True, True)
    log_thermal_cycle("01-HCV001", "HEATING", 650, 660)
    print(f"✓ Logs guardados en: {LOGS_DIR}")
