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
    
    # =========================================================================
    # Configuración de auditoría de recetas por horno
    # 'limites': {CABINA: {'ini': T_inicio, 'fin': T_fin, 'setpoint_objetivo': T_pico}}
    #   ini/fin definen el rango operativo; setpoint_objetivo es el pico que debe
    #   alcanzar la señal sawtooth en cada ciclo.
    #   Para Precalentamientos ini < fin (señal sube hasta fin).
    #   Para Enfriamientos    ini > fin (señal desciende; pico esperado = ini).
    # =========================================================================
    HORNOS_AUDITORIA_CONFIG = {
        '1': {
            'Precalentamientos': {
                'filtro_regex': r'(?i)(PC2|PC3|PC4|PC5|Curv|zona1|techocentro)',
                'axhlines': [
                    {'y': 160,  'label': 'PC2-ini',  'color': '#4e79a7', 'linestyle': '--'},
                    {'y': 280,  'label': 'PC2-fin',  'color': '#4e79a7', 'linestyle': '--'},
                    {'y': 284,  'label': 'PC3-ini',  'color': '#f28e2b', 'linestyle': '--'},
                    {'y': 380,  'label': 'PC3-fin',  'color': '#f28e2b', 'linestyle': '--'},
                    {'y': 385,  'label': 'PC4-ini',  'color': '#59a14f', 'linestyle': '--'},
                    {'y': 460,  'label': 'PC4-fin',  'color': '#59a14f', 'linestyle': '--'},
                    {'y': 480,  'label': 'PC5-ini',  'color': '#e15759', 'linestyle': '--'},
                    {'y': 590,  'label': 'PC5-fin',  'color': '#e15759', 'linestyle': '--'},
                    {'y': 580,  'label': 'CURV-ini', 'color': '#b07aa1', 'linestyle': ':'},
                    {'y': 610,  'label': 'CURV-fin', 'color': '#b07aa1', 'linestyle': ':'},
                ],
                'limites': {
                    'PC2':  {'ini': 160, 'fin': 280, 'setpoint_objetivo': 280},
                    'PC3':  {'ini': 284, 'fin': 380, 'setpoint_objetivo': 380},
                    'PC4':  {'ini': 385, 'fin': 460, 'setpoint_objetivo': 460},
                    'PC5':  {'ini': 480, 'fin': 590, 'setpoint_objetivo': 590},
                    'CURV': {'ini': 580, 'fin': 610, 'setpoint_objetivo': 610},
                }
            },
            'Enfriamientos': {
                'filtro_regex': r'(?i)(E1|E2|E3|ENF1|ENF2|ENF3|Curv|zona1|techocentro)',
                'axhlines': [
                    {'y': 550, 'label': 'E1-ini', 'color': 'red',   'linestyle': '--'},
                    {'y': 510, 'label': 'E1-fin', 'color': 'red',   'linestyle': '--'},
                    {'y': 515, 'label': 'E2-ini', 'color': 'blue',  'linestyle': '--'},
                    {'y': 430, 'label': 'E2-fin', 'color': 'blue',  'linestyle': '--'},
                    {'y': 420, 'label': 'E3-ini', 'color': 'green', 'linestyle': '--'},
                    {'y': 384, 'label': 'E3-fin', 'color': 'green', 'linestyle': '--'},
                ],
                'limites': {
                    'E1': {'ini': 550, 'fin': 510, 'setpoint_objetivo': 550},
                    'E2': {'ini': 515, 'fin': 430, 'setpoint_objetivo': 515},
                    'E3': {'ini': 420, 'fin': 384, 'setpoint_objetivo': 420},
                }
            }
        },
        '2': {
            'Precalentamientos': {
                'filtro_regex': r'(?i)(PC1|PC2|PC3|Curv|zona1|techocentro)',
                'axhlines': [
                    {'y': 265, 'label': 'PC1-lim', 'color': 'gray', 'linestyle': '--'},
                    {'y': 390, 'label': 'PC2-fin', 'color': 'gray', 'linestyle': '--'},
                    {'y': 525, 'label': 'PC3-fin', 'color': 'gray', 'linestyle': '--'},
                ],
                'limites': {
                    'PC1': {'ini':   0, 'fin': 265, 'setpoint_objetivo': 265},
                    'PC2': {'ini': 265, 'fin': 390, 'setpoint_objetivo': 390},
                    'PC3': {'ini': 390, 'fin': 525, 'setpoint_objetivo': 525},
                }
            },
            'Enfriamientos': {
                'filtro_regex': r'(?i)(E1|E2|E3|E4|ENF1|ENF2|ENF3|Curv|zona1|techocentro)',
                'axhlines': [
                    {'y': 480, 'label': 'ENF1-ini', 'color': 'red',   'linestyle': '--'},
                    {'y': 365, 'label': 'ENF1-fin', 'color': 'red',   'linestyle': '--'},
                    {'y': 340, 'label': 'ENF2-ini', 'color': 'blue',  'linestyle': '--'},
                    {'y': 260, 'label': 'ENF2-fin', 'color': 'blue',  'linestyle': '--'},
                    {'y': 240, 'label': 'ENF3-ini', 'color': 'green', 'linestyle': '--'},
                    {'y': 120, 'label': 'ENF3-fin', 'color': 'green', 'linestyle': '--'},
                ],
                'limites': {
                    'E1': {'ini': 480, 'fin': 365, 'setpoint_objetivo': 480},
                    'E2': {'ini': 340, 'fin': 260, 'setpoint_objetivo': 340},
                    'E3': {'ini': 240, 'fin': 120, 'setpoint_objetivo': 240},
                }
            }
        },
        '9': {
            'Precalentamientos': {
                'filtro_regex': r'(?i)(PC1|PC2|Curv|zona1|techocentro)',
                'axhlines': [
                    {'y': 100, 'label': 'PC1-ini',  'color': '#4e79a7', 'linestyle': '--'},
                    {'y': 370, 'label': 'PC1-fin',  'color': '#4e79a7', 'linestyle': '--'},
                    {'y': 500, 'label': 'PC2-fin',  'color': '#f28e2b', 'linestyle': '--'},
                    {'y': 600, 'label': 'CURV-fin', 'color': '#b07aa1', 'linestyle': ':'},
                ],
                'limites': {
                    'PC1':  {'ini': 100, 'fin': 370, 'setpoint_objetivo': 370},
                    'PC2':  {'ini': 370, 'fin': 500, 'setpoint_objetivo': 500},
                    'CURV': {'ini': 500, 'fin': 600, 'setpoint_objetivo': 600},
                }
            },
            'Enfriamientos': {
                'filtro_regex': r'(?i)(E1|E2|ENF1|ENF2|Curv|zona1|techocentro)',
                'axhlines': [
                    {'y': 485, 'label': 'E1-ini', 'color': 'red',  'linestyle': '--'},
                    {'y': 345, 'label': 'E1-fin', 'color': 'red',  'linestyle': '--'},
                    {'y': 140, 'label': 'E2-fin', 'color': 'blue', 'linestyle': '--'},
                ],
                'limites': {
                    'E1': {'ini': 485, 'fin': 345, 'setpoint_objetivo': 485},
                    'E2': {'ini': 345, 'fin': 140, 'setpoint_objetivo': 345},
                }
            }
        },
    }

    # =========================================================================
    # Configuración de auditoría de enfriamiento por horno
    # Hornos continuos (1, 2, 9): límites CURV y ENF1 con tolerancia.
    # Hornos batch (HCS*, HCV10): análisis de desviación Control-Setpoint en
    # señales de Techo dentro del rango 420-650 °C.
    # =========================================================================
    HORNOS_ENFRIAMIENTO_CONFIG = {
        '1': {
            'limites': {
                'CURV': {'setpoint': 550, 'tolerancia': 3, 'tipo_alerta': 'CURVADO'},
                'E1':   {'setpoint': 550, 'tolerancia': 5, 'tipo_alerta': 'ENF1'},
            },
            'temp_min_filtro': 450,
            'axhlines': [
                {'y': 550, 'label': 'CURV 550°C',   'color': 'coral',  'linestyle': ':'},
                {'y': 550, 'label': 'ENF1 550°C',   'color': 'orange', 'linestyle': ':'},
                {'y': 450, 'label': 'Límite 450°C', 'color': 'red',    'linestyle': '--'},
            ],
        },
        '2': {
            'limites': {
                'CURV': {'setpoint': 520, 'tolerancia': 2, 'tipo_alerta': 'CURVADO'},
                'E1':   {'setpoint': 475, 'tolerancia': 5, 'tipo_alerta': 'ENF1'},
            },
            'temp_min_filtro': 450,
            'axhlines': [
                {'y': 520, 'label': 'CURV 520°C',   'color': 'coral',  'linestyle': ':'},
                {'y': 475, 'label': 'ENF1 475°C',   'color': 'orange', 'linestyle': ':'},
                {'y': 450, 'label': 'Límite 450°C', 'color': 'red',    'linestyle': '--'},
            ],
        },
        '9': {
            'limites': {
                'CURV': {'setpoint': 520, 'tolerancia': 4, 'tipo_alerta': 'CURVADO'},
                'E1':   {'setpoint': 485, 'tolerancia': 3, 'tipo_alerta': 'ENF1'},
            },
            'temp_min_filtro': 450,
            'axhlines': [
                {'y': 520, 'label': 'CURV 520°C',   'color': 'coral',  'linestyle': ':'},
                {'y': 485, 'label': 'ENF1 485°C',   'color': 'orange', 'linestyle': ':'},
                {'y': 450, 'label': 'Límite 450°C', 'color': 'red',    'linestyle': '--'},
            ],
        },
        'batch': {
            'temp_min': 420,
            'temp_max': 650,
            'tolerancia_desviacion': 7,   # |Control - Setpoint| > 7 → alerta
        },
    }

    def __init__(self):
        self.logger = thermal_logger
        self.db_service = get_database_service()
    
    @staticmethod
    def _normalizar_dato_horno(df: pd.DataFrame, horno: str) -> pd.DataFrame:
        """
        Normaliza la columna DATO según el horno.
        Solo Horno de Curvado 1 (01-HCV001): los valores están en decenas, se dividen /10.
        Se usa el ID exacto del horno para evitar falsos positivos con hornos batch
        como 01-HCS01 cuyo último grupo de dígitos también es '01'.
        """
        if horno == '01-HCV001':
            df = df.copy()
            df['DATO'] = pd.to_numeric(df['DATO'], errors='coerce') / 10
        return df
    
    def validar_estandares(self, df: pd.DataFrame, tabla: str, config_horno: dict = None) -> List[Dict]:
        """Valida estándares de temperatura para Curvado y ENF1, usando configuración por horno si existe"""
        alertas = []
        
        # Obtener límites (por defecto los de Horno 2 original)
        limite_curv = 520
        tol_curv = 2
        limite_enf1 = 475
        tol_enf1 = 5
        
        if config_horno and 'limites' in config_horno:
            lims = config_horno['limites']
            if 'CURV' in lims:
                limite_curv = lims['CURV']['setpoint']
                tol_curv = lims['CURV']['tolerancia']
            if 'E1' in lims:
                limite_enf1 = lims['E1']['setpoint']
                tol_enf1 = lims['E1']['tolerancia']
        
        # Validar
        tabla_lower = tabla.lower()
        if 'curv' in tabla_lower and 'control' in tabla_lower:
            min_aceptable = limite_curv - tol_curv
            datos_bajo_estandar = df[df['DATO'] < min_aceptable].copy()
            for _, row in datos_bajo_estandar.iterrows():
                delta = float(row['DATO']) - limite_curv
                alertas.append({
                    'tipo': 'CURVADO',
                    'tiempo': row['TIEMPO'].isoformat() if hasattr(row['TIEMPO'], 'isoformat') else str(row['TIEMPO']),
                    'temp_ejecutada': round(float(row['DATO']), 1),
                    'temp_limite': f'{limite_curv}±{tol_curv}°C',
                    'limite_numerico': limite_curv,
                    'delta': round(delta, 1),
                    'severidad': 'error'
                })
        
        elif 'e1' in tabla_lower and 'control' in tabla_lower:
            max_aceptable = limite_enf1 + tol_enf1
            datos_sobre_estandar = df[df['DATO'] > max_aceptable].copy()
            for _, row in datos_sobre_estandar.iterrows():
                delta = float(row['DATO']) - limite_enf1
                alertas.append({
                    'tipo': 'ENF1',
                    'tiempo': row['TIEMPO'].isoformat() if hasattr(row['TIEMPO'], 'isoformat') else str(row['TIEMPO']),
                    'temp_ejecutada': round(float(row['DATO']), 1),
                    'temp_limite': f'{limite_enf1}±{tol_enf1}°C',
                    'limite_numerico': limite_enf1,
                    'delta': round(delta, 1),
                    'severidad': 'warning'
                })
        
        return alertas

    
    @staticmethod
    def detectar_picos(signal: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """Detecta picos mínimos y máximos en una señal"""
        min_peaks, _ = find_peaks(-signal, distance=40, prominence=10)
        max_peaks, _ = find_peaks(signal, distance=40, prominence=10)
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
        df = self._normalizar_dato_horno(df, horno)
        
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
    
    def _get_horno_tipo(self, horno: str) -> str:
        """Determina si el horno es continuo (1,2,9) o batch (HCS, HCV10)"""
        horno_upper = horno.upper()
        if 'HCS' in horno_upper or 'HCV10' in horno_upper or 'S1' in horno_upper or 'S2' in horno_upper or 'S3' in horno_upper:
            return 'batch'
        return 'continuo'

    def analizar_enfriamiento(
        self, 
        start_time: str, 
        end_time: str, 
        horno: str
    ) -> Tuple[Dict, plt.Figure, List, List, List, List, List]:
        """
        Enrutador principal para análisis de enfriamiento.
        Bifurca según el tipo de horno: continuo o batch.
        """
        import traceback
        try:
            df = self.db_service.get_thermal_cycles(horno, start_time, end_time)
            if df.empty:
                import matplotlib.pyplot as plt
                return {}, plt.figure(), [], [], [], [], []
            df = self._normalizar_dato_horno(df, horno)
            
            tipo_horno = self._get_horno_tipo(horno)
            
            if tipo_horno == 'batch':
                return self._analizar_enfriamiento_batch_techo(df, horno)
            else:
                return self._analizar_enfriamiento_continuo(df, horno)
        except Exception as e:
            self.logger.error(f"FATAL ERROR en analizar_enfriamiento para {horno}:\n{traceback.format_exc()}")
            raise e

    def _analizar_enfriamiento_batch_techo(self, df: pd.DataFrame, horno: str):
        """
        Análisis especial para hornos Batch (ej. S1, S2, S3, HCV10).
        Evalúa señales que tengan pares Control/Setpoint en el rango 420-650°C.
        Calcula Desviación (Control - Setpoint) y genera alertas si > 7°C.
        
        Soporta múltiples convenciones de nombres:
        - S2/S3/H10: Zona1_TemperaturaControl / Zona1_TemperaturaSetpoint
        - S1: TechoCentro_TemperaturaControl / TechoCentro_TemperaturaSetpoint
              (más señales solo-Control como FondoDerecho que se grafican como referencia)
        """
        config = self.HORNOS_ENFRIAMIENTO_CONFIG['batch']
        temp_min = config['temp_min']
        temp_max = config['temp_max']
        tol_desviacion = config['tolerancia_desviacion']
        
        self.logger.info(f"[BATCH] Iniciando análisis batch para {horno}")
        self.logger.info(f"[BATCH] Señales disponibles: {df['tabla'].unique().tolist()}")
        
        # ── Paso 1: Identificar señales Control y Setpoint ──────────────
        todas_señales = df['tabla'].unique().tolist()
        señales_control = [s for s in todas_señales if 'control' in s.lower()]
        señales_setpoint = [s for s in todas_señales if 'setpoint' in s.lower()]
        
        self.logger.info(f"[BATCH] Señales Control: {señales_control}")
        self.logger.info(f"[BATCH] Señales Setpoint: {señales_setpoint}")
        
        # ── Paso 2: Extraer prefijo de zona de cada señal ───────────────
        # Removemos los sufijos comunes para obtener el prefijo de zona
        def _extraer_zona(nombre_señal: str) -> str:
            """Extrae el prefijo de zona de un nombre de señal.
            Ej: 'TechoCentro_TemperaturaControl' -> 'techocentro'
                'Zona1_TemperaturaSetpoint'      -> 'zona1'
            """
            z = nombre_señal
            # Remover sufijos conocidos (orden importa: primero los más largos)
            for sufijo in ['_TemperaturaControl', '_TemperaturaSetpoint',
                           '_Control', '_Setpoint',
                           'TemperaturaControl', 'TemperaturaSetpoint',
                           'Control', 'Setpoint']:
                z = z.replace(sufijo, '')
            return z.strip(' _-').lower()
        
        # Mapear zona -> señales
        zonas_control = {}
        for s in señales_control:
            zona = _extraer_zona(s)
            zonas_control[zona] = s
        
        zonas_setpoint = {}
        for s in señales_setpoint:
            zona = _extraer_zona(s)
            zonas_setpoint[zona] = s
        
        # Zonas con pares Control+Setpoint (las que podemos analizar)
        zonas_pareadas = set(zonas_control.keys()) & set(zonas_setpoint.keys())
        # Zonas solo-Control (se grafican como referencia)
        zonas_solo_control = set(zonas_control.keys()) - zonas_pareadas
        
        self.logger.info(f"[BATCH] Zonas pareadas (Control+SP): {zonas_pareadas}")
        self.logger.info(f"[BATCH] Zonas solo-Control (referencia): {zonas_solo_control}")
        
        series_data = []
        alertas = []
        resultados = {}
        
        fig, ax = plt.subplots(figsize=(14, 7))
        fig.suptitle(f'Análisis Batch: Desviación - {horno}', fontsize=16, fontweight='bold')
        
        if not zonas_pareadas:
            self.logger.warning(f"[BATCH] No se encontraron pares Control/Setpoint para {horno}")
            resultados['Advertencia'] = "No se encontraron señales con pares Control/Setpoint."
            ax.set_xlabel('Tiempo')
            ax.set_ylabel('Temperatura (°C)')
            ax.grid(True, alpha=0.3)
            plt.tight_layout()
            return resultados, fig, series_data, series_data, alertas, [], []
        
        # ── Paso 3: Preparar DataFrames de Control y Setpoint ───────────
        # Filtrar solo señales que tienen par
        señales_ctrl_pareadas = [zonas_control[z] for z in zonas_pareadas]
        señales_sp_pareadas = [zonas_setpoint[z] for z in zonas_pareadas]
        
        df['TIEMPO'] = pd.to_datetime(df['TIEMPO'])
        df = df.sort_values(by='TIEMPO')
        
        df_control = df[df['tabla'].isin(señales_ctrl_pareadas)].copy()
        df_setpoint = df[df['tabla'].isin(señales_sp_pareadas)].copy()
        
        # Asignar zona usando el mapeo inverso
        ctrl_zona_map = {v: k for k, v in zonas_control.items()}
        sp_zona_map = {v: k for k, v in zonas_setpoint.items()}
        
        df_control['zona'] = df_control['tabla'].map(ctrl_zona_map)
        df_setpoint['zona'] = df_setpoint['tabla'].map(sp_zona_map)
        
        df_control['Control'] = pd.to_numeric(df_control['DATO'], errors='coerce')
        df_setpoint['Setpoint'] = pd.to_numeric(df_setpoint['DATO'], errors='coerce')
        
        df_control = df_control.dropna(subset=['TIEMPO', 'Control']).sort_values('TIEMPO')
        df_setpoint = df_setpoint.dropna(subset=['TIEMPO', 'Setpoint']).sort_values('TIEMPO')
        
        self.logger.info(f"[BATCH] Filas Control (pareadas): {len(df_control)}, Setpoint: {len(df_setpoint)}")
        
        # ── Paso 4: Merge por zona ──────────────────────────────────────
        df_list = []
        for zona in zonas_pareadas:
            dc = df_control[df_control['zona'] == zona].copy()
            ds = df_setpoint[df_setpoint['zona'] == zona].copy()
            self.logger.info(f"[BATCH] Zona '{zona}': Control={len(dc)}, Setpoint={len(ds)}")
            if len(dc) > 0 and len(ds) > 0:
                try:
                    dm = pd.merge_asof(
                        dc[['TIEMPO', 'zona', 'Control', 'tabla']], 
                        ds[['TIEMPO', 'Setpoint']], 
                        on='TIEMPO', 
                        direction='backward'
                    )
                    df_list.append(dm)
                    self.logger.info(f"[BATCH] Zona '{zona}': merge OK, {len(dm)} filas")
                except Exception as e:
                    self.logger.error(f"[BATCH] Error en merge_asof zona '{zona}': {e}")
        
        if df_list:
            df_merged = pd.concat(df_list, ignore_index=True).dropna(subset=['Control', 'Setpoint'])
        else:
            df_merged = pd.DataFrame(columns=['TIEMPO', 'zona', 'Control', 'Setpoint', 'tabla'])
            resultados['Advertencia'] = "No se pudieron emparejar las líneas de Control y Setpoint o faltan datos del PLC."
        
        self.logger.info(f"[BATCH] Total merged: {len(df_merged)} filas")
        
        # ── Paso 5: Filtrar por rango de Setpoint ───────────────────────
        df_rango = df_merged[(df_merged['Setpoint'] >= temp_min) & (df_merged['Setpoint'] <= temp_max)].copy()
        self.logger.info(f"[BATCH] Filas en rango SP [{temp_min}-{temp_max}]: {len(df_rango)}")
        
        if not df_rango.empty:
            df_rango['Desviacion'] = df_rango['Control'] - df_rango['Setpoint']
            
            # ── NUEVO: Filtrar solo fases de enfriamiento (gradiente negativo) ──
            # Calculamos la diferencia del Setpoint respecto a la medición anterior (1 min típicamente)
            df_rango = df_rango.sort_values(['zona', 'TIEMPO'])
            df_rango['Delta_SP'] = df_rango.groupby('zona')['Setpoint'].diff()
            
            # Consideramos enfriamiento si el Setpoint está bajando (Delta_SP < 0)
            # Damos un pequeño margen (-0.1) para evitar ruido estático
            df_rango['Enfriando'] = df_rango['Delta_SP'] < -0.1
            
            # Solo generar alerta si la Desviación > tol_desviacion Y está Enfriando
            df_rango['Alerta'] = (df_rango['Desviacion'].abs() > tol_desviacion) & df_rango['Enfriando']
            
            # Generar diccionarios de alertas
            for _, row in df_rango[df_rango['Alerta']].iterrows():
                alertas.append({
                    'tipo': 'DESVIACION_BATCH',
                    'tiempo': row['TIEMPO'].isoformat(),
                    'temp_ejecutada': round(float(row['Control']), 1),
                    'temp_limite': f"SP {round(float(row['Setpoint']),1)} ±{tol_desviacion}°C",
                    'limite_numerico': float(row['Setpoint']),
                    'delta': round(float(row['Desviacion']), 1),
                    'severidad': 'error'
                })
            
            # Graficar individualmente las zonas detectadas
            zonas_en_rango = df_rango['zona'].unique()
            colores_matplotlib = plt.colormaps[self.CMAP](range(len(zonas_en_rango) * 2 + len(zonas_solo_control)))
            for idx, zona in enumerate(zonas_en_rango):
                df_zona = df_rango[df_rango['zona'] == zona].sort_values('TIEMPO')
                tiempos = df_zona['TIEMPO']
                
                # Plot Control y Setpoint
                ax.plot(tiempos, df_zona['Control'], label=f'{zona} Control', linewidth=2, color=colores_matplotlib[idx*2])
                ax.plot(tiempos, df_zona['Setpoint'], label=f'{zona} SP', linestyle='--', linewidth=2, color=colores_matplotlib[idx*2+1])
                
                # Marcar alertas de esa zona
                colores_desviacion = ['red' if a else 'none' for a in df_zona['Alerta']]
                ax.scatter(tiempos, df_zona['Control'], color=colores_desviacion, s=30, zorder=5)
                
                # Preparar JSON para UI
                tiempos_iso = tiempos.dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
                series_data.append({'name': f'{zona} Control', 'x': tiempos_iso, 'y': df_zona['Control'].tolist(), 'type': 'scatter', 'mode': 'lines'})
                series_data.append({'name': f'{zona} Setpoint', 'x': tiempos_iso, 'y': df_zona['Setpoint'].tolist(), 'type': 'scatter', 'mode': 'lines', 'line': {'dash': 'dash'}})
                
                # Incluir cruces de alerta
                alertas_zona = df_zona[df_zona['Alerta']]
                if not alertas_zona.empty:
                    series_data.append({
                        'name': f'Alertas {zona}', 
                        'x': alertas_zona['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist(), 
                        'y': alertas_zona['Control'].tolist(), 
                        'type': 'scatter', 'mode': 'markers', 
                        'marker': {'color': 'red', 'size': 10, 'symbol': 'x'}
                    })
            
            # ── Paso 6: Agregar señales solo-Control como referencia ────
            color_offset = len(zonas_en_rango) * 2
            for idx_ref, zona_ref in enumerate(zonas_solo_control):
                señal_ref = zonas_control[zona_ref]
                df_ref = df[df['tabla'] == señal_ref].copy()
                df_ref['TIEMPO'] = pd.to_datetime(df_ref['TIEMPO'])
                df_ref['DATO'] = pd.to_numeric(df_ref['DATO'], errors='coerce')
                df_ref = df_ref.dropna(subset=['TIEMPO', 'DATO']).sort_values('TIEMPO')
                # Filtrar al rango de temperatura para que se vea en la gráfica
                df_ref_rango = df_ref[(df_ref['DATO'] >= temp_min) & (df_ref['DATO'] <= temp_max)]
                if not df_ref_rango.empty:
                    ax.plot(df_ref_rango['TIEMPO'], df_ref_rango['DATO'], 
                            label=f'{zona_ref} (ref)', linewidth=1, alpha=0.5,
                            linestyle=':', color=colores_matplotlib[color_offset + idx_ref])
                    tiempos_iso = df_ref_rango['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
                    series_data.append({
                        'name': f'{zona_ref} (ref)', 
                        'x': tiempos_iso, 
                        'y': df_ref_rango['DATO'].tolist(), 
                        'type': 'scatter', 'mode': 'lines',
                        'line': {'dash': 'dot', 'width': 1},
                        'opacity': 0.5
                    })
            
            resultados['Batch_Techo'] = {
                'puntos_evaluados': int(len(df_rango)),
                'puntos_alerta': int(df_rango['Alerta'].sum()),
                'desviacion_maxima': round(float(df_rango['Desviacion'].abs().max()), 1) if len(df_rango) > 0 else 0.0,
                'rango_evaluacion': f"{temp_min}°C - {temp_max}°C"
            }
        else:
            self.logger.warning(f"[BATCH] Sin datos en rango de Setpoint {temp_min}-{temp_max}°C")
            if not df_merged.empty:
                sp_min = df_merged['Setpoint'].min()
                sp_max = df_merged['Setpoint'].max()
                self.logger.warning(f"[BATCH] Rango real de Setpoint: {sp_min:.1f} - {sp_max:.1f}°C")

        ax.set_xlabel('Tiempo')
        ax.set_ylabel('Temperatura (°C)')
        ax.set_ylim(bottom=temp_min - 20, top=temp_max + 20)
        ax.grid(True, alpha=0.3)
        ax.legend()
        plt.tight_layout()
        
        self.logger.info(f"[BATCH] Análisis completado: {len(series_data)} series, {len(alertas)} alertas")
        
        # Las alertas se envían en alertas_curvado para reutilizar la tabla del frontend
        return resultados, fig, series_data, series_data, alertas, [], []

    def _analizar_enfriamiento_continuo(self, df: pd.DataFrame, horno: str):
        """
        Análisis original de enfriamiento continuo (H1, H2, H9).
        Valida límites de Curvado y E1, y calcula gradientes cada 5 min.
        """
        import re as _re
        grupos = _re.findall(r'\d+', str(horno))
        horno_num = str(int(grupos[-1])) if grupos else '2'
        config_horno = self.HORNOS_ENFRIAMIENTO_CONFIG.get(horno_num, self.HORNOS_ENFRIAMIENTO_CONFIG['2'])
        
        temp_min_filtro = config_horno['temp_min_filtro']
        
        df = df[df['tabla'].str.contains('Control', case=False) & ~df['tabla'].str.contains('Setpoint', case=False)]
        df = df[df['tabla'].str.contains('Curv', case=False) | df['tabla'].str.contains('E1', case=False)]
        
        # Las señales críticas se evaluarán iterativamente por substring en lugar de harcodeo estricto
        señales_criticas = ['curv', 'e1']
        
        resultados_enfriamiento = {}
        alertas_totales = []
        gradientes_tabla = []
        
        fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(14, 10))
        fig.suptitle(f'Análisis de Enfriamiento - {horno}', fontsize=16, fontweight='bold')
        colores = plt.colormaps[self.CMAP](range(len(df['tabla'].unique())))
        
        for idx, tabla in enumerate(df['tabla'].unique()):
            grupo = df[df['tabla'] == tabla].copy()
            grupo_enfriamiento = grupo[pd.to_numeric(grupo['DATO'], errors='coerce') > temp_min_filtro].copy()
            
            if grupo_enfriamiento.empty:
                continue
            
            grupo_enfriamiento['TIEMPO'] = pd.to_datetime(grupo_enfriamiento['TIEMPO'])
            grupo_enfriamiento = grupo_enfriamiento.sort_values('TIEMPO').reset_index(drop=True)
            
            # ENVIAMOS CONFIGURACIÓN DEL HORNO
            alertas_señal = self.validar_estandares(grupo_enfriamiento, tabla, config_horno)
            alertas_totales.extend(alertas_señal)
            
            ventana_5min = pd.Timedelta(minutes=5)
            tiempo_inicio = grupo_enfriamiento['TIEMPO'].iloc[0]
            tiempo_fin = grupo_enfriamiento['TIEMPO'].iloc[-1]
            
            gradientes_5min = []
            tiempos_gradientes = []
            
            tiempo_actual = tiempo_inicio
            while tiempo_actual < tiempo_fin:
                ventana_end = tiempo_actual + ventana_5min
                mask = (grupo_enfriamiento['TIEMPO'] >= tiempo_actual) & (grupo_enfriamiento['TIEMPO'] < ventana_end)
                datos_ventana = grupo_enfriamiento[mask]
                
                if len(datos_ventana) >= 2:
                    temp_inicial = float(datos_ventana['DATO'].iloc[0])
                    temp_final = float(datos_ventana['DATO'].iloc[-1])
                    delta_temp = temp_final - temp_inicial
                    delta_tiempo = (datos_ventana['TIEMPO'].iloc[-1] - datos_ventana['TIEMPO'].iloc[0]).total_seconds() / 60
                    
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
            
            temp_10min = []
            if any(critica.lower() in tabla.lower() for critica in señales_criticas):
                ventana_10min = pd.Timedelta(minutes=10)
                tiempo_actual = tiempo_inicio
                while tiempo_actual <= tiempo_fin:
                    ventana_end = tiempo_actual + ventana_10min
                    mask = (grupo_enfriamiento['TIEMPO'] >= tiempo_actual) & (grupo_enfriamiento['TIEMPO'] < ventana_end)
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
            
            resultados_enfriamiento[tabla] = {
                'gradientes_5min': gradientes_5min,
                'temp_10min': temp_10min,
                'gradiente_promedio': round(np.mean([g['gradiente_C_min'] for g in gradientes_5min]), 3) if gradientes_5min else None,
                'gradiente_max': min([g['gradiente_C_min'] for g in gradientes_5min]) if gradientes_5min else None,
                'num_gradientes': len(gradientes_5min),
                'es_señal_critica': any(critica.lower() in tabla.lower() for critica in señales_criticas)
            }
            
            ax1.plot(grupo_enfriamiento['TIEMPO'], pd.to_numeric(grupo_enfriamiento['DATO']), label=tabla[:30], color=colores[idx], linewidth=2, alpha=0.8)
            
            if alertas_señal:
                tiempos_alerta = [pd.to_datetime(a['tiempo']) for a in alertas_señal]
                temps_alerta = [a['temp_ejecutada'] for a in alertas_señal]
                color_alerta = 'red' if alertas_señal[0]['tipo'] == 'CURVADO' else 'orange'
                marker_alerta = 'o' if alertas_señal[0]['tipo'] == 'CURVADO' else 'D'
                ax1.scatter(tiempos_alerta, temps_alerta, color=color_alerta, s=120, marker=marker_alerta, edgecolors='black', linewidths=2, zorder=5, label=f'Alerta {alertas_señal[0]["tipo"]}')
            
            if tiempos_gradientes:
                grad_plot = [pd.to_numeric(grupo_enfriamiento[grupo_enfriamiento['TIEMPO'] >= t]['DATO']).iloc[0] if len(grupo_enfriamiento[grupo_enfriamiento['TIEMPO'] >= t]) > 0 else temp_min_filtro for t in tiempos_gradientes]
                ax1.scatter(tiempos_gradientes, grad_plot, color=colores[idx], s=50, alpha=0.6, marker='v')
        
        for tabla, datos in resultados_enfriamiento.items():
            if ('Curv' in tabla or 'E1' in tabla) and datos['gradientes_5min']:
                tiempos = [pd.to_datetime(g['tiempo_inicio']) + pd.Timedelta(minutes=2.5) for g in datos['gradientes_5min']]
                gradientes = [g['gradiente_C_min'] for g in datos['gradientes_5min']]
                ax2.plot(tiempos, gradientes, marker='o', linewidth=2, label=tabla[:30], markersize=6)
                ax2.axhline(y=0, color='red', linestyle='--', alpha=0.5, linewidth=1)
        
        ax1.set_xlabel('Tiempo', fontsize=12)
        ax1.set_ylabel('Temperatura (°C)', fontsize=12)
        ax1.set_title(f'Temperatura > {temp_min_filtro}°C - Fase de Enfriamiento', fontsize=13)
        
        # Axhlines específicos por horno
        for ax_cfg in config_horno.get('axhlines', []):
            ax1.axhline(y=ax_cfg['y'], color=ax_cfg['color'], linestyle=ax_cfg['linestyle'], alpha=0.7, linewidth=1.5, label=ax_cfg.get('label', ''))
            
        ax1.grid(True, alpha=0.3)
        # Handle duplicate labels in legend
        handles, labels = ax1.get_legend_handles_labels()
        by_label = dict(zip(labels, handles))
        ax1.legend(by_label.values(), by_label.keys(), loc='upper right', fontsize=9)
        
        ax2.set_xlabel('Tiempo', fontsize=12)
        ax2.set_ylabel('Gradiente (°C/min)', fontsize=12)
        ax2.set_title('Gradientes de Enfriamiento cada 5 min (Curvado y E1)', fontsize=13)
        ax2.grid(True, alpha=0.3)
        ax2.legend(loc='upper right', fontsize=9)
        plt.tight_layout()

        series_data = []
        gradientes_series = []
        
        for tabla in df['tabla'].unique():
            grupo = df[df['tabla'] == tabla].copy()
            grupo_enfriamiento = grupo[pd.to_numeric(grupo['DATO'], errors='coerce') > temp_min_filtro].copy()
            if grupo_enfriamiento.empty: continue
            
            grupo_enfriamiento['TIEMPO'] = pd.to_datetime(grupo_enfriamiento['TIEMPO'])
            grupo_enfriamiento = grupo_enfriamiento.sort_values('TIEMPO').reset_index(drop=True)
            
            series_data.append({
                'name': tabla,
                'x': grupo_enfriamiento['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist(),
                'y': [float(v) if pd.notna(v) else None for v in grupo_enfriamiento['DATO'].tolist()],
                'type': 'scatter', 'mode': 'lines', 'line': {'width': 2}
            })
            
            if tabla in resultados_enfriamiento and resultados_enfriamiento[tabla]['gradientes_5min']:
                datos_grad = resultados_enfriamiento[tabla]
                gradientes_series.append({
                    'name': f'Gradientes {tabla}',
                    'x': [g['tiempo_inicio'] for g in datos_grad['gradientes_5min']],
                    'y': [g['gradiente_C_min'] for g in datos_grad['gradientes_5min']],
                    'type': 'scatter', 'mode': 'lines+markers', 'line': {'width': 2}, 'marker': {'size': 8}
                })
        
        ciclo_series = []
        for tabla in df['tabla'].unique():
            grupo = df[df['tabla'] == tabla].dropna(subset=['DATO', 'TIEMPO']).copy()
            if grupo.empty: continue
            grupo['TIEMPO'] = pd.to_datetime(grupo['TIEMPO']).sort_values()
            ciclo_series.append({
                'name': tabla,
                'x': grupo['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist(),
                'y': [float(v) if pd.notna(v) else None for v in grupo['DATO'].tolist()],
                'type': 'scatter', 'mode': 'lines', 'line': {'width': 2.5}
            })
        
        alertas_curvado = [a for a in alertas_totales if a['tipo'] == 'CURVADO']
        alertas_enf1 = [a for a in alertas_totales if a['tipo'] == 'ENF1']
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
        df = self._normalizar_dato_horno(df, horno)
        
        tiempo_total = len(df['TIEMPO'].unique())
        
        # Seleccionar configuración según horno y tipo de cabinas
        # Se usa el ÚLTIMO grupo de dígitos: '01-HCV001'→'001'→1, '01-HCV002'→'002'→2
        import re as _re
        _grupos = _re.findall(r'\d+', str(horno))
        _horno_num = str(int(_grupos[-1])) if _grupos else '2'
        _horno_cfg = self.HORNOS_AUDITORIA_CONFIG.get(
            _horno_num,
            self.HORNOS_AUDITORIA_CONFIG['2']  # fallback a Horno 2
        )
        _tipo_cfg = _horno_cfg.get(
            tipo_cabinas,
            list(_horno_cfg.values())[0]
        )
        filtro_regex   = _tipo_cfg['filtro_regex']
        axhlines_config = _tipo_cfg['axhlines']
        limites_cabinas = _tipo_cfg['limites']  # usado en detección de alertas
        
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
        TOLERANCIA_PROCESO = 5.0  # ±5°C tolerancia sobre los límites de proceso
        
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
            import matplotlib.colors as mcolors
            color_hex = mcolors.to_hex(colores_contexto[idx])
            
            alertas_series.append({
                'name': señal,
                'x': tiempos_plot,
                'y': valores_plot,
                'type': 'scatter',
                'mode': 'lines',
                'line': {'color': color_hex, 'width': 1},
                'opacity': 0.5,
                'hoverinfo': 'y+name'
            })
        
        def _detectar_no_alcance_setpoint(grupo_df, signal_vals, tiempo_ser, limite_objetivo, tolerancia=5.0):
            """
            Detecta ciclos de rampa (sawtooth) donde el pico máximo NO alcanzó
            el límite de proceso objetivo (alerta grave).
            
            Retorna lista de dicts con info de cada ciclo fallido:
            {'tiempo_pico': Timestamp, 'valor_pico': float, 'limite': float, 'deficit': float}
            """
            ciclos_fallidos = []
            signal_np = np.asarray(signal_vals, dtype=np.float64)
            
            # Quitar NaN para detección de picos
            nan_mask = np.isnan(signal_np)
            if nan_mask.all():
                return ciclos_fallidos
            
            try:
                min_peaks, max_peaks = ThermalAnalysisService.detectar_picos(signal_np)
            except Exception:
                return ciclos_fallidos
            
            if len(max_peaks) == 0:
                return ciclos_fallidos
            
            tiempo_arr = np.array(tiempo_ser)
            
            for peak_idx in max_peaks:
                pico_valor = signal_np[peak_idx]
                if np.isnan(pico_valor):
                    continue
                # El pico debe ser grave: no alcanzó el punto designado (límite - tolerancia)
                if pico_valor < (limite_objetivo - tolerancia):
                    ciclos_fallidos.append({
                        'tiempo_pico': tiempo_arr[peak_idx],
                        'valor_pico': float(pico_valor),
                        'limite': float(limite_objetivo),
                        'deficit': round(float(limite_objetivo) - float(pico_valor), 1)
                    })
            
            return ciclos_fallidos
        
        # -------------------------------------------------------
        # Detección GENÉRICA para cualquier horno/cabina
        # Usa limites_cabinas del HORNOS_AUDITORIA_CONFIG del horno actual.
        # Cada cabina en el dict define: ini, fin, setpoint_objetivo.
        # -------------------------------------------------------
        for señal in señales_control:
            # Resolver qué cabina corresponde a esta señal
            cabina_key = None
            cabina_cfg = None
            señal_upper = señal.upper()
            for key, cfg in limites_cabinas.items():
                if key.upper() in señal_upper:
                    cabina_key = key
                    cabina_cfg = cfg
                    break
            
            if not cabina_key:
                continue
            
            grupo = df[df['tabla'] == señal].copy()
            signal = pd.to_numeric(grupo['DATO'], errors='coerce').values
            tiempo = pd.to_datetime(grupo['TIEMPO'])
            
            # -------------------------------------------------------
            # 1) ALERTA GRAVE: el pico del ciclo sawtooth no alcanzó
            #    el setpoint_objetivo de la cabina
            # -------------------------------------------------------
            ciclos_fallidos = _detectar_no_alcance_setpoint(
                grupo, signal, tiempo.values,
                cabina_cfg['setpoint_objetivo'], TOLERANCIA_PROCESO
            )
            
            if ciclos_fallidos:
                tiempos_fallo = [pd.Timestamp(c['tiempo_pico']).strftime('%Y-%m-%dT%H:%M:%S') for c in ciclos_fallidos]
                valores_fallo = [c['valor_pico'] for c in ciclos_fallidos]
                
                alertas_series.append({
                    'name': f'{señal} - ⚠️ No alcanzó setpoint',
                    'x': tiempos_fallo,
                    'y': valores_fallo,
                    'type': 'scatter',
                    'mode': 'markers',
                    'marker': {'color': 'darkred', 'size': 12, 'symbol': 'triangle-down'},
                    'customdata': [f"Déficit: -{c['deficit']}°C (objetivo {c['limite']}°C)" for c in ciclos_fallidos],
                    'hovertemplate': '%{customdata}<extra>%{fullData.name}</extra>'
                })
                
                for c in ciclos_fallidos:
                    all_alertas.append({
                        'señal': señal,
                        'tiempo': pd.Timestamp(c['tiempo_pico']),
                        'valor': c['valor_pico'],
                        'tipo': cabina_key,
                        'subtipo': 'NO_ALCANZA_SETPOINT',
                        'severidad': 'grave',
                        'deficit': c['deficit'],
                        'limite_objetivo': c['limite']
                    })
            
            # -------------------------------------------------------
            # 2) ALERTA TOLERANCIA: señal fuera del rango [fin, ini] ±5°C
            # -------------------------------------------------------
            limite_sup = max(cabina_cfg['ini'], cabina_cfg['fin']) + TOLERANCIA_PROCESO
            limite_inf = min(cabina_cfg['ini'], cabina_cfg['fin']) - TOLERANCIA_PROCESO
            
            alertas_mask = (signal > limite_sup) | (signal < limite_inf)
            
            tiempos_alerta = tiempo[alertas_mask]
            valores_alerta = signal[alertas_mask]
            
            if len(tiempos_alerta) > 0:
                tiempos_iso = tiempos_alerta.dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
                valores_lista = [float(v) for v in valores_alerta]
                
                alertas_series.append({
                    'name': f'{señal} - Fuera de rango (±{int(TOLERANCIA_PROCESO)}°C)',
                    'x': tiempos_iso,
                    'y': valores_lista,
                    'type': 'scatter',
                    'mode': 'markers',
                    'marker': {'color': 'orange', 'size': 6, 'symbol': 'x'}
                })
                
                for t, v in zip(tiempos_alerta, valores_alerta):
                    all_alertas.append({
                        'señal': señal,
                        'tiempo': t,
                        'valor': float(v),
                        'tipo': cabina_key,
                        'subtipo': 'FUERA_DE_RANGO',
                        'severidad': 'warning'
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
        
        # Plotear solo las alertas con diferenciación visual por severidad
        for serie_alerta in alertas_series:
            if not serie_alerta.get('x'):
                continue
            tiempos_plot = pd.to_datetime(serie_alerta['x'])
            valores_plot = serie_alerta['y']
            es_grave = 'No alcanzó setpoint' in serie_alerta.get('name', '')
            color_plot = 'darkred' if es_grave else ('orange' if 'Fuera de rango' in serie_alerta.get('name', '') else 'gray')
            marker_plot = 'v' if es_grave else 'x'
            size_plot = 80 if es_grave else 30
            ax_alertas.scatter(tiempos_plot, valores_plot, color=color_plot,
                               s=size_plot, marker=marker_plot, alpha=0.8,
                               label=serie_alerta['name'][:50])
        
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
        alertas_graves = [a for a in all_alertas if a.get('subtipo') == 'NO_ALCANZA_SETPOINT']
        alertas_warning = [a for a in all_alertas if a.get('subtipo') == 'FUERA_DE_RANGO']
        
        resumen = {
            'tiempo_total_curvado_min': tiempo_total,
            'tiempo_total_curvado_h': self.format_hours_minutes(tiempo_total),
            'total_señales': len(señales),
            'tipo_cabinas': tipo_cabinas,
            'total_alertas_agrupadas': alertas_agrupadas,
            'total_alertas_puntos': len(all_alertas),
            'alertas_graves_no_alcanza_setpoint': len(alertas_graves),
            'alertas_warning_fuera_rango': len(alertas_warning),
            'detalle_alertas_graves': [
                {
                    'señal': a['señal'],
                    'tiempo': a['tiempo'].isoformat() if hasattr(a['tiempo'], 'isoformat') else str(a['tiempo']),
                    'valor': round(a['valor'], 1),
                    'limite_objetivo': a.get('limite_objetivo'),
                    'deficit': a.get('deficit'),
                    'tipo': a['tipo']
                }
                for a in alertas_graves
            ]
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
