# -*- coding: utf-8 -*-
"""
Vision System Router (Proxy/Bridge)
==================================
Toda la lógica de captura y procesamiento ahora reside en SF_CurvadoBombas.
Este router actúa como un puente (Gateway) para el frontend.
"""

from fastapi import APIRouter, HTTPException, Body
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import List, Dict, Optional, Any
import json
import os
import time
import httpx
from datetime import datetime

router = APIRouter()

# Bridge to SF_CurvadoBombas
from backend.services.bombas_bridge import get_bombas_bridge
bridge = get_bombas_bridge()

class OvenConfig(BaseModel):
    thermal_thresholds: Dict[str, float]
    inertia: float
    safety_distances: Dict[str, float]
    heartbeat_timeout: int = 5


@router.get("/status")
async def get_vision_status():
    """Heartbeat and general status"""
    return {
        "status": "online",
        "heartbeat": time.time(),
        "bridge_active": bridge.is_active,
        "alerts": []
    }

@router.get("/latest")
async def get_latest_data():
    """Retorna los últimos datos procesados por la IA de visión (desde el Bridge)"""
    vision_data = await bridge.update_metrics()
    
    if vision_data:
        # Enriquecer con URLs de stream locales pulsados por este proxy
        vision_data["streams"] = {
            "real": "/vision/stream/real",
            "detections": "/vision/stream/detections",
            "depth": "/vision/stream/depth"
        }
        return vision_data

    # Fallback a Simulación si el servicio no responde
    period = 10
    now_t = time.time() % period
    fall_dist = 30 - (now_t * (30 / period))
    inertia = (now_t ** 2) * (0.1 / (period ** 2))
    
    return {
        "timestamp": datetime.now().isoformat(),
        "state": "Simulación",
        "metrics": {
            "fall_distance": round(fall_dist, 2),
            "inertia_speed": round(inertia, 3)
        },
        "off_list": [],
        "alerts": ["ADVERTENCIA: SF_CurvadoBombas Offline"],
        "streams": {
            "real": "/vision/stream/real",
            "detections": "/vision/stream/detections",
            "depth": "/vision/stream/depth"
        }
    }

@router.get("/config")
async def get_config():
    """Proxy fetching config from SF_CurvadoBombas API"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(f"{bridge.service_url}/vision/config")
            if response.status_code == 200:
                return response.json()
    except Exception as e:
        print(f"Error fetching config from vision service: {e}")
    # Fallback default if offline
    return {
        "thermal_thresholds": {"min": 580, "max": 620},
        "inertia": 1.5,
        "safety_distances": {"min_fall": 1150, "max_fall": 1250},
        "heartbeat_timeout": 5
    }

@router.post("/save_config")
async def save_config(config: Dict = Body(...)):
    """Proxy saving config to SF_CurvadoBombas API"""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.post(f"{bridge.service_url}/vision/save_config", json=config)
            if response.status_code == 200:
                return response.json()
            else:
                raise HTTPException(status_code=response.status_code, detail="Error from vision service")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/ping")
async def vision_ping():
    """Endpoint para que el frontend envíe el latido del Watchdog al PLC"""
    from backend.services.plc_service import get_plc_service
    plc = get_plc_service()
    success = plc.send_watchdog_ping()
    return {"success": success, "timestamp": time.time()}

@router.post("/command")
async def send_command(command: Dict = Body(...)):
    """Puente hacia el hardware (PLC/ESP32)"""
    from backend.services.plc_service import get_plc_service
    plc = get_plc_service()
    
    action = command.get("action")
    target = command.get("target")
    value = command.get("value")
    
    if action == "set_resistances" and target == "off_list":
        addr_map = {
            "IZQ_TECHO_A": 2600, "IZQ_TECHO_B": 2601, "CEN_FONDO": 2610
        }
        results = []
        for res_id in value:
            addr = addr_map.get(res_id)
            if addr:
                res = plc.write_coil(addr, False) # Apagar
                results.append({"id": res_id, "addr": addr, "success": res})
        return {"success": True, "details": results}

    return {"success": True, "bridge": "Command processed"}

# --- PROXY DE STREAMING ---

async def stream_proxy(cam_id: str):
    """Proxy para transmitir el MJPEG desde el servicio de visión."""
    url = f"{bridge.service_url}/vision/stream/{cam_id}"
    
    try:
        async with httpx.AsyncClient() as client:
            async with client.stream("GET", url, timeout=None) as response:
                if response.status_code != 200:
                    raise HTTPException(status_code=response.status_code, detail="No se pudo conectar con el stream")
                
                async for chunk in response.aiter_bytes():
                    yield chunk
    except Exception as e:
        # Fallback: Imagen de error si el servicio no responde
        yield b""

@router.get("/stream/{cam_id}")
async def proxy_stream(cam_id: str):
    """Canal de video unificado que redirige al servicio de visión."""
    return StreamingResponse(stream_proxy(cam_id), 
                             media_type="multipart/x-mixed-replace; boundary=frame")
