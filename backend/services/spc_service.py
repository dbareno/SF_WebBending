# -*- coding: utf-8 -*-
"""
Servicio de Control Estadístico de Procesos (SPC)
==================================================
Análisis multivariable de especificaciones y límites de control estadísticos
para tres tablas de datos de calidad industrial.
"""

import pandas as pd
import numpy as np
import pyodbc
import logging
import math
from datetime import datetime
from typing import Dict, List, Optional, Tuple, Any
from backend.config import db_configs

logger = logging.getLogger(__name__)

# Definición de límites de proceso y columnas a analizar
CONFIG_TABLAS = {
    'agua': {
        'nombre': 'SF_Pruebas_Agua',
        'columnas': ['Zona_1', 'Zona_2', 'Zona_3', 'Zona_4', 'Zona_5', 'Zona_6', 'Zona_7', 'Zona_8'],
        'fecha_col': 'Date',
        'limite_superior': 0.35,
        'limite_inferior': None,
        'tipo_limite': 'USL'
    },
    'gasp': {
        'nombre': 'SF_Esfuerzos_GASP',
        'columnas': ['Zona_A', 'Zona_B', 'Zona_C', 'Zona_D', 'Zona_E', 'Zona_F', 'Zona_G', 'Zona_H', 'Zona_Extra', 'Zona_I'],
        'fecha_col': 'Date',
        'limite_superior': None,
        'limite_inferior': 0,
        'tipo_limite': 'LSL'
    },
    'curvbomb': {
        'nombre': 'AppLiberacionSalidaHornos_Registro',
        'columnas': ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H', 'I', 'J', 'K', 'L', 'M', 'N', 'O', 'P', 'Q', 'R', 'S', 'T'],
        'fecha_col': 'FechaRegistro',
        'limite_superior': 2.0,
        'limite_inferior': None,
        'tipo_limite': 'USL',
        'limite_especial': {
            'pieza_valores': ['0', '9'],
            'columnas_especiales': ['Q', 'R', 'S', 'T', 'A', 'E', 'F', 'G', 'H', 'I'],
            'limite_superior_especial': 2.5
        }
    }
}


def conexion_sql(db_config, query: str) -> pd.DataFrame:
    """Ejecuta consulta SQL y retorna DataFrame"""
    conn_str = (
        f"Driver={db_config.DRIVER};"
        f"Server={db_config.SERVER};"
        f"Database={db_config.DB};"
        f"UID={db_config.USER};"
        f"PWD={db_config.PASSWORD};"
        "TrustServerCertificate=yes;"
        "Connection Timeout=60;"
    )
    with pyodbc.connect(conn_str) as conn:
        df = pd.read_sql(query, conn)
    logger.info(f"Consulta ejecutada. Registros: {len(df)}")
    return df


def limpiar_para_json(obj):
    """Convierte NaN e Infinity a None para que sean compatibles con JSON"""
    if isinstance(obj, dict):
        return {k: limpiar_para_json(v) for k, v in obj.items()}
    elif isinstance(obj, list):
        return [limpiar_para_json(v) for v in obj]
    elif isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
    return obj


def cargar_dataframe(tipo_tabla: str) -> pd.DataFrame:
    """Carga DataFrame desde SQL Server según tipo de tabla"""
    config = CONFIG_TABLAS[tipo_tabla]
    
    if tipo_tabla == 'agua':
        query = """
            SELECT [Date],[Nombre],[Orden],[Tipo_Prueba],[Tipo_Pieza]
                ,[Zona_1],[Zona_2],[Zona_3],[Zona_4],[Zona_5],[Zona_6],[Zona_7],[Zona_8]
                ,[Gap_interno],[Foto],[Nota]
            FROM [SmartFactory].[dbo].[SF_Pruebas_Agua]
        """
        return conexion_sql(db_configs.smartfactory, query)
    
    elif tipo_tabla == 'gasp':
        query = """
            SELECT [Date],[Orden],[ClaveModelo],[Zona_A],[Zona_B],[Zona_C]
                ,[Zona_D],[Zona_E],[Zona_F],[Zona_G],[Zona_H]
                ,[Nota],[Plano_Curvo],[Zona_Extra],[Zona_I]
            FROM [SmartFactory].[dbo].[SF_Esfuerzos_GASP]
        """
        return conexion_sql(db_configs.smartfactory, query)
    
    elif tipo_tabla == 'curvbomb':
        query = """
            SELECT [FechaRegistro],[OP],[Pieza],[Estado],[Autoriza],[Defecto],[Comentarios]
            ,[A],[B],[C],[D],[E],[F],[G],[H],[I],[J],[K],[L],[M],[N],[O],[P],[Q],[R],[S],[T]
            ,[BombaArriba],[BombaAbajo],[BombaA],[BombaBCentral],[BombaC],[BombaDCentral]
            ,[NumHerramental] FROM [dbo].[AppLiberacionSalidaHornos_Registro]
            WHERE FechaRegistro >= DATEADD(MONTH, -12, CAST(GETDATE() AS DATE))
        """
        return conexion_sql(db_configs.productivity, query)
    
    raise ValueError(f"Tipo de tabla no válido: {tipo_tabla}")


def calcular_limites_estadisticos(serie: pd.Series) -> Dict[str, float]:
    """
    Calcula límites de control estadísticos usando método robusto (Mediana y MAD).
    Retorna dict con LIC, LSC, media, mediana, desv_est
    """
    serie_limpia = pd.to_numeric(serie, errors='coerce').dropna()
    
    if len(serie_limpia) < 3:
        return {
            'LIC': None, 'LSC': None, 'media': None, 
            'mediana': None, 'desv_est': None, 'min': None, 
            'max': None, 'count': 0
        }
    
    media = float(serie_limpia.mean())
    mediana = float(serie_limpia.median())
    desv_est = float(serie_limpia.std())
    
    # Usar método robusto: Mediana ± 3*MAD
    mad = np.median(np.abs(serie_limpia - mediana))
    
    # Convertir MAD a sigma equivalente (factor ~1.4826 para distribución normal)
    sigma_robusto = mad / 0.6745 if mad > 0 else desv_est
    
    lsc = mediana + 3 * sigma_robusto
    lic = mediana - 3 * sigma_robusto
    
    return {
        'LIC': float(lic),
        'LSC': float(lsc),
        'media': media,
        'mediana': mediana,
        'desv_est': desv_est,
        'min': float(serie_limpia.min()),
        'max': float(serie_limpia.max()),
        'count': int(len(serie_limpia))
    }


def obtener_limites_proceso(tipo_tabla: str, columna: str, df: pd.DataFrame = None) -> Dict[str, Optional[float]]:
    """Retorna los límites de especificación (proceso) según la tabla y columna"""
    config = CONFIG_TABLAS[tipo_tabla]
    
    limites = {
        'USL': config.get('limite_superior'),
        'LSL': config.get('limite_inferior'),
        'tipo': config.get('tipo_limite')
    }
    
    # Manejo especial para tabla curvbomb
    if tipo_tabla == 'curvbomb' and 'limite_especial' in config and df is not None:
        limite_especial = config['limite_especial']
        if columna in limite_especial['columnas_especiales']:
            limites['USL'] = limite_especial['limite_superior_especial']
    
    return limites


def detectar_violaciones(serie: pd.Series, fecha_serie: pd.Series, limites_est: Dict,
                        limites_proc: Dict) -> Dict[str, List]:
    """
    Detecta violaciones de límites estadísticos y de proceso.
    Retorna dict con listas de violaciones por tipo.
    """
    serie_limpia = pd.to_numeric(serie, errors='coerce')
    
    violaciones = {
        'estadistico_superior': [],
        'estadistico_inferior': [],
        'proceso_superior': [],
        'proceso_inferior': [],
        'todas': []
    }
    
    for idx, (valor, fecha) in enumerate(zip(serie_limpia, fecha_serie)):
        if pd.isna(valor):
            continue
        
        tipo_viola = None
        limite_violado = None
        
        # Verificar violaciones de límites estadísticos
        if limites_est['LSC'] is not None and valor > limites_est['LSC']:
            violaciones['estadistico_superior'].append({
                'fecha': str(fecha),
                'valor': float(valor),
                'limite': limites_est['LSC']
            })
            tipo_viola = 'estadístico superior'
            limite_violado = limites_est['LSC']
        
        elif limites_est['LIC'] is not None and valor < limites_est['LIC']:
            violaciones['estadistico_inferior'].append({
                'fecha': str(fecha),
                'valor': float(valor),
                'limite': limites_est['LIC']
            })
            tipo_viola = 'estadístico inferior'
            limite_violado = limites_est['LIC']
        
        # Verificar violaciones de límites de proceso
        if limites_proc['USL'] is not None and valor > limites_proc['USL']:
            violaciones['proceso_superior'].append({
                'fecha': str(fecha),
                'valor': float(valor),
                'limite': limites_proc['USL']
            })
            tipo_viola = 'proceso superior'
            limite_violado = limites_proc['USL']
        
        elif limites_proc['LSL'] is not None and valor < limites_proc['LSL']:
            violaciones['proceso_inferior'].append({
                'fecha': str(fecha),
                'valor': float(valor),
                'limite': limites_proc['LSL']
            })
            tipo_viola = 'proceso inferior'
            limite_violado = limites_proc['LSL']
        
        if tipo_viola:
            violaciones['todas'].append({
                'fecha': str(fecha),
                'valor': float(valor),
                'limite': limite_violado,
                'tipo': tipo_viola
            })
    
    return violaciones


def analizar_columna(tipo_tabla: str, columna: str) -> Dict:
    """
    Realiza análisis completo de una columna: limpieza, estadísticos,
    límites y detección de violaciones.
    Si columna == 'Todas', combina todas las columnas en un solo análisis.
    """
    logger.info(f"Analizando columna {columna} de tabla {tipo_tabla}")
    
    # Cargar datos
    df = cargar_dataframe(tipo_tabla)
    config = CONFIG_TABLAS[tipo_tabla]
    fecha_col = config['fecha_col']
    
    # Determinar si es análisis combinado
    es_todas = (columna == 'Todas')
    
    if es_todas:
        # Combinar todas las columnas en una sola serie
        columnas_analizar = config['columnas']
        logger.info(f"Análisis combinado de {len(columnas_analizar)} columnas")
        
        # Crear lista para almacenar todos los valores con sus fechas
        valores_combinados = []
        fechas_combinadas = []
        
        for col in columnas_analizar:
            df_temp = df[[fecha_col, col]].copy()
            df_temp[fecha_col] = pd.to_datetime(df_temp[fecha_col], errors='coerce')
            df_temp[col] = pd.to_numeric(df_temp[col], errors='coerce')
            df_temp = df_temp.dropna()
            
            valores_combinados.extend(df_temp[col].tolist())
            fechas_combinadas.extend(df_temp[fecha_col].tolist())
        
        if len(valores_combinados) == 0:
            logger.warning(f"No hay datos válidos en ninguna columna")
            return {
                'success': False,
                'error': 'No hay datos válidos en ninguna columna'
            }
        
        # Crear DataFrame combinado
        df_temp = pd.DataFrame({
            fecha_col: fechas_combinadas,
            'valor_combinado': valores_combinados
        })
        df_temp = df_temp.sort_values(fecha_col)
        columna_analisis = 'valor_combinado'
        
    else:
        # Análisis de columna individual
        df_temp = df[[fecha_col, columna]].copy()
        df_temp[fecha_col] = pd.to_datetime(df_temp[fecha_col], errors='coerce')
        df_temp[columna] = pd.to_numeric(df_temp[columna], errors='coerce')
        
        # Eliminar nulos
        df_temp = df_temp.dropna()
        
        if len(df_temp) == 0:
            logger.warning(f"Columna {columna} sin datos válidos")
            return {
                'success': False,
                'error': f'No hay datos válidos para la columna {columna}'
            }
        
        # Ordenar por fecha
        df_temp = df_temp.sort_values(fecha_col)
        columna_analisis = columna
    
    # Calcular límites
    limites_est = calcular_limites_estadisticos(df_temp[columna_analisis])
    limites_proc = obtener_limites_proceso(tipo_tabla, columna, df)
    
    # Detectar violaciones
    violaciones = detectar_violaciones(
        df_temp[columna_analisis],
        df_temp[fecha_col],
        limites_est,
        limites_proc
    )
    
    # Preparar datos para gráfico
    datos_grafico = preparar_datos_grafico(df_temp, columna_analisis, fecha_col, limites_est, limites_proc, violaciones)
    
    resultado = {
        'success': True,
        'columna': columna,
        'tipo_tabla': tipo_tabla,
        'tabla_nombre': config['nombre'],
        'limites_estadisticos': limites_est,
        'limites_proceso': limites_proc,
        'violaciones': violaciones,
        'total_violaciones': len(violaciones['todas']),
        'grafico_data': datos_grafico
    }
    
    return limpiar_para_json(resultado)


def preparar_datos_grafico(df: pd.DataFrame, columna: str, fecha_col: str, 
                          limites_est: Dict, limites_proc: Dict, violaciones: Dict) -> Dict:
    """Prepara datos para visualización con Plotly"""
    
    # Serie principal
    serie_principal = {
        'x': df[fecha_col].dt.strftime('%Y-%m-%d %H:%M:%S').tolist(),
        'y': df[columna].tolist(),
        'type': 'scatter',
        'mode': 'lines+markers',
        'name': 'Valor medido',
        'line': {'color': 'steelblue', 'width': 2},
        'marker': {'size': 4}
    }
    
    # Media móvil (7 puntos)
    media_movil = df[columna].rolling(window=7, center=True).mean()
    serie_media_movil = {
        'x': df[fecha_col].dt.strftime('%Y-%m-%d %H:%M:%S').tolist(),
        'y': media_movil.tolist(),
        'type': 'scatter',
        'mode': 'lines',
        'name': 'Media móvil (7 puntos)',
        'line': {'color': 'navy', 'width': 2, 'dash': 'dash'}
    }
    
    # Violaciones
    violaciones_scatter = None
    if violaciones['todas']:
        violaciones_scatter = {
            'x': [v['fecha'] for v in violaciones['todas']],
            'y': [v['valor'] for v in violaciones['todas']],
            'type': 'scatter',
            'mode': 'markers',
            'name': 'Violaciones',
            'marker': {'color': 'red', 'size': 12, 'symbol': 'x', 'line': {'color': 'darkred', 'width': 2}}
        }
    
    series = [serie_principal, serie_media_movil]
    if violaciones_scatter:
        series.append(violaciones_scatter)
    
    # Líneas de límites
    shapes = []
    
    if limites_est['LSC'] is not None:
        shapes.append({
            'type': 'line',
            'x0': 0, 'x1': 1, 'xref': 'paper',
            'y0': limites_est['LSC'], 'y1': limites_est['LSC'],
            'line': {'color': 'orange', 'width': 2, 'dash': 'dash'}
        })
    
    if limites_est['LIC'] is not None:
        shapes.append({
            'type': 'line',
            'x0': 0, 'x1': 1, 'xref': 'paper',
            'y0': limites_est['LIC'], 'y1': limites_est['LIC'],
            'line': {'color': 'orange', 'width': 2, 'dash': 'dash'}
        })
    
    if limites_proc['USL'] is not None:
        shapes.append({
            'type': 'line',
            'x0': 0, 'x1': 1, 'xref': 'paper',
            'y0': limites_proc['USL'], 'y1': limites_proc['USL'],
            'line': {'color': 'red', 'width': 2.5}
        })
    
    if limites_proc['LSL'] is not None:
        shapes.append({
            'type': 'line',
            'x0': 0, 'x1': 1, 'xref': 'paper',
            'y0': limites_proc['LSL'], 'y1': limites_proc['LSL'],
            'line': {'color': 'red', 'width': 2.5}
        })
    
    return {
        'series': series,
        'shapes': shapes
    }


def consultar_orden(numero_orden: str) -> Dict:
    """
    Busca una orden específica directamente desde la base de datos.
    Retorna DataFrames con datos filtrados por Orden/OP en cada tabla.
    """
    logger.info(f"Consultando orden: {numero_orden}")
    
    resultado = {
        'agua': None,
        'gasp': None,
        'curvbomb': None
    }
    
    numero_orden_limpio = str(numero_orden).strip()
    
    # Query para agua
    try:
        query_agua = f"""
            SELECT [Date],[Nombre],[Orden],[Tipo_Prueba],[Tipo_Pieza]
                ,[Zona_1],[Zona_2],[Zona_3],[Zona_4],[Zona_5],[Zona_6],[Zona_7],[Zona_8]
                ,[Gap_interno],[Foto],[Nota]
            FROM [SmartFactory].[dbo].[SF_Pruebas_Agua]
            WHERE CAST([Orden] AS VARCHAR) = '{numero_orden_limpio}'
        """
        df_agua = conexion_sql(db_configs.smartfactory, query_agua)
        if len(df_agua) > 0:
            resultado['agua'] = df_agua.to_dict('records')
            logger.info(f"Encontrados {len(df_agua)} registros en tabla agua")
    except Exception as e:
        logger.error(f"Error consultando orden en tabla agua: {e}")
    
    # Query para gasp
    try:
        query_gasp = f"""
            SELECT [Date],[Orden],[ClaveModelo],[Zona_A],[Zona_B],[Zona_C]
                ,[Zona_D],[Zona_E],[Zona_F],[Zona_G],[Zona_H]
                ,[Nota],[Plano_Curvo],[Zona_Extra],[Zona_I]
            FROM [SmartFactory].[dbo].[SF_Esfuerzos_GASP]
            WHERE CAST([Orden] AS VARCHAR) = '{numero_orden_limpio}'
        """
        df_gasp = conexion_sql(db_configs.smartfactory, query_gasp)
        if len(df_gasp) > 0:
            resultado['gasp'] = df_gasp.to_dict('records')
            logger.info(f"Encontrados {len(df_gasp)} registros en tabla gasp")
    except Exception as e:
        logger.error(f"Error consultando orden en tabla gasp: {e}")
    
    # Query para curvbomb
    try:
        query_curvbomb = f"""
            SELECT [FechaRegistro],[OP],[Pieza],[Estado],[Autoriza],[Defecto],[Comentarios]
            ,[A],[B],[C],[D],[E],[F],[G],[H],[I],[J],[K],[L],[M],[N],[O],[P],[Q],[R],[S],[T]
            ,[BombaArriba],[BombaAbajo],[BombaA],[BombaBCentral],[BombaC],[BombaDCentral]
            ,[NumHerramental] FROM [dbo].[AppLiberacionSalidaHornos_Registro]
            WHERE CAST([OP] AS VARCHAR) = '{numero_orden_limpio}'
            AND FechaRegistro >= DATEADD(MONTH, -12, CAST(GETDATE() AS DATE))
        """
        df_curvbomb = conexion_sql(db_configs.productivity, query_curvbomb)
        if len(df_curvbomb) > 0:
            resultado['curvbomb'] = df_curvbomb.to_dict('records')
            logger.info(f"Encontrados {len(df_curvbomb)} registros en tabla curvbomb")
    except Exception as e:
        logger.error(f"Error consultando orden en tabla curvbomb: {e}")
    
    total_encontrados = sum(1 for v in resultado.values() if v is not None)
    
    return {
        'success': True,
        'numero_orden': numero_orden_limpio,
        'total_tablas_con_datos': total_encontrados,
        'resultados': resultado,
        'config_tablas': CONFIG_TABLAS
    }
