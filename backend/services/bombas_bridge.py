# -*- coding: utf-8 -*-
"""
Bombas Bridge Service
=====================
Puente para integrar la lógica del repositorio externo SF_CurvadoBombas.
Permite procesar imágenes usando el analizador de contornos y obtener métricas reales.
"""

import sys
import os
import cv2
import numpy as np
import httpx
from typing import Optional, Tuple

# Ruta del repositorio externo (del usuario)
BOMBAS_REPO_PATH = r"C:\Users\smartapps\Documents\GitHub\SF_CurvadoBombas"

class BombasBridge:
    _instance = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(BombasBridge, cls).__new__(cls)
            cls._instance._initialized = False
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
            
        self.analyzer = None
        self.is_active = True # El servicio externo es el que manda
        self.service_url = os.environ.get("VISION_SERVICE_URL", "http://localhost:8310")
        self.last_metrics = {
            "fall_distance": 0.0,
            "inertia_speed": 0.0
        }
        
        print(f"BRIDGE: Configurado para conectar con Vision Service en {self.service_url}")
            
        self._initialized = True

    async def update_metrics(self):
        """Consulta los últimos datos al servicio de visión."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f"{self.service_url}/vision/latest")
                if response.status_code == 200:
                    data = response.json()
                    self.last_metrics["fall_distance"] = data["metrics"].get("fall_distance", 0)
                    self.last_metrics["inertia_speed"] = data["metrics"].get("inertia_speed", 0)
                    return data
        except Exception as e:
            # print(f"BRIDGE: Error consultando servicio: {e}")
            pass
        return None

    def process_frame(self, frame: np.ndarray) -> Tuple[np.ndarray, dict]:
        """
        En el modo de servicio separado, el procesamiento ocurre en el otro repo.
        Este método se mantiene por compatibilidad si el backend sigue intentando procesar.
        """
        return frame, self.last_metrics

def get_bombas_bridge() -> BombasBridge:
    return BombasBridge()
