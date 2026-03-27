# -*- coding: utf-8 -*-
"""
API Router para análisis de horno
==================================
"""

from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from typing import Optional, Dict, List, Any
from datetime import datetime, timedelta
import io
import base64
import matplotlib.pyplot as plt

from backend.services.thermal_analysis_service import get_thermal_service
from backend.utils.logger import api_logger

router = APIRouter()


class ThermalAnalysisRequest(BaseModel):
    """Request para análisis térmico"""
    horno: str
    start_time: str
    end_time: str
    filtro_cabinas: Optional[str] = None
    señales_seleccionadas: Optional[List[str]] = None  # Filtro adicional de señales


class ThermalAnalysisResponse(BaseModel):
    """Response del análisis térmico"""
    success: bool
    horno: str
    ciclos: Dict
    grafico_base64: Optional[str] = None
    series: Optional[list] = None
    error: Optional[str] = None


@router.post("/analyze-cycles", response_model=ThermalAnalysisResponse)
async def analyze_thermal_cycles(request: ThermalAnalysisRequest):
    """
    Analiza ciclos térmicos de un horno en un rango de tiempo
    
    Args:
        request: Datos del análisis (horno, tiempos, filtros)
    
    Returns:
        Análisis de ciclos y gráfico en base64
    """
    try:
        api_logger.info(f"Análisis de ciclos: {request.horno} ({request.start_time} - {request.end_time})")
        
        service = get_thermal_service()
        
        # Ejecutar análisis
        ciclos, figura, horno, series_data = service.analizar_ciclos(
            start_time=request.start_time,
            end_time=request.end_time,
            horno=request.horno,
            filtro_cabinas=request.filtro_cabinas,
            señales_seleccionadas=request.señales_seleccionadas
        )
        
        # Convertir figura a base64
        buf = io.BytesIO()
        figura.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        buf.seek(0)
        grafico_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        plt.close(figura)
        
        return ThermalAnalysisResponse(
            success=True,
            horno=horno,
            ciclos=ciclos,
            grafico_base64=grafico_base64,
            series=series_data
        )
        
    except Exception as e:
        api_logger.error(f"Error en análisis de ciclos: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/export-cycles")
async def export_thermal_cycles_excel(request: ThermalAnalysisRequest):
    """
    Genera y descarga un archivo Excel con los datos de ciclos térmicos
    Args:
        request: Datos del análisis (horno, tiempos, filtros)
    Returns:
        Archivo Excel (.xlsx) para descarga
    """
    try:
        api_logger.info(f"Exportando ciclos a Excel: {request.horno} ({request.start_time})")
        
        service = get_thermal_service()
        import pandas as pd
        
        # 1. Ejecutar análisis para obtener los datos
        ciclos, _, horno, series_data = service.analizar_ciclos(
            start_time=request.start_time,
            end_time=request.end_time,
            horno=request.horno,
            filtro_cabinas=request.filtro_cabinas
        )
        plt.close(_)  # Cerrar figura no utilizada
        
        # 2. Preparar Buffer en Memoria
        output = io.BytesIO()
        
        # 3. Crear Excel usando Pandas ExcelWriter
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            
            # --- HOJA 0: INFORMACIÓN ---
            df_info = pd.DataFrame([
                {"Parametro": "Horno", "Valor": request.horno},
                {"Parametro": "Inicio", "Valor": request.start_time},
                {"Parametro": "Fin", "Valor": request.end_time},
                {"Parametro": "Filtro", "Valor": request.filtro_cabinas or "Ninguno"}
            ])
            df_info.to_excel(writer, sheet_name='Info', index=False)

            # --- HOJA 1: RESUMEN DE CICLOS ---
            resumen_data = []
            if ciclos:
                for señal_nombre, datos in ciclos.items():
                    resumen_data.append({
                        "Señal": señal_nombre,
                        "Temp. Max (°C)": datos['max_temp'],
                        "Temp. Min (°C)": datos['min_temp'],
                        "Ciclos Detectados": len(datos['duraciones']),
                        "Pendiente Tendencia": datos['tendencia_pendiente'],
                        "R2 Tendencia": datos['tendencia_r2'],
                        "Tiempo Curvado Prom (min)": datos['tiempo_curvado']
                    })
                
                df_resumen = pd.DataFrame(resumen_data)
                df_resumen.to_excel(writer, sheet_name='Resumen Ciclos', index=False)
            
            # --- HOJA 2: DATOS DE LA GRÁFICA (SERIES TEMPORALES) ---
            if series_data:
                grafica_dict = {}
                
                for serie in series_data:
                    nombre = serie.get('name', 'Serie')
                    
                    # La estructura en thermal_analysis_service.py es 'x': lista_tiempos, 'y': lista_valores
                    # No es lista de tuplas [time, val]
                    times = serie.get('x', [])
                    values = serie.get('y', [])
                    
                    # times ya viene como string ISO en el servicio (tiempos_iso)
                    # values es lista de floats
                    
                    if times:
                         grafica_dict[f"Tiempo - {nombre}"] = pd.Series(times)
                         grafica_dict[f"Temp - {nombre}"] = pd.Series(values)
                
                if grafica_dict:
                    df_grafica = pd.DataFrame(grafica_dict)
                    df_grafica.to_excel(writer, sheet_name='Datos Grafica', index=False)

        output.seek(0)
        
        filename = f"Analisis_Ciclos_{request.horno}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        
        headers = {
            'Content-Disposition': f'attachment; filename="{filename}"'
        }
        
        return StreamingResponse(
            output, 
            headers=headers, 
            media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        )

    except Exception as e:
        api_logger.error(f"Error exportando Excel: {e}")
        # En caso de error en StreamingResponse es complejo retornar JSON, 
        # pero si falla antes del return, lanzamos HTTPException
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/analyze-cooling")
async def analyze_cooling(request: ThermalAnalysisRequest):
    """
    Analiza proceso de enfriamiento con validación de estándares
    
    Returns:
        Resultados de enfriamiento, gráficos, alertas y tablas de gradientes
    """
    try:
        api_logger.info(f"Análisis de enfriamiento: {request.horno}")
        
        service = get_thermal_service()
        
        # Ejecutar análisis mejorado
        (resultados, figura, series_data, ciclo_series, 
         alertas_curvado, alertas_enf1, gradientes_tabla) = service.analizar_enfriamiento(
            start_time=request.start_time,
            end_time=request.end_time,
            horno=request.horno
        )
        
        # Convertir figura a base64
        buf = io.BytesIO()
        figura.savefig(buf, format='png', dpi=100, bbox_inches='tight')
        buf.seek(0)
        grafico_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        plt.close(figura)
        
        return {
            "success": True,
            "horno": request.horno,
            "resultados": resultados,
            "grafico_base64": grafico_base64,
            "series": series_data,
            "ciclo_series": ciclo_series,
            "alertas_curvado": alertas_curvado,
            "alertas_enf1": alertas_enf1,
            "gradientes_tabla": gradientes_tabla,
            "resumen": {
                "total_alertas_curvado": len(alertas_curvado),
                "total_alertas_enf1": len(alertas_enf1),
                "total_alertas": len(alertas_curvado) + len(alertas_enf1),
                "total_gradientes": len(gradientes_tabla)
            }
        }
        
    except Exception as e:
        api_logger.error(f"Error en análisis de enfriamiento: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/signals/{horno}")
async def get_horno_signals(horno: str):
    """
    Retorna las señales disponibles para un horno de forma instantánea,
    sin ejecutar queries pesados a la base de datos.
    
    Args:
        horno: Código del horno (ej: 01-HCV001)
    
    Returns:
        Lista de señales disponibles para el horno
    """
    try:
        from backend.services.database_service import get_database_service
        db_service = get_database_service()
        signals = db_service.get_signals_for_horno(horno)
        
        if not signals:
            raise HTTPException(status_code=404, detail=f"Horno no encontrado: {horno}")
        
        return {
            "success": True,
            "horno": horno,
            "signals": signals,
            "total": len(signals)
        }
    except HTTPException:
        raise
    except Exception as e:
        api_logger.error(f"Error obteniendo señales de {horno}: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/furnaces")
async def get_available_furnaces():
    """Retorna lista de hornos disponibles"""
    return {
        "success": True,
        "furnaces": [
            {"id": "01-HCV001", "name": "Horno de Curvado 1", "type": "Curvado"},
            {"id": "01-HCV002", "name": "Horno de Curvado 2", "type": "Curvado"},
            {"id": "01-HCV10", "name": "Horno de Curvado 10", "type": "Curvado"},
            {"id": "01-HCS01", "name": "Horno de Secado S1", "type": "Secado"},
            {"id": "01-HCS02", "name": "Horno de Secado S2", "type": "Secado"},
            {"id": "01-HCS03", "name": "Horno de Secado S3", "type": "Secado"},
        ]
    }


class RecipeAuditRequest(BaseModel):
    """Request para auditoría de recetas"""
    horno: str
    start_time: str  # Formato: 'YYYY-MM-DD HH:MM:SS'
    hours_duration: int  # Horas a sumar al start_time
    tipo_cabinas: str  # "Precalentamientos" o "Enfriamientos"


class RecipeAuditResponse(BaseModel):
    """Response de auditoría de recetas"""
    success: bool
    horno: str
    start_time: str
    end_time: str
    tipo_cabinas: str
    tiempo_total_curvado_min: int
    tiempo_total_curvado_h: str
    total_señales: int
    grafico_base64: Optional[str] = None
    series: Optional[list] = None
    axhlines: Optional[list] = None
    resultados_señales: Optional[Dict] = None
    grafico_alertas_base64: Optional[str] = None
    alertas_series: Optional[list] = None
    total_alertas_agrupadas: Optional[int] = None
    total_alertas_puntos: Optional[int] = None
    error: Optional[str] = None


@router.post("/analyze-recipe-audit", response_model=RecipeAuditResponse)
async def analyze_recipe_audit(request: RecipeAuditRequest):
    """
    Analiza ciclos térmicos para auditoría de recetas
    
    Args:
        request: Datos del análisis (horno, start_time, hours_duration, tipo_cabinas)
    
    Returns:
        Análisis de auditoría con gráfico y resultados por señal
    """
    try:
        # Calcular end_time
        start_dt = datetime.strptime(request.start_time, '%Y-%m-%d %H:%M:%S')
        end_dt = start_dt + timedelta(hours=request.hours_duration)
        end_time = end_dt.strftime('%Y-%m-%d %H:%M:%S')
        
        api_logger.info(
            f"Iniciando auditoría de recetas - Horno: {request.horno}, "
            f"Tipo: {request.tipo_cabinas}, Periodo: {request.start_time} - {end_time}"
        )
        
        # Obtener servicio y ejecutar análisis
        service = get_thermal_service()
        resultados, fig, series_data, axhlines_config, resumen, fig_alertas, alertas_series = service.analizar_auditoria_recetas(
            request.start_time,
            end_time,
            request.horno,
            request.tipo_cabinas
        )
        
        # Convertir figura principal a base64
        buf = io.BytesIO()
        fig.savefig(buf, format='png', bbox_inches='tight', dpi=100)
        buf.seek(0)
        grafico_base64 = base64.b64encode(buf.read()).decode('utf-8')
        buf.close()
        
        # Convertir figura de alertas a base64
        buf_alertas = io.BytesIO()
        fig_alertas.savefig(buf_alertas, format='png', bbox_inches='tight', dpi=100)
        buf_alertas.seek(0)
        grafico_alertas_base64 = base64.b64encode(buf_alertas.read()).decode('utf-8')
        buf_alertas.close()
        
        plt.close(fig)
        plt.close(fig_alertas)
        
        api_logger.info(
            f"Auditoría completada - {resumen['total_señales']} señales analizadas, "
            f"{resumen['total_alertas_agrupadas']} alertas (agrupadas), "
            f"{resumen['total_alertas_puntos']} puntos de alerta"
        )
        
        return RecipeAuditResponse(
            success=True,
            horno=request.horno,
            start_time=request.start_time,
            end_time=end_time,
            tipo_cabinas=request.tipo_cabinas,
            tiempo_total_curvado_min=resumen['tiempo_total_curvado_min'],
            tiempo_total_curvado_h=resumen['tiempo_total_curvado_h'],
            total_señales=resumen['total_señales'],
            grafico_base64=grafico_base64,
            series=series_data,
            axhlines=axhlines_config,
            resultados_señales=resultados,
            grafico_alertas_base64=grafico_alertas_base64,
            alertas_series=alertas_series,
            total_alertas_agrupadas=resumen['total_alertas_agrupadas'],
            total_alertas_puntos=resumen['total_alertas_puntos']
        )
        
    except Exception as e:
        api_logger.error(f"Error en auditoría de recetas: {str(e)}", exc_info=True)
        raise HTTPException(
            status_code=500,
            detail=f"Error en la auditoría de recetas: {str(e)}"
        )


# ==========================================
# ANÁLISIS DE TIEMPOS MUERTOS
# ==========================================

from backend.services.downtime_service import get_downtime_service

class DowntimeAuditResponse(BaseModel):
    """Response de auditoría de tiempos muertos"""
    success: bool
    horno: str
    start_time: str
    tipo_cabinas: str
    global_inactive_minutes: float
    signals_analysis: Dict
    grafico_series: List[Dict]
    error: Optional[str] = None

@router.post("/analyze-downtime", response_model=DowntimeAuditResponse)
async def analyze_downtime(request: RecipeAuditRequest):
    """
    Analiza tiempos muertos (inactividad térmica) usando el algoritmo de Diego.
    Detecta puntos estables por vecindad y los filtra por banda de temperatura.
    """
    try:
        api_logger.info(
            f"Análisis de tiempos muertos - Horno: {request.horno}, "
            f"Tipo: {request.tipo_cabinas}, Inicio: {request.start_time}"
        )
        
        service = get_downtime_service()
        
        # Ejecutar análisis con parámetros de Diego
        results = service.analyze_downtime(
            horno=request.horno,
            start_time=request.start_time,
            hours_duration=request.hours_duration,
            tipo_cabinas=request.tipo_cabinas,
            temp_threshold=5.0,              # Umbral de temperatura (°C)
            time_threshold_min=100.0,        # Umbral de tiempo (min)
            neighbors=3.5,                   # Número de vecinos
            inactive_temp_threshold=590,     # Límite superior
            inactive_temp_min_threshold=200  # Límite inferior
        )
        
        if not results['success']:
            return DowntimeAuditResponse(
                success=False,
                horno=request.horno,
                start_time=request.start_time,
                tipo_cabinas=request.tipo_cabinas,
                global_inactive_minutes=0,
                signals_analysis={},
                grafico_series=[],
                error=results.get('error', 'Error desconocido en el análisis')
            )
        
        api_logger.info(
            f"Análisis completado - {results['global_inactive_minutes']} min totales de TM"
        )
        
        return DowntimeAuditResponse(
            success=True,
            horno=results['horno'],
            start_time=results['start_time'],
            tipo_cabinas=results['tipo_cabinas'],
            global_inactive_minutes=results['global_inactive_minutes'],
            signals_analysis=results['signals_analysis'],
            grafico_series=results['grafico_series']
        )

    except Exception as e:
        api_logger.error(f"Error en análisis de tiempos muertos: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

class BatchDowntimeResponse(BaseModel):
    """Respuesta para análisis de hornos batch en conjunto."""
    success: bool
    start_time: str
    end_time: str
    hornos: Dict[str, Any]  # Resultados independientes por cada horno batch
    error: Optional[str] = None

@router.post("/analyze-batch-downtime", response_model=BatchDowntimeResponse)
async def api_analyze_batch_downtime(request: RecipeAuditRequest):
    """
    Ejecuta el análisis de tiempos muertos para múltiples Hornos Batch a la vez.
    """
    try:
        from datetime import datetime, timedelta
        start_dt = datetime.strptime(request.start_time, '%Y-%m-%d %H:%M:%S')
        end_dt = start_dt + timedelta(hours=request.hours_duration)
        end_time = end_dt.strftime('%Y-%m-%d %H:%M:%S')

        api_logger.info(f"Análisis Batch TM: {request.start_time} - {end_time}")
        
        service = get_downtime_service()
        hornos_batch = {
            "H10": "01-HCV10",
            "HS1": "01-HCS01",
            "HS2": "01-HCS02",
            "HS3": "01-HCS03",
        }
        
        resultados = {}
        for key, horno_id in hornos_batch.items():
            res = service.analyze_batch_downtime(
                horno=horno_id,
                start_time=request.start_time,
                end_time=end_time
            )
            resultados[key] = res
            
        return BatchDowntimeResponse(
            success=True,
            start_time=request.start_time,
            end_time=end_time,
            hornos=resultados
        )
        
    except Exception as e:
        api_logger.error(f"Error en análisis batch TM: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
