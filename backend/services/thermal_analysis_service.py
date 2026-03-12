# -*- coding: utf-8 -*-
"""
Thermal Analysis Service - Integración del código CicloTermicoAnalyzer del usuario
===================================================================================
Este módulo integra el código existente del usuario para análisis de ciclos térmicos.
Proporciona funcionalidades de:
- Análisis de rampas térmicas
- Detección de picos y ciclos
- Cálculo de gradientes
- Análisis de enfriamiento
- Exportación a Excel y visualizaciones
"""

import matplotlib
matplotlib.use('Agg')  # Backend no interactivo para servidor

import matplotlib.pyplot as plt
from datetime import datetime, timedelta
import pandas as pd
import numpy as np
from scipy.signal import find_peaks
from numpy.polynomial import Polynomial
from typing import Dict, List, Tuple, Optional

from backend.services.database_service import get_database_service
from backend.utils.logger import thermal_logger


class ThermalAnalysisService:
    """
    Servicio para análisis de ciclos térmicos
    Basado en CicloTermicoAnalyzer del usuario
    """
    
    CMAP = 'tab10'  # Colormap para gráficos
    
    # Estándares de temperatura para validación
    CURVADO_TEMP_MIN = 518  # 520 - 2
    CURVADO_TEMP_MAX = 522  # 520 + 2
    ENF1_TEMP_MIN = 470     # 475 - 5
    ENF1_TEMP_MAX = 480     # 475 + 5
    
    def __init__(self):
        self.logger = thermal_logger
        self.db_service = get_database_service()
    
    def validar_estandares(self, df: pd.DataFrame, tabla: str) -> List[Dict]:
        """Valida estándares de temperatura para Curvado y ENF1"""
        alertas = []
        
        if 'Curvado' in tabla and 'TemperaturaControl' in tabla:
            # Validar temperatura de curvado < 520±2°C
            datos_bajo_estandar = df[df['DATO'] < self.CURVADO_TEMP_MIN].copy()
            for _, row in datos_bajo_estandar.iterrows():
                delta = float(row['DATO']) - 520
                alertas.append({
                    'tipo': 'CURVADO',
                    'tiempo': row['TIEMPO'].isoformat() if hasattr(row['TIEMPO'], 'isoformat') else str(row['TIEMPO']),
                    'temp_ejecutada': round(float(row['DATO']), 1),
                    'temp_limite': '520±2°C',
                    'limite_numerico': 520,
                    'delta': round(delta, 1),
                    'severidad': 'error'
                })
        
        elif 'E1_TemperaturaControl' in tabla:
            # Validar temperatura de ENF1 > 475±5°C
            datos_sobre_estandar = df[df['DATO'] > self.ENF1_TEMP_MAX].copy()
            for _, row in datos_sobre_estandar.iterrows():
                delta = float(row['DATO']) - 475
                alertas.append({
                    'tipo': 'ENF1',
                    'tiempo': row['TIEMPO'].isoformat() if hasattr(row['TIEMPO'], 'isoformat') else str(row['TIEMPO']),
                    'temp_ejecutada': round(float(row['DATO']), 1),
                    'temp_limite': '475±5°C',
                    'limite_numerico': 475,
                    'delta': round(delta, 1),
                    'severidad': 'warning'
                })
        
        return alertas
    
    @staticmethod
    def detectar_picos(signal: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Detecta picos mínimos y máximos en una señal"""
        min_peaks, _ = find_peaks(-signal, distance=70, prominence=10)
        max_peaks, _ = find_peaks(signal, distance=70, prominence=10)
        return min_peaks, max_peaks
    
    @staticmethod
    def procesar_picos(df: pd.DataFrame, min_peaks, max_peaks) -> pd.DataFrame:
        """Procesa y combina los picos detectados con cálculos de tiempo y gradiente"""
        # Crear DataFrame combinado de picos
        picos = pd.DataFrame({
            'Time': np.concatenate([df.iloc[min_peaks]['TIEMPO'].values,
                                   df.iloc[max_peaks]['TIEMPO'].values]),
            'Valor_Pico': np.concatenate([df.iloc[min_peaks]['DATO'].values,
                                        df.iloc[max_peaks]['DATO'].values]),
            'Tipo': ['Min']*len(min_peaks) + ['Max']*len(max_peaks)
        }).sort_values('Time').reset_index(drop=True)
        
        # Eliminar picos consecutivos del mismo tipo
        picos = picos[picos['Tipo'] != picos['Tipo'].shift()]
        
        # Calcular métricas temporales
        picos['Time'] = pd.to_datetime(picos['Time'])
        picos['Delta_Tiempo'] = picos['Time'].diff().dt.total_seconds()/60  # en minutos
        picos['Delta_Temperatura'] = picos['Valor_Pico'].diff()
        picos['Gradiente'] = (picos['Delta_Temperatura'] / picos['Delta_Tiempo']).round(2)
        picos['Hora'] = picos['Time'].dt.strftime('%H:%M')
        
        return picos
    
    @staticmethod
    def calcular_tendencia(tiempo, signal):
        """Calcula la tendencia lineal de una señal"""
        # Convertir tiempo a números para el ajuste
        tiempo_numerico = np.arange(len(signal))
        
        # Filtrar valores válidos (no NaN)
        mask = ~np.isnan(signal)
        if np.sum(mask) < 2:  # Necesitamos al menos 2 puntos
            return 0, 0, None
        
        tiempo_valido = tiempo_numerico[mask]
        signal_valido = signal[mask]
        
        # Ajuste lineal
        poly = Polynomial.fit(tiempo_valido, signal_valido, 1)
        pendiente = poly.convert().coef[1]  # Coeficiente lineal
        
        # Calcular R²
        y_pred = poly(tiempo_valido)
        ss_res = np.sum((signal_valido - y_pred) ** 2)
        ss_tot = np.sum((signal_valido - np.mean(signal_valido)) ** 2)
        r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0
        
        # Pendiente por minuto (asumiendo 1 punto por minuto)
        pendiente_por_minuto = pendiente
        
        return pendiente_por_minuto, r_squared, poly
    
    @staticmethod
    def format_hours_minutes(minutes: float) -> str:
        """Formatea minutos a horas y minutos"""
        decimal_hours = minutes / 60
        hours = int(decimal_hours)
        remaining_minutes = int((decimal_hours - hours) * 60)
        return f"{hours}h {remaining_minutes}min"
    
    def analizar_ciclos(
        self,
        start_time: str,
        end_time: str,
        horno: str,
        filtro_cabinas: Optional[str] = None,
        señales_seleccionadas: Optional[List[str]] = None
    ) -> Tuple[Dict, plt.Figure, str]:
        """
        Función principal de análisis con cálculos completos de ciclos
        
        Args:
            start_time: Inicio (formato: 'YYYY-MM-DD HH:MM:SS')
            end_time: Fin
            horno: Código del horno
            filtro_cabinas: Filtro opcional para cabinas específicas
            señales_seleccionadas: Lista opcional de señales específicas a analizar
        
        Returns:
            Tuple (ciclos_dict, figura, horno, series_data)
        """
        # Obtener y preparar datos
        df = self.db_service.get_thermal_cycles(horno, start_time, end_time)
        
        tiempo_total = len(df['TIEMPO'].unique())
        
        # Filtrar señales
        señales = df['tabla'].unique()
        if filtro_cabinas:
            señales = [s for s in señales if filtro_cabinas.lower() in s.lower()]
        # Filtrar por señales seleccionadas explícitamente (tiene precedencia)
        if señales_seleccionadas and len(señales_seleccionadas) > 0:
            señales = [s for s in señales if s in señales_seleccionadas]

        
        # Configurar gráfico
        fig, ax = plt.subplots(figsize=(9, 6))
        ax.set_title(f'Análisis de Ciclos Térmicos - {horno}', fontsize=14)
        ax.set_xlabel('Tiempo', fontsize=12)
        ax.set_ylabel('Temperatura (°C)', fontsize=12)
        ax.grid(True, linestyle='--', alpha=0.7)
        
        colores = plt.colormaps[self.CMAP](range(len(señales)))
        ciclos = {}
        
        for idx, señal in enumerate(señales):
            # Procesar señal individual
            grupo = df[df['tabla'] == señal].copy()
            # Convertir a numeric primero (maneja NAType) y luego a numpy float64
            signal = pd.to_numeric(grupo['DATO'], errors='coerce').values.astype(np.float64)
            tiempo = pd.to_datetime(grupo['TIEMPO'])
            
            # Detección y procesamiento de picos
            min_peaks, max_peaks = self.detectar_picos(signal)
            picos = self.procesar_picos(grupo, min_peaks, max_peaks)
            
            # Calcular tendencia
            pendiente, r_squared, poly_fit = self.calcular_tendencia(tiempo, signal)
            
            # Calcular estadísticas de ciclos
            ciclos_completos = picos[picos['Delta_Tiempo'] > 50]
            
            # Convertir listas a float de forma segura
            try:
                duraciones = [float(x) for x in pd.to_numeric(ciclos_completos['Delta_Tiempo'], errors='coerce').dropna()]
            except:
                duraciones = []
            
            try:
                gradientes = [float(x) for x in pd.to_numeric(ciclos_completos['Gradiente'], errors='coerce').dropna()]
            except:
                gradientes = []
            
            # Calcular temperaturas de forma segura
            valid_signal = signal[~np.isnan(signal)]
            if len(valid_signal) > 0:
                try:
                    max_temp = float(np.max(valid_signal))
                    min_temp = float(np.min(valid_signal))
                except:
                    max_temp = 0.0
                    min_temp = 0.0
            else:
                max_temp = 0.0
                min_temp = 0.0
            
            # Calcular tendencias de forma segura
            try:
                tend_pendiente = round(float(pendiente), 4)
            except:
                tend_pendiente = 0.0
            
            try:
                tend_r2 = round(float(r_squared), 3)
            except:
                tend_r2 = 0.0
            
            ciclos[señal] = {
                'duraciones': duraciones,
                'gradientes': gradientes,
                'tiempo_curvado': tiempo_total,
                'max_temp': max_temp,
                'min_temp': min_temp,
                'tendencia_pendiente': tend_pendiente,
                'tendencia_r2': tend_r2
            }
            
            # Plotting
            ax.plot(tiempo, signal, label=señal[:30], color=colores[idx], linewidth=1.5)
        
        # Configuración final del gráfico
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.15), ncol=3, fontsize='small')
        plt.tight_layout()
        ax.set_ylim(bottom=0, top=700)

        # Preparar datos para gráfico interactivo
        series_data = []
        for señal in señales:
            grupo = df[df['tabla'] == señal].copy()
            # Convertir timestamps a ISO format string para JSON serializable
            tiempos_iso = pd.to_datetime(grupo['TIEMPO']).dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
            # Convertir valores y manejar pd.NA
            valores = [float(v) if pd.notna(v) else None for v in grupo['DATO'].tolist()]
            
            series_data.append({
                'name': señal,
                'x': tiempos_iso,
                'y': valores,
                'type': 'scatter',
                'mode': 'lines',
                'line': {'width': 2}
            })
        
        return ciclos, fig, horno, series_data
    
    def analizar_enfriamiento(
        self,
        start_time: str,
        end_time: str,
        horno: str
    ) -> Tuple[Dict, plt.Figure, List, List, List, List, List]:
        """
        Analiza el proceso de enfriamiento con gradientes cada 5 min, temperaturas cada 10 min
        y validación de estándares de temperatura.
        
        Returns:
            Tuple (resultados_dict, figura, series_data, ciclo_series, alertas_curvado, alertas_enf1, gradientes_tabla)
        """
        # Obtener datos
        df = self.db_service.get_thermal_cycles(horno, start_time, end_time)
        
        # Filtrar solo señales Control, excluir Setpoint
        df = df[df['tabla'].str.contains('Control', case=False) & 
                ~df['tabla'].str.contains('Setpoint', case=False)]
        
        
        # Filtrar solo señales que contengan 'Curvado' o 'E1' (según código Streamlit)
        df = df[df['tabla'].str.contains('Curvado', case=False) | df['tabla'].str.contains('E1', case=False)]
        
        señales_criticas = ['Curvado_TemperaturaControl', 'E1_TemperaturaControl']
        
        resultados_enfriamiento = {}
        alertas_totales = []
        gradientes_tabla = []  # Para la tabla de gradientes
        
        # Configurar gráfico matplotlib (mantener para compatibilidad)
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
        fig.suptitle(f'Análisis de Enfriamiento - {horno}', fontsize=16, fontweight='bold')
        
        colores = plt.colormaps[self.CMAP](range(len(df['tabla'].unique())))
        
        for idx, tabla in enumerate(df['tabla'].unique()):
            grupo = df[df['tabla'] == tabla].copy()
            
            # Filtrar solo temperaturas > 450°C
            grupo_enfriamiento = grupo[grupo['DATO'] > 450].copy()
            
            if grupo_enfriamiento.empty:
                continue
            
            # Convertir tiempo a datetime
            grupo_enfriamiento['TIEMPO'] = pd.to_datetime(grupo_enfriamiento['TIEMPO'])
            grupo_enfriamiento = grupo_enfriamiento.sort_values('TIEMPO').reset_index(drop=True)
            
            # Validar estándares y agregar alertas
            alertas_señal = self.validar_estandares(grupo_enfriamiento, tabla)
            alertas_totales.extend(alertas_señal)
            
            # Análisis de gradientes cada 5 minutos
            ventana_5min = pd.Timedelta(minutes=5)
            tiempo_inicio = grupo_enfriamiento['TIEMPO'].iloc[0]
            tiempo_fin = grupo_enfriamiento['TIEMPO'].iloc[-1]
            
            gradientes_5min = []
            tiempos_gradientes = []
            
            tiempo_actual = tiempo_inicio
            while tiempo_actual < tiempo_fin:
                ventana_end = tiempo_actual + ventana_5min
                
                mask = (grupo_enfriamiento['TIEMPO'] >= tiempo_actual) & \
                       (grupo_enfriamiento['TIEMPO'] < ventana_end)
                datos_ventana = grupo_enfriamiento[mask]
                
                if len(datos_ventana) >= 2:
                    temp_inicial = float(datos_ventana['DATO'].iloc[0])
                    temp_final = float(datos_ventana['DATO'].iloc[-1])
                    delta_temp = temp_final - temp_inicial
                    delta_tiempo = (datos_ventana['TIEMPO'].iloc[-1] - 
                                    datos_ventana['TIEMPO'].iloc[0]).total_seconds() / 60
                    
                    if delta_tiempo > 0:
                        gradiente = delta_temp / delta_tiempo
                        
                        gradientes_5min.append({
                            'tiempo_inicio': datos_ventana['TIEMPO'].iloc[0].isoformat(),
                            'tiempo_fin': datos_ventana['TIEMPO'].iloc[-1].isoformat(),
                            'gradiente_C_min': round(gradiente, 3),
                            'temp_inicial': round(temp_inicial, 1),
                            'temp_final': round(temp_final, 1),
                            'delta_temp': round(delta_temp, 1)
                        })
                        tiempos_gradientes.append(tiempo_actual + ventana_5min/2)
                        
                        # Agregar a tabla general de gradientes
                        gradientes_tabla.append({
                            'señal': tabla,
                            'tiempo_inicio': datos_ventana['TIEMPO'].iloc[0].strftime('%Y-%m-%d %H:%M'),
                            'tiempo_fin': datos_ventana['TIEMPO'].iloc[-1].strftime('%Y-%m-%d %H:%M'),
                            'temp_inicial': round(temp_inicial, 1),
                            'temp_final': round(temp_final, 1),
                            'delta_temp': round(delta_temp, 1),
                            'gradiente_C_min': round(gradiente, 3)
                        })
                
                tiempo_actual += ventana_5min
            
            # Temperaturas cada 10 minutos (solo señales críticas)
            temp_10min = []
            if any(critica.lower() in tabla.lower() for critica in señales_criticas):
                ventana_10min = pd.Timedelta(minutes=10)
                tiempo_actual = tiempo_inicio
                
                while tiempo_actual <= tiempo_fin:
                    ventana_end = tiempo_actual + ventana_10min
                    
                    mask = (grupo_enfriamiento['TIEMPO'] >= tiempo_actual) & \
                           (grupo_enfriamiento['TIEMPO'] < ventana_end)
                    datos_ventana = grupo_enfriamiento[mask]
                    
                    if len(datos_ventana) > 0:
                        temp_10min.append({
                            'tiempo_inicio': tiempo_actual.isoformat(),
                            'tiempo_fin': ventana_end.isoformat(),
                            'temp_max': round(float(datos_ventana['DATO'].max()), 1),
                            'temp_min': round(float(datos_ventana['DATO'].min()), 1),
                            'temp_promedio': round(float(datos_ventana['DATO'].mean()), 1)
                        })
                    
                    tiempo_actual += ventana_10min
            
            # Guardar resultados
            resultados_enfriamiento[tabla] = {
                'gradientes_5min': gradientes_5min,
                'temp_10min': temp_10min,
                'gradiente_promedio': round(np.mean([g['gradiente_C_min'] for g in gradientes_5min]), 3) if gradientes_5min else None,
                'gradiente_max': min([g['gradiente_C_min'] for g in gradientes_5min]) if gradientes_5min else None,
                'num_gradientes': len(gradientes_5min),
                'es_señal_critica': any(critica.lower() in tabla.lower() for critica in señales_criticas)
            }
            
            # Gráfico 1: Temperatura
            ax1.plot(grupo_enfriamiento['TIEMPO'], grupo_enfriamiento['DATO'], 
                    label=tabla[:30], color=colores[idx], linewidth=2, alpha=0.8)
            
            # Marcar alertas en el gráfico
            if alertas_señal:
                tiempos_alerta = [pd.to_datetime(a['tiempo']) for a in alertas_señal]
                temps_alerta = [a['temp_ejecutada'] for a in alertas_señal]
                color_alerta = 'red' if alertas_señal[0]['tipo'] == 'CURVADO' else 'orange'
                marker_alerta = 'o' if alertas_señal[0]['tipo'] == 'CURVADO' else 'D'
                ax1.scatter(tiempos_alerta, temps_alerta, color=color_alerta, s=120, 
                           marker=marker_alerta, edgecolors='black', linewidths=2, 
                           zorder=5, label=f'Alerta {alertas_señal[0]["tipo"]}')
            
            # Marcar puntos de gradientes
            if tiempos_gradientes:
                gradientes_plot = [grupo_enfriamiento[grupo_enfriamiento['TIEMPO'] >= t]['DATO'].iloc[0] 
                                   if len(grupo_enfriamiento[grupo_enfriamiento['TIEMPO'] >= t]) > 0 
                                   else 450 for t in tiempos_gradientes]
                ax1.scatter(tiempos_gradientes, gradientes_plot, 
                           color=colores[idx], s=50, alpha=0.6, marker='v')
        
        # Gráfico 2: Gradientes en el tiempo (Curvado y E1)
        for tabla, datos in resultados_enfriamiento.items():
            if ('Curv' in tabla or 'E1' in tabla) and datos['gradientes_5min']:
                tiempos = [pd.to_datetime(g['tiempo_inicio']) + pd.Timedelta(minutes=2.5) for g in datos['gradientes_5min']]
                gradientes = [g['gradiente_C_min'] for g in datos['gradientes_5min']]
                
                ax2.plot(tiempos, gradientes, marker='o', linewidth=2,
                        label=tabla[:30], markersize=6)
                ax2.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
        
        # Configurar ejes
        ax1.set_xlabel('Tiempo', fontsize=12)
        ax1.set_ylabel('Temperatura (°C)', fontsize=12)
        ax1.set_title('Temperatura > 450°C - Fase de Enfriamiento', fontsize=13)
        ax1.axhline(y=450, color='red', linestyle='--', alpha=0.7, linewidth=2, label='Límite 450°C')
        ax1.axhline(y=520, color='coral', linestyle=':', alpha=0.7, linewidth=1.5)
        ax1.axhline(y=475, color='orange', linestyle=':', alpha=0.7, linewidth=1.5)
        ax1.grid(True, alpha=0.3)
        ax1.legend(loc='upper right', fontsize=9)
        
        ax2.set_xlabel('Tiempo', fontsize=12)
        ax2.set_ylabel('Gradiente (°C/min)', fontsize=12)
        ax2.set_title('Gradientes de Enfriamiento cada 5 min (Curvado y E1)', fontsize=13)
        ax2.grid(True, alpha=0.3)
        ax2.legend(loc='upper right', fontsize=9)
        
        plt.tight_layout()

        # Preparar datos para gráfico interactivo - Temperatura y Gradientes
        series_data = []
        gradientes_series = []
        
        for tabla in df['tabla'].unique():
            grupo = df[df['tabla'] == tabla].copy()
            grupo_enfriamiento = grupo[grupo['DATO'] > 450].copy()
            
            if grupo_enfriamiento.empty:
                continue
                
            grupo_enfriamiento['TIEMPO'] = pd.to_datetime(grupo_enfriamiento['TIEMPO'])
            grupo_enfriamiento = grupo_enfriamiento.sort_values('TIEMPO').reset_index(drop=True)
            
            tiempos_iso = grupo_enfriamiento['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
            valores = [float(v) if pd.notna(v) else None for v in grupo_enfriamiento['DATO'].tolist()]
            
            series_data.append({
                'name': tabla,
                'x': tiempos_iso,
                'y': valores,
                'type': 'scatter',
                'mode': 'lines',
                'line': {'width': 2}
            })
            
            # Serie de gradientes para gráfico 2
            if tabla in resultados_enfriamiento and resultados_enfriamiento[tabla]['gradientes_5min']:
                datos_grad = resultados_enfriamiento[tabla]
                tiempos_grad = [g['tiempo_inicio'] for g in datos_grad['gradientes_5min']]
                valores_grad = [g['gradiente_C_min'] for g in datos_grad['gradientes_5min']]
                
                gradientes_series.append({
                    'name': f'Gradientes {tabla}',
                    'x': tiempos_grad,
                    'y': valores_grad,
                    'type': 'scatter',
                    'mode': 'lines+markers',
                    'line': {'width': 2},
                    'marker': {'size': 8}
                })
        
        # Preparar datos del ciclo completo (todas las señales sin filtro >450)
        ciclo_series = []
        for tabla in df['tabla'].unique():
            grupo = df[df['tabla'] == tabla].copy()
            grupo = grupo.dropna(subset=['DATO', 'TIEMPO'])
            if grupo.empty:
                continue
            grupo['TIEMPO'] = pd.to_datetime(grupo['TIEMPO'])
            grupo = grupo.sort_values('TIEMPO')
            
            tiempos_iso = grupo['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
            valores = [float(v) if pd.notna(v) else None for v in grupo['DATO'].tolist()]
            
            ciclo_series.append({
                'name': tabla,
                'x': tiempos_iso,
                'y': valores,
                'type': 'scatter',
                'mode': 'lines',
                'line': {'width': 2.5}
            })
        
        # Separar alertas por tipo
        alertas_curvado = [a for a in alertas_totales if a['tipo'] == 'CURVADO']
        alertas_enf1 = [a for a in alertas_totales if a['tipo'] == 'ENF1']
        
        # Agregar series de gradientes a series_data
        series_data.extend(gradientes_series)
        
        return resultados_enfriamiento, fig, series_data, ciclo_series, alertas_curvado, alertas_enf1, gradientes_tabla
    
    def analizar_auditoria_recetas(
        self,
        start_time: str,
        end_time: str,
        horno: str,
        tipo_cabinas: str  # "Precalentamientos" o "Enfriamientos"
    ) -> Tuple[Dict, plt.Figure, List, List, Dict]:
        """
        Analiza ciclos térmicos para auditoría de recetas con filtrado de señales
        según tipo de cabinas (Precalentamientos o Enfriamientos).
        
        Args:
            start_time: Inicio (formato: 'YYYY-MM-DD HH:MM:SS')
            end_time: Fin
            horno: Código del horno
            tipo_cabinas: "Precalentamientos" o "Enfriamientos"
        
        Returns:
            Tuple (resultados_dict, figura, series_data, axhlines, resumen)
        """
        # Obtener datos
        df = self.db_service.get_thermal_cycles(horno, start_time, end_time)
        
        tiempo_total = len(df['TIEMPO'].unique())
        
        # Configurar filtros según tipo de cabinas
        if tipo_cabinas == "Precalentamientos":
            filtro_regex = r'(?i)(PC1|PC2|PC3|PC4|PC5|Curv|zona1|techocentro)'
            axhlines_config = [
                {'y': 265, 'label': 'PC1', 'color': 'gray', 'linestyle': '--'},
                {'y': 390, 'label': 'PC2', 'color': 'gray', 'linestyle': '--'},
                {'y': 525, 'label': 'PC3', 'color': 'gray', 'linestyle': '--'}
            ]
        else:  # Enfriamientos
            filtro_regex = r'(?i)(E1|E2|E3|E4|ENF1|ENF2|ENF3|Curv|zona1|techocentro)'
            axhlines_config = [
                {'y': 480, 'label': 'ENF1-ini', 'color': 'red', 'linestyle': '--'},
                {'y': 365, 'label': 'ENF1-fin', 'color': 'red', 'linestyle': '--'},
                {'y': 340, 'label': 'ENF2-ini', 'color': 'blue', 'linestyle': '--'},
                {'y': 260, 'label': 'ENF2-fin', 'color': 'blue', 'linestyle': '--'},
                {'y': 240, 'label': 'ENF3-ini', 'color': 'green', 'linestyle': '--'},
                {'y': 120, 'label': 'ENF3-fin', 'color': 'green', 'linestyle': '--'}
            ]
        
        # Filtrar señales con regex case-insensitive
        señales = df['tabla'].unique()
        señales = [s for s in señales if pd.Series([s]).str.contains(filtro_regex, case=False, regex=True, na=False).iloc[0]]
        
        if not señales:
            self.logger.warning(f"No se encontraron señales con filtro: {filtro_regex}")
        
        # Configurar gráfico
        fig, ax = plt.subplots(figsize=(14, 8))
        fig.suptitle(f'Auditoría de Recetas - {horno} - {tipo_cabinas}', fontsize=16, fontweight='bold')
        ax.set_xlabel('Tiempo', fontsize=12)
        ax.set_ylabel('Temperatura (°C)', fontsize=12)
        ax.grid(True, linestyle='--', alpha=0.7)
        
        colores = plt.colormaps[self.CMAP](range(len(señales)))
        resultados = {}
        
        for idx, señal in enumerate(señales):
            # Procesar señal individual
            grupo = df[df['tabla'] == señal].copy()
            signal = pd.to_numeric(grupo['DATO'], errors='coerce').values.astype(np.float64)
            tiempo = pd.to_datetime(grupo['TIEMPO'])
            
            # Detección y procesamiento de picos
            min_peaks, max_peaks = self.detectar_picos(signal)
            picos = self.procesar_picos(grupo, min_peaks, max_peaks)
            
            # Calcular tendencia
            pendiente, r_squared, poly_fit = self.calcular_tendencia(tiempo, signal)
            
            # Calcular estadísticas de ciclos
            ciclos_completos = picos[picos['Delta_Tiempo'] > 50]
            
            # Convertir listas a float de forma segura
            try:
                duraciones = [float(x) for x in pd.to_numeric(ciclos_completos['Delta_Tiempo'], errors='coerce').dropna()]
            except:
                duraciones = []
            
            try:
                gradientes = [float(x) for x in pd.to_numeric(ciclos_completos['Gradiente'], errors='coerce').dropna()]
            except:
                gradientes = []
            
            # Calcular temperaturas de forma segura
            valid_signal = signal[~np.isnan(signal)]
            if len(valid_signal) > 0:
                try:
                    max_temp = float(np.max(valid_signal))
                    min_temp = float(np.min(valid_signal))
                except:
                    max_temp = 0.0
                    min_temp = 0.0
            else:
                max_temp = 0.0
                min_temp = 0.0
            
            # Calcular tendencias de forma segura
            try:
                tend_pendiente = round(float(pendiente), 4)
            except:
                tend_pendiente = 0.0
            
            try:
                tend_r2 = round(float(r_squared), 3)
            except:
                tend_r2 = 0.0
            
            resultados[señal] = {
                'ciclos_detectados': len(duraciones),
                'duracion_promedio': round(float(np.mean(duraciones)), 1) if duraciones else 0.0,
                'gradiente_promedio': round(float(np.mean(gradientes)), 2) if gradientes else 0.0,
                'max_temperatura': round(max_temp, 1),
                'min_temperatura': round(min_temp, 1),
                'tendencia_pendiente': tend_pendiente,
                'tendencia_r2': tend_r2,
                'duraciones': [round(float(d), 1) for d in duraciones],
                'gradientes': [round(float(g), 2) for g in gradientes]
            }
            
            # Plotting
            ax.plot(tiempo, signal, label=señal[:40], color=colores[idx], linewidth=2, alpha=0.8)
        
        # Agregar líneas de referencia según tipo de cabinas
        for line_config in axhlines_config:
            ax.axhline(
                y=line_config['y'],
                color=line_config['color'],
                linestyle=line_config['linestyle'],
                alpha=0.5,
                label=line_config['label'] if line_config['label'] else None,
                linewidth=1.5
            )
        
        # Configuración final del gráfico
        ax.legend(loc='upper center', bbox_to_anchor=(0.5, -0.1), ncol=4, fontsize='small')
        ax.set_ylim(bottom=0, top=700)
        plt.tight_layout()
        
        # Preparar datos para gráfico interactivo
        series_data = []
        for señal in señales:
            grupo = df[df['tabla'] == señal].copy()
            tiempos_iso = pd.to_datetime(grupo['TIEMPO']).dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
            valores = [float(v) if pd.notna(v) else None for v in grupo['DATO'].tolist()]
            
            series_data.append({
                'name': señal,
                'x': tiempos_iso,
                'y': valores,
                'type': 'scatter',
                'mode': 'lines',
                'line': {'width': 2}
            })
        
        # ======================
        # DETECCIÓN DE ALERTAS
        # ======================
        alertas_series = []
        all_alertas = []
        
        # Filtrar solo señales de control (no SetPoint)
        señales_control = [s for s in señales if 'control' in s.lower() and 'setpoint' not in s.lower()]
        
        # Agregar señales de contexto (trazas completas) para el gráfico de alertas
        colores_contexto = plt.colormaps[self.CMAP](range(len(señales_control)))
        
        for idx, señal in enumerate(señales_control):
            grupo = df[df['tabla'] == señal].copy()
            if grupo.empty:
                continue
                
            signal = pd.to_numeric(grupo['DATO'], errors='coerce')
            tiempo = pd.to_datetime(grupo['TIEMPO'])
            
            non_na_mask = ~signal.isna() & ~tiempo.isna()
            if not non_na_mask.any():
                continue
                
            tiempos_plot = tiempo[non_na_mask].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
            valores_plot = signal[non_na_mask].tolist()
            
            # Convertir color numpy array a string hex o rgba
            # matplotlib colors are 0-1, plotly needs 0-255 or hex
            import matplotlib.colors as mcolors
            color_hex = mcolors.to_hex(colores_contexto[idx])
            
            alertas_series.append({
                'name': señal,
                'x': tiempos_plot,
                'y': valores_plot,
                'type': 'scatter',
                'mode': 'lines',
                'line': {'color': color_hex, 'width': 1},
                'opacity': 0.5, # Tenue
                'hoverinfo': 'y+name' 
            })
        
        if tipo_cabinas == "Precalentamientos":
            # Límites PC
            limites_pc = {
                'PC1': {'limite': 265, 'comparacion': 'superior'},  # PC1 no debe sobrepasar 265
                'PC2': {'limite_inferior': 265, 'limite_superior': 390},  # PC2 entre 265 y 390
                'PC3': {'limite_inferior': 390, 'limite_superior': 525}   # PC3 entre 390 y 525
            }
            
            for señal in señales_control:
                # Determinar qué PC es
                pc_type = None
                if 'PC1' in señal.upper():
                    pc_type = 'PC1'
                elif 'PC2' in señal.upper():
                    pc_type = 'PC2'
                elif 'PC3' in señal.upper():
                    pc_type = 'PC3'
                
                if not pc_type:
                    continue
                
                grupo = df[df['tabla'] == señal].copy()
                signal = pd.to_numeric(grupo['DATO'], errors='coerce').values
                tiempo = pd.to_datetime(grupo['TIEMPO'])
                
                # Detectar alertas según el tipo de PC
                alertas_mask = np.zeros(len(signal), dtype=bool)
                
                if pc_type == 'PC1':
                    # PC1: alerta si sobrepasa 265
                    alertas_mask = signal > limites_pc['PC1']['limite']
                elif pc_type == 'PC2':
                    # PC2: alerta si es menor que 265 O sobrepasa 390
                    alertas_mask = (signal < limites_pc['PC2']['limite_inferior']) | (signal > limites_pc['PC2']['limite_superior'])
                elif pc_type == 'PC3':
                    # PC3: alerta si es menor que 390 O sobrepasa 525
                    alertas_mask = (signal < limites_pc['PC3']['limite_inferior']) | (signal > limites_pc['PC3']['limite_superior'])
                
                # Extraer puntos de alerta
                tiempos_alerta = tiempo[alertas_mask]
                valores_alerta = signal[alertas_mask]
                
                if len(tiempos_alerta) > 0:
                    tiempos_iso = tiempos_alerta.dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
                    valores_lista = [float(v) for v in valores_alerta]
                    
                    alertas_series.append({
                        'name': f'{señal} - Alertas',
                        'x': tiempos_iso,
                        'y': valores_lista,
                        'type': 'scatter',
                        'mode': 'markers',
                        'marker': {'color': 'red', 'size': 6, 'symbol': 'x'}
                    })
                    
                    # Guardar alertas para agrupación
                    for t, v in zip(tiempos_alerta, valores_alerta):
                        all_alertas.append({
                            'señal': señal,
                            'tiempo': t,
                            'valor': float(v),
                            'tipo': pc_type
                        })
        
        else:  # Enfriamientos
            # Límites ENF con ini y fin
            limites_enf = {
                'E1': {'ini': 480, 'fin': 365},
                'E2': {'ini': 340, 'fin': 260},
                'E3': {'ini': 240, 'fin': 120}
            }
            
            for señal in señales_control:
                # Determinar qué ENF es
                enf_type = None
                if 'E1' in señal.upper() or 'ENF1' in señal.upper():
                    enf_type = 'E1'
                elif 'E2' in señal.upper() or 'ENF2' in señal.upper():
                    enf_type = 'E2'
                elif 'E3' in señal.upper() or 'ENF3' in señal.upper():
                    enf_type = 'E3'
                
                if not enf_type:
                    continue
                
                grupo = df[df['tabla'] == señal].copy()
                signal = pd.to_numeric(grupo['DATO'], errors='coerce').values
                tiempo = pd.to_datetime(grupo['TIEMPO'])
                
                # Detectar alertas: fuera del rango [fin, ini]
                limite_sup = limites_enf[enf_type]['ini']
                limite_inf = limites_enf[enf_type]['fin']
                
                alertas_mask = (signal > limite_sup) | (signal < limite_inf)
                
                # Extraer puntos de alerta
                tiempos_alerta = tiempo[alertas_mask]
                valores_alerta = signal[alertas_mask]
                
                if len(tiempos_alerta) > 0:
                    tiempos_iso = tiempos_alerta.dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
                    valores_lista = [float(v) for v in valores_alerta]
                    
                    alertas_series.append({
                        'name': f'{señal} - Alertas',
                        'x': tiempos_iso,
                        'y': valores_lista,
                        'type': 'scatter',
                        'mode': 'markers',
                        'marker': {'color': 'red', 'size': 6, 'symbol': 'x'}
                    })
                    
                    # Guardar alertas para agrupación
                    for t, v in zip(tiempos_alerta, valores_alerta):
                        all_alertas.append({
                            'señal': señal,
                            'tiempo': t,
                            'valor': float(v),
                            'tipo': enf_type
                        })
        
        # ======================
        # AGRUPAR ALERTAS POR VENTANAS DE 1 HORA
        # ======================
        alertas_agrupadas = 0
        if all_alertas:
            df_alertas = pd.DataFrame(all_alertas)
            df_alertas['tiempo'] = pd.to_datetime(df_alertas['tiempo'])
            df_alertas['hora_group'] = df_alertas['tiempo'].dt.floor('H')
            
            # Contar cuántas ventanas de 1 hora tienen al menos una alerta
            alertas_agrupadas = df_alertas.groupby('hora_group').size().shape[0]
        
        # ======================
        # CREAR GRÁFICO DE ALERTAS
        # ======================
        fig_alertas, ax_alertas = plt.subplots(figsize=(14, 8))
        fig_alertas.suptitle(f'Alertas de Auditoría - {horno} - {tipo_cabinas}', fontsize=16, fontweight='bold', color='red')
        ax_alertas.set_xlabel('Tiempo', fontsize=12)
        ax_alertas.set_ylabel('Temperatura (°C)', fontsize=12)
        ax_alertas.grid(True, linestyle='--', alpha=0.7)
        
        # Plotear señales originales (contexto)
        # Usar colores definidos previamente para consistencia
        colores_alertas = plt.colormaps[self.CMAP](range(len(señales)))
        
        for idx, señal in enumerate(señales):
            # Solo graficar si es señal de control o setpoint (excluir otras si las hay)
            if 'control' in señal.lower() or 'setpoint' in señal.lower():
                grupo = df[df['tabla'] == señal].copy()
                signal = pd.to_numeric(grupo['DATO'], errors='coerce')
                tiempo = pd.to_datetime(grupo['TIEMPO'])
                
                # Graficar línea
                alpha_val = 0.6 if 'setpoint' in señal.lower() else 0.8
                linewidth_val = 1.0 if 'setpoint' in señal.lower() else 1.5
                linestyle_val = '--' if 'setpoint' in señal.lower() else '-'
                
                ax_alertas.plot(tiempo, signal, label=señal[:30], color=colores_alertas[idx], 
                               alpha=alpha_val, linewidth=linewidth_val, linestyle=linestyle_val)
        
        # Plotear solo las alertas
        for serie_alerta in alertas_series:
            tiempos_plot = pd.to_datetime(serie_alerta['x'])
            valores_plot = serie_alerta['y']
            ax_alertas.scatter(tiempos_plot, valores_plot, color='red', s=30, marker='x', alpha=0.7, label=serie_alerta['name'])
        
        # Agregar líneas de referencia
        for line_config in axhlines_config:
            ax_alertas.axhline(
                y=line_config['y'],
                color=line_config['color'],
                linestyle=line_config['linestyle'],
                alpha=0.5,
                label=line_config['label'] if line_config['label'] else None,
                linewidth=1.5
            )
        
        ax_alertas.legend(loc='upper center', bbox_to_anchor=(0.5, -0.1), ncol=3, fontsize='small')
        ax_alertas.set_ylim(bottom=0, top=700)
        plt.tight_layout()
        
        # Resumen general
        resumen = {
            'tiempo_total_curvado_min': tiempo_total,
            'tiempo_total_curvado_h': self.format_hours_minutes(tiempo_total),
            'total_señales': len(señales),
            'tipo_cabinas': tipo_cabinas,
            'total_alertas_agrupadas': alertas_agrupadas,
            'total_alertas_puntos': len(all_alertas)
        }
        
        return resultados, fig, series_data, axhlines_config, resumen, fig_alertas, alertas_series



# Singleton
_thermal_service: Optional[ThermalAnalysisService] = None

def get_thermal_service() -> ThermalAnalysisService:
    """Obtiene instancia singleton"""
    global _thermal_service
    if _thermal_service is None:
        _thermal_service = ThermalAnalysisService()
    return _thermal_service
