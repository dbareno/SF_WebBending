# -*- coding: utf-8 -*-
"""
Router de Hornos — Control de puertas industriales via Modbus/TCP
=================================================================
Endpoints REST para gestión multi-horno.
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import List, Optional, Dict, Any

from backend.services.plc_service import (
    get_plc_hornos_service,
    HORNOS_REGISTRY,
    Estado,
)

router = APIRouter()


# ═══════════════════════════════════════════════════════════════════════════════
# Pydantic response models
# ═══════════════════════════════════════════════════════════════════════════════

class HornoResumen(BaseModel):
    id: str
    nombre: str
    disponible: bool
    plc_ip: str


class CoilsInfo(BaseModel):
    lectura_arriba: int
    lectura_abajo: int
    cmd_subir: int
    cmd_bajar: int


class PuertaEstado(BaseModel):
    nombre: str
    estado: str
    subir_activo: bool
    bajar_activo: bool
    coils: CoilsInfo


class EstadoHornoResponse(BaseModel):
    disponible: bool
    mensaje: Optional[str] = None
    conectado: Optional[bool] = None
    puertas: Optional[List[PuertaEstado]] = None
    extras: Optional[Dict[str, Any]] = None
    extras_config: Optional[Dict[str, Any]] = None


class OperacionResponse(BaseModel):
    exito: bool
    mensaje: str


class ToggleResponse(BaseModel):
    exito: bool
    mensaje: str
    estado_final: str
    subir_activo: Optional[bool] = None
    bajar_activo: Optional[bool] = None


class LogEntry(BaseModel):
    ts: str
    nivel: str
    puerta: str
    msg: str


# ═══════════════════════════════════════════════════════════════════════════════
# Endpoints
# ═══════════════════════════════════════════════════════════════════════════════

@router.get("", response_model=List[HornoResumen])
async def listar_hornos():
    """Lista todos los hornos registrados."""
    svc = get_plc_hornos_service()
    return svc.list_hornos()


@router.get("/{horno_id}/estado", response_model=EstadoHornoResponse)
async def get_estado_horno(horno_id: str):
    """Estado actual de un horno y sus puertas."""
    cfg = HORNOS_REGISTRY.get(horno_id)
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Horno '{horno_id}' no encontrado.")

    if not cfg.operativo:
        return EstadoHornoResponse(
            disponible=False,
            mensaje="Se está trabajando en esta configuración",
        )

    svc = get_plc_hornos_service()
    mgr = svc.get_manager(horno_id)
    if mgr is None:
        raise HTTPException(status_code=500, detail="No se pudo obtener el manager del horno.")

    puertas_estado: List[PuertaEstado] = []
    for nombre, ctrl in mgr.puertas.items():
        estado = ctrl.leer_estado()
        puertas_estado.append(
            PuertaEstado(
                nombre=ctrl.config.nombre,
                estado=estado,
                subir_activo=ctrl.subir_activo,
                bajar_activo=ctrl.bajar_activo,
                coils=CoilsInfo(
                    lectura_arriba=ctrl.config.coil_lectura_arriba,
                    lectura_abajo=ctrl.config.coil_lectura_abajo,
                    cmd_subir=ctrl.config.coil_cmd_subir,
                    cmd_bajar=ctrl.config.coil_cmd_bajar,
                ),
            )
        )

    # Leer estados de parámetros extra
    extras_estado = mgr.leer_extras()

    return EstadoHornoResponse(
        disponible=True,
        conectado=mgr.conectado,
        puertas=puertas_estado,
        extras=extras_estado,
        extras_config=cfg.extra_params,
    )


@router.post("/{horno_id}/conectar", response_model=OperacionResponse)
async def conectar_horno(horno_id: str):
    """Conecta al PLC del horno."""
    cfg = HORNOS_REGISTRY.get(horno_id)
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Horno '{horno_id}' no encontrado.")
    if not cfg.operativo:
        raise HTTPException(status_code=400, detail="Horno no operativo.")

    svc = get_plc_hornos_service()
    mgr = svc.get_manager(horno_id)
    if mgr is None:
        raise HTTPException(status_code=500, detail="No se pudo obtener el manager.")

    ok = mgr.conectar()
    if ok:
        return OperacionResponse(exito=True, mensaje=f"Conectado a PLC {cfg.plc_ip}:{cfg.plc_port}")
    else:
        return OperacionResponse(exito=False, mensaje=f"No se pudo conectar a {cfg.plc_ip}:{cfg.plc_port}")


@router.post("/{horno_id}/desconectar", response_model=OperacionResponse)
async def desconectar_horno(horno_id: str):
    """Desconecta del PLC del horno."""
    cfg = HORNOS_REGISTRY.get(horno_id)
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Horno '{horno_id}' no encontrado.")

    svc = get_plc_hornos_service()
    mgr = svc.get_manager(horno_id)
    if mgr is None:
        return OperacionResponse(exito=True, mensaje="No había conexión activa.")

    mgr.desconectar()
    return OperacionResponse(exito=True, mensaje="PLC desconectado correctamente.")


@router.post(
    "/{horno_id}/puertas/{puerta_nombre}/toggle_subir",
    response_model=ToggleResponse,
)
async def toggle_subir(horno_id: str, puerta_nombre: str):
    """Toggle del coil SUBIR de una puerta."""
    mgr = _get_manager_operativo(horno_id)
    ctrl = mgr.puerta(puerta_nombre)
    if ctrl is None:
        raise HTTPException(
            status_code=404,
            detail=f"Puerta '{puerta_nombre}' no encontrada en horno '{horno_id}'.",
        )
    res = ctrl.toggle_subir()
    return ToggleResponse(
        exito=res.exito,
        mensaje=res.mensaje,
        estado_final=res.estado_final,
        subir_activo=ctrl.subir_activo,
    )


@router.post(
    "/{horno_id}/puertas/{puerta_nombre}/toggle_bajar",
    response_model=ToggleResponse,
)
async def toggle_bajar(horno_id: str, puerta_nombre: str):
    """Toggle del coil BAJAR de una puerta."""
    mgr = _get_manager_operativo(horno_id)
    ctrl = mgr.puerta(puerta_nombre)
    if ctrl is None:
        raise HTTPException(
            status_code=404,
            detail=f"Puerta '{puerta_nombre}' no encontrada en horno '{horno_id}'.",
        )
    res = ctrl.toggle_bajar()
    return ToggleResponse(
        exito=res.exito,
        mensaje=res.mensaje,
        estado_final=res.estado_final,
        bajar_activo=ctrl.bajar_activo,
    )


@router.post(
    "/{horno_id}/puertas/{puerta_nombre}/apagar",
    response_model=OperacionResponse,
)
async def apagar_puerta(horno_id: str, puerta_nombre: str):
    """Apaga ambos coils de una puerta."""
    mgr = _get_manager_operativo(horno_id)
    ctrl = mgr.puerta(puerta_nombre)
    if ctrl is None:
        raise HTTPException(
            status_code=404,
            detail=f"Puerta '{puerta_nombre}' no encontrada en horno '{horno_id}'.",
        )
    ctrl.apagar_coils()
    return OperacionResponse(exito=True, mensaje=f"Coils de '{puerta_nombre}' apagados.")


@router.post("/{horno_id}/apagar_todo", response_model=OperacionResponse)
async def apagar_todo(horno_id: str):
    """Apaga todos los coils de todas las puertas del horno."""
    mgr = _get_manager_operativo(horno_id)
    mgr.apagar_todo()
    return OperacionResponse(exito=True, mensaje="Todos los coils apagados.")


@router.post("/{horno_id}/extras/{key}/toggle", response_model=OperacionResponse)
async def toggle_extra(horno_id: str, key: str):
    """Toggle de un parámetro extra (si es coil/write)."""
    mgr = _get_manager_operativo(horno_id)
    
    # Obtener estado actual (caché de la última lectura)
    valor_actual = mgr._extra_params_estado.get(key, False)
    nuevo_valor = not valor_actual
    
    ok = mgr.escribir_extra_param(key, nuevo_valor)
    if ok:
        return OperacionResponse(exito=True, mensaje=f"Parámetro '{key}' actualizado a {nuevo_valor}.")
    else:
        return OperacionResponse(exito=False, mensaje=f"No se pudo actualizar el parámetro '{key}'.")


class WriteExtraBody(BaseModel):
    valor: bool


@router.post("/{horno_id}/extras/{key}/write", response_model=OperacionResponse)
async def write_extra(horno_id: str, key: str, body: WriteExtraBody):
    """Escribe un valor específico (true/false) en un extra_param de tipo write."""
    mgr = _get_manager_operativo(horno_id)
    ok = mgr.escribir_extra_param(key, body.valor)
    if ok:
        mgr._extra_params_estado[key] = body.valor
        return OperacionResponse(exito=True, mensaje=f"Parámetro '{key}' → {'ON' if body.valor else 'OFF'}.")
    else:
        return OperacionResponse(exito=False, mensaje=f"No se pudo escribir el parámetro '{key}'.")



@router.get("/{horno_id}/logs", response_model=List[LogEntry])
async def get_logs(horno_id: str):
    """Últimos 100 eventos del log del horno."""
    cfg = HORNOS_REGISTRY.get(horno_id)
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Horno '{horno_id}' no encontrado.")
    if not cfg.operativo:
        return []

    svc = get_plc_hornos_service()
    mgr = svc.get_manager(horno_id)
    if mgr is None:
        return []

    eventos = mgr.todos_log_eventos
    return eventos[-100:]


# ═══════════════════════════════════════════════════════════════════════════════
# Helpers
# ═══════════════════════════════════════════════════════════════════════════════

def _get_manager_operativo(horno_id: str):
    """Obtiene el manager de un horno operativo o lanza HTTPException."""
    cfg = HORNOS_REGISTRY.get(horno_id)
    if cfg is None:
        raise HTTPException(status_code=404, detail=f"Horno '{horno_id}' no encontrado.")
    if not cfg.operativo:
        raise HTTPException(status_code=400, detail="Horno no operativo.")

    svc = get_plc_hornos_service()
    mgr = svc.get_manager(horno_id)
    if mgr is None:
        raise HTTPException(status_code=500, detail="No se pudo obtener el manager del horno.")
    return mgr
