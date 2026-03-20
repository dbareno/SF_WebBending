# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any, List, Optional
from pydantic import BaseModel

from backend.services.buffer_service import get_buffer_service, BufferService
from backend.services.smart_buffer_service import get_smart_buffer_service, SmartBufferService
from backend.services.molds_service import get_molds_data, MoldData
from backend.utils.logger import api_logger

router = APIRouter(
    tags=["buffer"],
    responses={404: {"description": "Not found"}},
)


# ── Request Models ─────────────────────────────────────────────────────────────

class PiezaRechazadaRequest(BaseModel):
    orden: str
    motivo: Optional[str] = ""

class PiezaContextoRequest(BaseModel):
    """Pieza del cargue (puede ser rechazada o solo de contexto)."""
    orden: str
    tipo: Optional[str] = ""
    tipo_pieza_cod: Optional[str] = ""
    nivel: Optional[int] = 0
    set_area: Optional[float] = 0.0
    color_toc: Optional[str] = ""
    vehiculo: Optional[str] = ""
    molde: Optional[str] = ""
    molde_curvado: Optional[str] = ""
    composicion: Optional[str] = ""
    posicion: Optional[str] = ""
    molde_disponible: Optional[int] = None   # Snapshot global del inventario (total − en_horno)
    # Campos invisibles para retroalimentación al rechazar
    espesores_concat: Optional[str] = ""
    tipos_concat: Optional[str] = ""
    posiciones_concat: Optional[str] = ""
    zfer: Optional[str] = ""
    cliente: Optional[str] = ""

class RechazarCargueRequest(BaseModel):
    carro_id: int
    id_cargue: int
    horno: str
    comentario_general: Optional[str] = ""
    categoria_rechazo: Optional[str] = None   # Ver catálogo en smart_buffer_service.py
    piezas_cargue: List[PiezaContextoRequest]
    piezas_rechazadas: List[PiezaRechazadaRequest] = []

class AceptarCargueRequest(BaseModel):
    carro_id: int
    id_cargue: int
    horno: str
    piezas_cargue: List[PiezaContextoRequest]


class EnablePiezaRequest(BaseModel):
    orden: str

class EnableBatchRequest(BaseModel):
    ordenes: List[str]


# ── Endpoints ──────────────────────────────────────────────────────────────────

@router.get("/analysis")
async def analyze_buffer(
    service: BufferService = Depends(get_buffer_service)
) -> Dict[str, Any]:
    """
    Realiza un análisis completo del buffer de hornos.
    Retorna KPIs, datos para gráficas y la tabla completa.
    """
    try:
        api_logger.info("Iniciando análisis de buffer de hornos")
        result = service.get_buffer_analysis()
        return result
    except Exception as e:
        api_logger.error(f"Error en endpoint /buffer/analysis: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/molds", response_model=List[MoldData])
async def get_buffer_molds() -> List[MoldData]:
    """
    Obtiene el reporte de herramentales tipo M cruzando 4 bases de datos.
    """
    try:
        api_logger.info("Iniciando consulta de herramentales tipo M")
        result = get_molds_data()
        return result
    except Exception as e:
        api_logger.error(f"Error en endpoint /buffer/molds: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/run")
async def run_smart_buffer(
    service: SmartBufferService = Depends(get_smart_buffer_service)
) -> Dict[str, Any]:
    """
    Ejecuta el algoritmo Buffer Smart (Armador de Cargues).

    Consulta piezas en 05EMPAL desde CalendarioAGP, obtiene fórmulas
    de vidrio desde SAP, aplica restricciones de negocio y genera
    los cargues óptimos para el día.

    Puede tardar entre 30 y 90 segundos dependiendo del volumen de piezas.

    Returns:
        {
            timestamp, modo_validacion, resumen,
            cargues, piezas_pendientes, piezas_no_asignadas, log_rechazos
        }
    """
    try:
        api_logger.info("Iniciando ejecución Buffer Smart")
        result = service.run()
        api_logger.info(
            f"Buffer Smart completado: {result['resumen']['cargues_generados']} cargues"
        )
        return result
    except RuntimeError as e:
        api_logger.error(f"Error en /buffer/smart/run: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        api_logger.error(f"Error inesperado en /buffer/smart/run: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error inesperado: {str(e)}")


@router.post("/smart/reject")
async def reject_cargue(
    body: RechazarCargueRequest,
    service: SmartBufferService = Depends(get_smart_buffer_service)
) -> Dict[str, Any]:
    """
    Rechaza un cargue sugerido (total o parcialmente) y re-ejecuta el armado.

    - Si `piezas_rechazadas` está vacío → rechazo TOTAL (todas las piezas se excluyen).
    - Si `piezas_rechazadas` tiene ítems → rechazo PARCIAL (solo esas piezas se excluyen).

    Persiste el rechazo en Rechazos_Buffer.xlsx con contexto completo del cargue.

    Returns:
        Nuevo SmartResult re-calculado + log_rechazos de la sesión.
    """
    try:
        api_logger.info(
            f"Rechazo de cargue solicitado: carro_id={body.carro_id}, "
            f"tipo={'TOTAL' if not body.piezas_rechazadas else 'PARCIAL'}, "
            f"piezas_rechazadas={len(body.piezas_rechazadas)}"
        )

        result = service.reject(
            carro_id=body.carro_id,
            id_cargue=body.id_cargue,
            horno=body.horno,
            comentario_general=body.comentario_general or "",
            categoria_rechazo=body.categoria_rechazo,
            piezas_cargue=[p.dict() for p in body.piezas_cargue],
            piezas_rechazadas=[p.dict() for p in body.piezas_rechazadas],
        )

        api_logger.info(
            f"Rechazo procesado. Nuevos cargues: {result['resumen']['cargues_generados']}"
        )
        return result

    except RuntimeError as e:
        api_logger.error(f"Error en /buffer/smart/reject: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        api_logger.error(f"Error inesperado en /buffer/smart/reject: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error inesperado: {str(e)}")


@router.post("/smart/accept")
async def accept_cargue_endpoint(
    body: AceptarCargueRequest,
    service: SmartBufferService = Depends(get_smart_buffer_service)
) -> Dict[str, Any]:
    """
    Acepta un cargue sugerido y lo registra permanentemente en el histórico.
    No excluye piezas ni re-ejecuta el algoritmo de armado principal.
    
    Returns:
        {"status": "ok", "message": "..."}
    """
    try:
        api_logger.info(
            f"Aceptación de cargue: carro_id={body.carro_id}, id_cargue={body.id_cargue}"
        )
        result = service.accept_cargue(
            carro_id=body.carro_id,
            id_cargue=body.id_cargue,
            horno=body.horno,
            piezas_cargue=[p.dict() for p in body.piezas_cargue],
        )
        return result
    except Exception as e:
        api_logger.error(f"Error inesperado en /buffer/smart/accept: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error inesperado: {str(e)}")


@router.post("/smart/reset")
async def reset_smart_buffer(
    service: SmartBufferService = Depends(get_smart_buffer_service)
) -> Dict[str, Any]:
    """
    Reinicia el estado de la sesión del Buffer Smart.
    Limpia todos los rechazos y exclusiones acumulados.
    Al llamar /smart/run después de este endpoint se hace un cálculo completamente nuevo.

    Returns:
        {"status": "ok", "message": "Sesión reiniciada"}
    """
    try:
        service.reset()
        api_logger.info("Sesión de Buffer Smart reiniciada")
        return {"status": "ok", "message": "Sesión de Buffer Smart reiniciada correctamente."}
    except Exception as e:
        api_logger.error(f"Error en /buffer/smart/reset: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/enable")
async def enable_pieza(
    body: EnablePiezaRequest,
    service: SmartBufferService = Depends(get_smart_buffer_service)
) -> Dict[str, Any]:
    """
    Re-habilita una pieza que estaba marcada como rechazada.

    - Elimina la pieza de la lista de exclusiones activa.
    - Actualiza Rechazos_Buffer.xlsx (la quita del activo).
    - Registra evento HABILITACION en Rechazos_buffer_hist.xlsx con timestamps.
    - Re-ejecuta el armado incluyendo la pieza.

    Returns:
        Nuevo SmartResult con piezas_excluidas y log_rechazos actualizados.
    """
    try:
        api_logger.info(f"Habilitación de pieza solicitada: orden={body.orden}")
        result = service.enable(orden=body.orden)
        api_logger.info(
            f"Pieza {body.orden} re-habilitada. Cargues: {result['resumen']['cargues_generados']}"
        )
        return result
    except RuntimeError as e:
        api_logger.error(f"Error en /buffer/smart/enable: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        api_logger.error(f"Error inesperado en /buffer/smart/enable: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error inesperado: {str(e)}")


@router.post("/smart/enable-batch")
async def enable_piezas_batch(
    body: EnableBatchRequest,
    service: SmartBufferService = Depends(get_smart_buffer_service)
) -> Dict[str, Any]:
    """
    Re-habilita varias piezas rechazadas en un solo request.
    - Elimina todas las órdenes indicadas de las exclusiones activas.
    - Registra UN evento HABILITACION masivo en el histórico.
    - Re-ejecuta el armado una única vez.

    Returns:
        Nuevo SmartResult con piezas_excluidas y log_rechazos actualizados.
    """
    try:
        api_logger.info(f"Habilitación masiva: {len(body.ordenes)} órdenes")
        result = service.enable_batch(ordenes=body.ordenes)
        api_logger.info(
            f"{len(body.ordenes)} piezas re-habilitadas. Cargues: {result['resumen']['cargues_generados']}"
        )
        return result
    except RuntimeError as e:
        api_logger.error(f"Error en /buffer/smart/enable-batch: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        api_logger.error(f"Error inesperado en /buffer/smart/enable-batch: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error inesperado: {str(e)}")
