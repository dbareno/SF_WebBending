# -*- coding: utf-8 -*-
"""
FastAPI Main Application
=========================
Aplicación principal del backend del Sistema Autónomo de Curvado.
"""

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from contextlib import asynccontextmanager
import uvicorn

from backend.config import get_settings
from backend.utils.logger import system_logger
from backend.agents.orchestrator_agent import get_orchestrator
from backend.agents.production_agent import get_production_agent


import asyncio
from backend.smart_buffer.orquestador_validacion import iniciar_ciclo_validacion

# Lifecycle management
@asynccontextmanager
async def lifespan(app: FastAPI):
    """Maneja el ciclo de vida de la aplicación"""
    # Startup
    system_logger.info("🚀 Iniciando Sistema Autónomo de Curvado...")
    
    # Inicializar agentes
    orchestrator = get_orchestrator()
    production = get_production_agent()
    
    # Registrar agentes en orchestrator
    orchestrator.register_agent('production', production)
    
    # Activar ciclo automático de validación de cargues
    tarea_validacion = asyncio.create_task(iniciar_ciclo_validacion())
    
    system_logger.info("✓ Sistema inicializado correctamente")
    
    yield
    
    # Shutdown
    system_logger.info("Deteniendo sistema...")
    tarea_validacion.cancel()
    orchestrator.stop()


# Crear aplicación
settings = get_settings()
app = FastAPI(
    title="SmartBending AI System",
    description="Sistema Autónomo de Curvado con IA Multi-Agente",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ========== HEALTH CHECK ==========

@app.get("/")
async def root():
    """Endpoint raíz"""
    return {
        "service": "SmartBending AI System",
        "version": "1.0.0",
        "status": "running"
    }


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    orchestrator = get_orchestrator()
    status = orchestrator.get_status()
    
    return {
        "status": "healthy",
        "orchestrator_state": status['current_state'],
        "agents_registered": status['registered_agents']
    }


# ========== API ROUTERS ==========

from backend.api.routers import furnace
app.include_router(furnace.router, prefix=f"{settings.API_PREFIX}/furnace", tags=["Furnace Control"])

from backend.api.routers import sap_query
app.include_router(sap_query.router, prefix=f"{settings.API_PREFIX}/sap", tags=["SAP Query"])

from backend.api.routers import buffer
app.include_router(buffer.router, prefix=f"{settings.API_PREFIX}/buffer", tags=["Buffer Management"])

from backend.api.routers import stalled_pieces
app.include_router(stalled_pieces.router, prefix=f"{settings.API_PREFIX}/stalled-pieces", tags=["Stalled Pieces"])

from backend.api.routers import spc
app.include_router(spc.router, prefix=f"{settings.API_PREFIX}/spc", tags=["SPC Analysis"])

from backend.api.routers import ryr
app.include_router(ryr.router, prefix=f"{settings.API_PREFIX}/ryr", tags=["RyR Planta"])

from backend.api.routers import production
app.include_router(production.router, prefix=f"{settings.API_PREFIX}/production", tags=["Production Dashboard"])

from backend.api.routers import auth
app.include_router(auth.router, prefix=f"{settings.API_PREFIX}/auth", tags=["Authentication and RBAC"])

from backend.api.routers import hornos
app.include_router(hornos.router, prefix=f"{settings.API_PREFIX}/hornos", tags=["Hornos Control"])

# app.include_router(vision.router, prefix="/api/vision", tags=["Vision System"])
# app.include_router(analytics.router, prefix="/api/analytics", tags=["Analytics"])



# ========== WEBSOCKET ==========

class ConnectionManager:
    """Gestor de conexiones WebSocket"""
    
    def __init__(self):
        self.active_connections: list[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
        system_logger.info(f"WebSocket conectado: {len(self.active_connections)} clientes")
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
        system_logger.info(f"WebSocket desconectado: {len(self.active_connections)} clientes")
    
    async def broadcast(self, message: dict):
        """Envía mensaje a todos los clientes conectados"""
        for connection in self.active_connections:
            try:
                await connection.send_json(message)
            except:
                pass


manager = ConnectionManager()


@app.websocket(settings.WEBSOCKET_PATH)
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket endpoint para actualizaciones en tiempo real"""
    await manager.connect(websocket)
    try:
        while True:
            # Recibir mensajes del cliente
            data = await websocket.receive_json()
            
            # Procesar mensaje (placeholder)
            response = {"type": "ack", "data": data}
            await websocket.send_json(response)
            
    except WebSocketDisconnect:
        manager.disconnect(websocket)


if __name__ == "__main__":
    uvicorn.run(
        app,
        host=settings.BACKEND_HOST,
        port=settings.BACKEND_PORT,
        reload=settings.BACKEND_RELOAD,
        log_level=settings.LOG_LEVEL.lower()
    )
