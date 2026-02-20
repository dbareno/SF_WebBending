# motor/__init__.py
"""
Motor de Optimización - Paquete de Restricciones y Planificación
================================================================
Contiene los módulos para:
    - config_loader.py       : Carga de reglas de negocio desde Excel
    - constraint_validator.py: Validación de restricciones sobre piezas y cargues
    - temporal_planner.py    : Planificación temporal del día operativo (9pm-9pm)
"""

__version__ = "1.0.0"
__all__ = ["config_loader", "constraint_validator", "temporal_planner"]
