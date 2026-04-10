# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException, Depends, BackgroundTasks
from typing import Dict, Any, List, Optional
from pydantic import BaseModel

from backend.services.buffer_service import get_buffer_service, BufferService
from backend.services.smart_buffer_service import get_smart_buffer_service, SmartBufferService, OPERARIOS_VALIDOS
from backend.services.molds_service import get_molds_data, refresh_molds_cache, get_cached_molds, MoldData
from backend.services import cargue_registro_service
from backend.services.shifts_service import get_shift_metrics, get_produccion_ultimos_dias
from backend.services.cargue_registro_service import get_detalle_cargues_turno
from backend.smart_buffer.sugeridor_piezas import sugerir_piezas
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


class PiezaRegistroRequest(PiezaContextoRequest):
    repeticion: int

class RegistrarCargueRequest(BaseModel):
    carro_id: int
    id_cargue: int
    horno: str
    id_operario: str
    piezas: List[PiezaRegistroRequest]


class CalcularMasaRequest(BaseModel):
    zfers: List[str]


class HistorialCarguesRequest(BaseModel):
    fecha_inicio: str          # ISO, e.g. '2026-03-25'
    fecha_fin: str             # ISO, e.g. '2026-03-26'
    turno: Optional[str] = None          # 'T1' | 'T2' | 'T3' | None = todos
    horno: Optional[str] = None          # e.g. 'h1' (parcial, insensible a may.)
    orden: Optional[str] = None          # número de orden exacto
    vehiculo: Optional[str] = None       # búsqueda parcial en nombre de vehículo

# ── Modelos para Validación Interactiva ────────────────────────────────────────

class OrquestarRequest(BaseModel):
    cargue_unico: str

class CerrarCargueRequest(BaseModel):
    cargue_unico: str

class CancelarCargueRequest(BaseModel):
    carro_id: int
    id_cargue: int
    horno: str
    cargue_unico: str
    piezas_cargue: List[PiezaContextoRequest]

class ActualizarPiezaRequest(BaseModel):
    cargue_unico: str
    posicion: str
    orden_original: str
    orden_nueva: str
    repeticion_nueva: Optional[int] = None


class PiezaManualRequest(BaseModel):
    posicion: str
    orden: str
    repeticion: int
    zfer: Optional[str] = ""
    molde_curvado: Optional[str] = ""
    set_area: Optional[float] = 0.0


class RegistrarManualRequest(BaseModel):
    horno: str          # código largo, ej: "01-HCV001"
    id_cargue: int
    id_operario: str
    piezas: List[PiezaManualRequest]


class SugerirPiezasRequest(BaseModel):
    horno: str
    vehiculo: Optional[str] = None
    tipo_pieza_cod: Optional[str] = None
    zfer_ref: Optional[str] = None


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
        result = refresh_molds_cache()
        return result
    except Exception as e:
        api_logger.error(f"Error en endpoint /buffer/molds: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/run")
async def run_smart_buffer(
    background_tasks: BackgroundTasks,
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
        
        # Guardar info de moldes en caché en segundo plano de manera silenciosa
        background_tasks.add_task(refresh_molds_cache)
        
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


@router.post("/smart/calcular-masa")
async def calcular_masa(body: CalcularMasaRequest) -> Dict[str, Any]:
    """
    Calcula la masa total para una lista de códigos ZFER (pre-cálculo para frontend).
    Returns:
        { masa_total: float, masas_por_zfer: { zfer: masa } }
    """
    try:
        masas = cargue_registro_service.obtener_masa_zfer(body.zfers)
        masa_total = round(sum(masas.values()), 4)
        return {"masa_total": masa_total, "masas_por_zfer": masas}
    except Exception as e:
        api_logger.error(f"Error en /buffer/smart/calcular-masa: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error al pre-calcular masa: {str(e)}")


@router.get("/smart/operarios")
async def get_operarios() -> List[Dict[str, str]]:
    """
    Retorna la lista de operarios válidos cargada desde Lista ID_Operario.txt.
    [{"id": "100723", "nombre": "CASTELLANOS CARDOZO NESTOR FABIAN"}, ...]
    """
    return [{"id": k, "nombre": v} for k, v in sorted(OPERARIOS_VALIDOS.items())]


@router.post("/smart/registrar")
async def registrar_cargue(
    body: RegistrarCargueRequest,
    service: SmartBufferService = Depends(get_smart_buffer_service)
) -> Dict[str, Any]:
    """
    Registra un cargue en SF_Cargue_SAP_Hornos_TEST.xlsx y Aceptación en Historial de Decisiones.
    
    Returns:
        {status, cargue_unico, filas_escritas, masa_total, masas_por_zfer}
    """
    if body.id_operario not in OPERARIOS_VALIDOS:
        raise HTTPException(
            status_code=400,
            detail=f"ID de operario '{body.id_operario}' no está en la lista de operarios autorizados."
        )

    if not body.piezas:
        raise HTTPException(status_code=400, detail="El cargue no tiene piezas.")

    try:
        api_logger.info(
            f"Registro cargue: carro_id={body.carro_id}, operario={body.id_operario}, "
            f"piezas={len(body.piezas)}, horno={body.horno}"
        )
        
        # 1. Registrar a SQL
        resultado = cargue_registro_service.registrar_cargue(
            carro_id=body.carro_id,
            id_cargue=body.id_cargue,
            horno=body.horno,
            id_operario=body.id_operario,
            piezas=[p.dict() for p in body.piezas],
        )
        api_logger.info(f"Cargue registrado: {resultado['cargue_unico']}")
        
        # 2. Registrar en Histórico (ACEPTACION)
        try:
            service.accept_cargue(
                carro_id=body.carro_id,
                id_cargue=body.id_cargue,
                horno=body.horno,
                piezas_cargue=[p.dict() for p in body.piezas]
            )
        except Exception as e:
            api_logger.warning(f"Error guardando accept_cargue: {e}")
            pass
            
        return resultado

    except RuntimeError as e:
        api_logger.error(f"Error en /buffer/smart/registrar: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))
    except Exception as e:
        api_logger.error(f"Error inesperado en /buffer/smart/registrar: {str(e)}")
        raise HTTPException(status_code=500, detail=f"Error inesperado: {str(e)}")

@router.get("/smart/molds-cache", response_model=List[MoldData])
async def get_buffer_molds_cache() -> List[MoldData]:
    """
    Retorna la lectura rápida del caché JSON de moldes M.
    No llama a Base de Datos (a menos que el caché no exista).
    """
    try:
        return get_cached_molds()
    except Exception as e:
        api_logger.error(f"Error en endpoint /smart/molds-cache: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/smart/shift-metrics")
async def api_get_shift_metrics() -> List[Dict[str, Any]]:
    """
    Retorna los 3 turnos (T1, T2, T3) del 'Día Lógico' actual basándose 
    en la hora del servidor, junto con la suma de Set Area de los 
    cargues registrados en ese período temporal (SF_Cargue_SAP_Hornos_TEST).
    """
    try:
        metrics = get_shift_metrics()
        return metrics
    except Exception as e:
        api_logger.error(f"Error en endpoint /smart/shift-metrics: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/smart/cargues-turno")
async def api_get_cargues_turno() -> List[Dict[str, Any]]:
    """
    Retorna el historial de cargues (agrupados) realizados durante el
    turno actual. Incluye count de piezas y estado de subida a SAP.
    """
    try:
        from backend.services.cargue_registro_service import get_cargues_turno_actual
        return get_cargues_turno_actual()
    except Exception as e:
        api_logger.error(f"Error en endpoint /smart/cargues-turno: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/smart/shift-detail")
async def api_get_shift_detail(
    turno: Optional[str] = None,
    inicio: Optional[str] = None,
    fin: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Retorna el detalle de todos los cargues registrados en un turno dado.
    Se puede pasar `inicio` y `fin` como ISO strings para cualquier ventana temporal.
    Si no se pasan, usa el turno activo actual.

    Cada item del resultado incluye piezas con vehículo, pieza, molde, nivel,
    posición, hora y estado SAP. Agrupado por Cargue_Unico.
    """
    from datetime import datetime as dt
    from backend.services.shifts_service import get_current_shifts

    try:
        if inicio and fin:
            inicio_dt = dt.fromisoformat(inicio)
            fin_dt = dt.fromisoformat(fin)
        else:
            shifts = get_current_shifts()
            turno_target = turno or None
            shift = None
            if turno_target:
                shift = next((s for s in shifts if s["turno"] == turno_target), None)
            if not shift:
                now = dt.now()
                shift = next((s for s in shifts if s["inicio"] <= now < s["fin"]), shifts[0])
            inicio_dt = shift["inicio"]
            fin_dt = shift["fin"]

        result = get_detalle_cargues_turno(inicio_dt, fin_dt)
        return result
    except Exception as e:
        api_logger.error(f"Error en /smart/shift-detail: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/smart/produccion-dias")
async def api_get_produccion_dias(n_dias: int = 3) -> List[Dict[str, Any]]:
    """
    Retorna el Set Área producido en los últimos n_dias días lógicos,
    excluyendo duplicados y reprocesos (solo producción 'Regular').
    """
    try:
        return get_produccion_ultimos_dias(n_dias=n_dias)
    except Exception as e:
        api_logger.error(f"Error en /smart/produccion-dias: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/historial-cargues")
async def api_historial_cargues(
    body: HistorialCarguesRequest,
) -> List[Dict[str, Any]]:
    """
    Consulta histórica de cargues con filtros opcionales.

    - `fecha_inicio` / `fecha_fin` : ventana de búsqueda (obligatorio).
    - `turno`  : 'T1' | 'T2' | 'T3' — si se pasa, restringe al horario de ese turno
                 para CADA día dentro del rango.
    - `horno`  : filtro parcial insensible a mayúsculas.
    - `orden`  : número de orden exacto.
    - `vehiculo`: filtro parcial insensible a mayúsculas en nombre del vehículo.
    """
    from datetime import datetime as dt
    from backend.services.shifts_service import SHIFT_RULES, _get_logical_day_boundaries

    try:
        inicio_dt = dt.fromisoformat(body.fecha_inicio)
        fin_dt = dt.fromisoformat(body.fecha_fin).replace(hour=23, minute=59, second=59)

        # Si se pide un turno específico, ampliamos el rango para cubrir los
        # posibles desplazamientos de día (e.g. T1 que empieza la noche anterior).
        # Luego filtramos pieza a pieza en Python.
        query_inicio = inicio_dt.replace(hour=0, minute=0, second=0)
        query_fin = fin_dt

        cargues = get_detalle_cargues_turno(query_inicio, query_fin)

        # ── Filtro por turno ──────────────────────────────────────────────────
        if body.turno:
            from backend.services.shifts_service import get_current_shifts
            # Construir ventanas de turno para cada día del rango
            ventanas_turno = []
            cursor = inicio_dt.date()
            while cursor <= fin_dt.date():
                bd = _get_logical_day_boundaries(cursor)
                for s in bd["shifts"]:
                    if s["turno"] == body.turno:
                        ventanas_turno.append((s["inicio"], s["fin"]))
                cursor += __import__('datetime').timedelta(days=1)

            def en_ventana(fecha_str):
                if not fecha_str:
                    return False
                try:
                    ts = dt.fromisoformat(fecha_str)
                except Exception:
                    return False
                return any(v[0] <= ts < v[1] for v in ventanas_turno)

            cargues = [c for c in cargues if en_ventana(c.get("fecha_registro"))]

        # ── Filtros textuales ─────────────────────────────────────────────────
        if body.horno:
            h_lower = body.horno.lower()
            cargues = [c for c in cargues if h_lower in c.get("horno", "").lower()]

        if body.orden:
            cargues = [
                c for c in cargues
                if any(p["orden"] == body.orden for p in c.get("piezas", []))
            ]

        if body.vehiculo:
            v_lower = body.vehiculo.lower()
            cargues = [
                c for c in cargues
                if any(v_lower in p.get("vehiculo", "").lower() for p in c.get("piezas", []))
            ]

        return cargues

    except Exception as e:
        api_logger.error(f"Error en /smart/historial-cargues: {str(e)}")
        raise HTTPException(status_code=500, detail=str(e))


# ── Conciliación Hornos ────────────────────────────────────────────────────────
# Módulo independiente: NO involucra armador_cargues ni el flujo de sugerencias.
# Fuente A: VW_CAMBIOESTADO (comercial) | Fuente B: SF_Cargue_SAP_Hornos (SF)
# ─────────────────────────────────────────────────────────────────────────────

@router.get("/smart/hornos-reconciliacion")
async def api_hornos_reconciliacion(
    inicio: Optional[str] = None,
    fin: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Conciliación de piezas ENTH/APROBADO para un rango de fechas lógicas.

    Cruza VW_CAMBIOESTADO (Origen A) contra SF_Cargue_SAP_Hornos (Origen B)
    mediante Left Join por OP (columna `Orden`) para detectar piezas que
    fueron aprobadas en SAP pero NO registradas en la Power App.

    Args:
        inicio: Día lógico inicio en formato YYYY-MM-DD (opcional, por defecto: hoy).
        fin: Día lógico fin en formato YYYY-MM-DD (opcional, por defecto: inicio).

    Returns:
        {
          fecha_inicio, fecha_fin, dia_inicio, dia_fin,
          total_origen_a, total_registrados_en_b,
          cumplimiento_label, porcentaje_cumplimiento,
          resumen_por_turno: [{turno, total, registrados, excepciones}],
          excepciones: [{empleado, txt_material, orden, horno, fecha_hora, turno}]
        }
    """
    from backend.smart_buffer.reconciliation import get_hornos_reconciliation_service

    try:
        api_logger.info(f"[Conciliación Hornos] Solicitud para rango: {inicio or 'hoy'} -> {fin or 'mismo que inicio'}")
        service = get_hornos_reconciliation_service()
        return service.get_reconciliation(start_date_str=inicio, end_date_str=fin)
    except Exception as e:
        api_logger.error(f"Error en /smart/hornos-reconciliacion: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


# ── Flujo Interactivo de Validación ───────────────────────────────────────────

@router.post("/smart/orquestar")
async def api_orquestar_cargue(body: OrquestarRequest) -> Dict[str, Any]:
    """
    Ejecuta orquestar(cargue_unico) de forma síncrona y devuelve el resultado
    por pieza (Validador, Razon_Ajuste) para que la UI lo muestre.
    """
    from backend.config import db_configs
    from backend.services.database_service import get_database_service

    try:
        api_logger.info(f"[Orquestar] iniciando validación para {body.cargue_unico}")
        res = orquestar(body.cargue_unico)
        if "error" in res:
            raise HTTPException(status_code=502, detail=res["error"])

        # Leer resultados por pieza desde BD
        svc = get_database_service()
        df = svc.execute_query(
            f"SELECT Orden, Posicion, Validador, Razon_Ajuste "
            f"FROM [dbo].[SF_Cargue_SAP_Hornos] "
            f"WHERE Cargue_Unico = '{body.cargue_unico}'",
            db_configs.smartfactory,
        )
        piezas = []
        if df is not None and not df.empty:
            for _, row in df.iterrows():
                piezas.append({
                    "orden":        str(row["Orden"]),
                    "posicion":     str(row["Posicion"]),
                    "validador":    int(row["Validador"]) if pd.notna(row["Validador"]) else 0,
                    "razon_ajuste": str(row["Razon_Ajuste"]) if pd.notna(row["Razon_Ajuste"]) else "",
                })
        api_logger.info(f"[Orquestar] {body.cargue_unico} → rego={res['rego']}")
        return {"rego": res["rego"], "piezas": piezas}
    except HTTPException:
        raise
    except Exception as e:
        api_logger.error(f"Error en /smart/orquestar: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/cerrar-cargue")
async def api_cerrar_cargue(body: CerrarCargueRequest) -> Dict[str, Any]:
    """
    Marca Estado_final=1 para el cargue dado.  
    Usado para h2 tras confirmar manualmente la validación, impidiendo
    que el orquestador en background lo reprocese.
    """
    import pyodbc, platform
    from backend.config import db_configs

    try:
        driver = db_configs.smartfactory.DRIVER
        if platform.system() != 'Windows' and driver == 'SQL Server':
            driver = 'ODBC Driver 18 for SQL Server'
        conn_str = (
            f"Driver={{{driver}}};"
            f"Server={db_configs.smartfactory.SERVER};"
            f"Database={db_configs.smartfactory.DB};"
            f"UID={db_configs.smartfactory.USER};"
            f"PWD={db_configs.smartfactory.PASSWORD};"
            "TrustServerCertificate=yes;"
        )
        with pyodbc.connect(conn_str) as conn:
            conn.execute(
                "UPDATE [dbo].[SF_Cargue_SAP_Hornos] SET Estado_final = 1 WHERE Cargue_Unico = ?",
                body.cargue_unico,
            )
            conn.commit()
        api_logger.info(f"[CerrarCargue] Estado_final=1 → {body.cargue_unico}")
        return {"status": "ok"}
    except Exception as e:
        api_logger.error(f"Error en /smart/cerrar-cargue: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/cancelar-cargue")
async def api_cancelar_cargue(
    body: CancelarCargueRequest,
    service: SmartBufferService = Depends(get_smart_buffer_service),
) -> Dict[str, Any]:
    """
    Abandona un cargue fallido: pone Estado_final=1 en BD y re-ejecuta
    el armador sin esas piezas para que se sugieran nuevas combinaciones.
    """
    import pyodbc, platform
    from backend.config import db_configs

    try:
        # 1. Marcar como cerrado en BD
        driver = db_configs.smartfactory.DRIVER
        if platform.system() != 'Windows' and driver == 'SQL Server':
            driver = 'ODBC Driver 18 for SQL Server'
        conn_str = (
            f"Driver={{{driver}}};"
            f"Server={db_configs.smartfactory.SERVER};"
            f"Database={db_configs.smartfactory.DB};"
            f"UID={db_configs.smartfactory.USER};"
            f"PWD={db_configs.smartfactory.PASSWORD};"
            "TrustServerCertificate=yes;"
        )
        with pyodbc.connect(conn_str) as conn:
            conn.execute(
                "UPDATE [dbo].[SF_Cargue_SAP_Hornos] SET Estado_final = 1 WHERE Cargue_Unico = ?",
                body.cargue_unico,
            )
            conn.commit()
        api_logger.info(f"[CancelarCargue] Estado_final=1 → {body.cargue_unico}")

        # 2. Rechazar las piezas del cargue (rechazo total) y re-armar
        result = service.reject(
            carro_id=body.carro_id,
            id_cargue=body.id_cargue,
            horno=body.horno,
            comentario_general="Cargue cancelado por fallo en validación",
            categoria_rechazo=None,
            piezas_cargue=[p.dict() for p in body.piezas_cargue],
            piezas_rechazadas=[],  # vacío = rechazo total
        )
        return result
    except Exception as e:
        api_logger.error(f"Error en /smart/cancelar-cargue: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/actualizar-pieza")
async def api_actualizar_pieza(body: ActualizarPiezaRequest) -> Dict[str, Any]:
    """
    Reemplaza la orden de una pieza específica del cargue en BD y
    resetea sus columnas de validación para la próxima re-orquestación.
    """
    import pyodbc, platform
    from backend.config import db_configs

    try:
        driver = db_configs.smartfactory.DRIVER
        if platform.system() != 'Windows' and driver == 'SQL Server':
            driver = 'ODBC Driver 18 for SQL Server'
        conn_str = (
            f"Driver={{{driver}}};"
            f"Server={db_configs.smartfactory.SERVER};"
            f"Database={db_configs.smartfactory.DB};"
            f"UID={db_configs.smartfactory.USER};"
            f"PWD={db_configs.smartfactory.PASSWORD};"
            "TrustServerCertificate=yes;"
        )
        with pyodbc.connect(conn_str) as conn:
            conn.execute(
                """
                UPDATE [dbo].[SF_Cargue_SAP_Hornos]
                SET Orden = ?,
                    Repeticion = COALESCE(?, Repeticion),
                    Validador = 0,
                    Resultado_Cargue = 0,
                    Razon_Ajuste = 'Corregido por operario',
                    Estado_final = 0
                WHERE Cargue_Unico = ? AND Posicion = ? AND Orden = ?
                """,
                body.orden_nueva,
                body.repeticion_nueva,
                body.cargue_unico,
                body.posicion,
                body.orden_original,
            )
            conn.commit()
        api_logger.info(
            f"[ActualizarPieza] {body.cargue_unico} pos={body.posicion}: "
            f"{body.orden_original} → {body.orden_nueva}"
        )
        return {"status": "ok", "posicion": body.posicion, "orden_nueva": body.orden_nueva}
    except Exception as e:
        api_logger.error(f"Error en /smart/actualizar-pieza: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/sugerir-ordenes")
async def api_sugerir_ordenes(body: SugerirPiezasRequest) -> Dict[str, Any]:
    """
    Retorna el Top N de OPs sugeridas para una posición que falló.
    Evalúa Cola del Buffer, Mismos Criterios de Horno, Score, y Molde en OK/Precaución.
    """
    try:
        sug = sugerir_piezas(
            horno=body.horno, 
            tipo_pieza_cod=body.tipo_pieza_cod, 
            vehiculo=body.vehiculo, 
            zfer_ref=body.zfer_ref
        )
        return {"sugerencias": sug}
    except Exception as e:
        api_logger.error(f"Error en /smart/sugerir-ordenes: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# ── Cargue Manual ─────────────────────────────────────────────────────────────

@router.get("/smart/cargue-template")
async def api_cargue_template(horno: str) -> List[Dict[str, Any]]:
    """
    Devuelve los tipos de cargue compatibles con el horno indicado.
    Horno debe ser el código largo, ej: '01-HCV001'.
    """
    from backend.smart_buffer.armador_cargues import cargar_definiciones_bd, MAPEO_HORNOS
    try:
        codigo_corto = MAPEO_HORNOS.get(horno)
        if not codigo_corto:
            raise HTTPException(status_code=400, detail=f"Horno '{horno}' no reconocido")
        definiciones = cargar_definiciones_bd()
        resultado = []
        for d in definiciones:
            if codigo_corto in d.hornos_compatibles:
                resultado.append({
                    "id_cargue": d.id_cargue,
                    "nombre": f"Cargue {d.id_cargue}",
                    "posiciones": sorted(d.posiciones_config.keys()),
                    "tipos_por_posicion": {
                        pos: tipos for pos, tipos in d.posiciones_config.items()
                    },
                })
        resultado.sort(key=lambda x: x["id_cargue"])
        return resultado
    except HTTPException:
        raise
    except Exception as e:
        api_logger.error(f"Error en /smart/cargue-template: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/buscar-orden")
async def api_buscar_orden(body: Dict[str, Any]) -> Dict[str, Any]:
    """
    Dado un número de orden, busca los datos de la pieza en BD.
    Retorna {'encontrada': False} si no existe.
    """
    from backend.services.orden_lookup_service import buscar_datos_orden
    orden = str(body.get("orden", "")).strip()
    if not orden:
        raise HTTPException(status_code=400, detail="El campo 'orden' es requerido")
    try:
        resultado = buscar_datos_orden(orden)
        return resultado
    except Exception as e:
        api_logger.error(f"Error en /smart/buscar-orden: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/smart/registrar-manual")
async def api_registrar_manual(body: RegistrarManualRequest) -> Dict[str, Any]:
    """
    Registra un cargue creado manualmente por el operario.
    Reutiliza exactamente la misma lógica de registrar_cargue() del flujo automático,
    con Razon = 'Generado por operario' para distinguirlo.
    """
    from backend.services import cargue_registro_service
    try:
        piezas = [
            {
                "orden":        p.orden,
                "posicion":     p.posicion,
                "zfer":         p.zfer or "",
                "molde_curvado": p.molde_curvado or "",
                "set_area":     p.set_area or 0.0,
                "repeticion":   p.repeticion,
            }
            for p in body.piezas
        ]
        resultado = cargue_registro_service.registrar_cargue(
            carro_id=0,          # no viene de un carro generado automáticamente
            id_cargue=body.id_cargue,
            horno=body.horno,
            id_operario=body.id_operario,
            piezas=piezas,
            razon_override="Generado por operario",
        )
        api_logger.info(
            f"[CargueManual] {resultado.get('cargue_unico')} | horno={body.horno} "
            f"| tipo={body.id_cargue} | operario={body.id_operario} "
            f"| piezas={len(piezas)}"
        )
        return resultado
    except Exception as e:
        api_logger.error(f"Error en /smart/registrar-manual: {e}")
        raise HTTPException(status_code=500, detail=str(e))
