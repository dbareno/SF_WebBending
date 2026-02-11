# -*- coding: utf-8 -*-
"""
Downtime Analysis Service - Análisis de Tiempos Muertos
========================================================
Adaptación del código de Diego (HornoContinuoAnalyzer) para el backend de SmartBending-IA.
Detecta inactividad térmica por estabilidad local y genera episodios de tiempos muertos.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import re

from backend.services.database_service import get_database_service
from backend.utils.logger import thermal_logger


class DowntimeService:
    """
    Servicio de análisis de tiempos muertos para hornos continuos.
    """
    
    def __init__(self):
        self.logger = thermal_logger
        self.db_service = get_database_service()
    
    def analyze_downtime(
        self,
        horno: str,
        start_time: str,
        hours_duration: int = 24,
        tipo_cabinas: str = 'Precalentamientos',
        temp_threshold: float = 5.0,
        time_threshold_min: float = 100.0,
        neighbors: float = 3.5,
        inactive_temp_threshold: float = 590,
        inactive_temp_min_threshold: float = 200
    ) -> Dict[str, Any]:
        """
        Analiza tiempos muertos en un horno continuo.
        
        Args:
            horno: ID del horno ('01-HCV001', '01-HCV002', etc.)
            start_time: Inicio del análisis (formato: 'YYYY-MM-DD HH:MM:SS')
            hours_duration: Duración del análisis en horas
            tipo_cabinas: 'Precalentamientos' o 'Enfriamientos'
            temp_threshold: Umbral de variación de temperatura (°C)
            time_threshold_min: Umbral de vecindad temporal (minutos)
            neighbors: Número de vecinos para análisis de estabilidad
            inactive_temp_threshold: Límite superior de temperatura inactiva
            inactive_temp_min_threshold: Límite inferior de temperatura inactiva
        
        Returns:
            Dict con resultados del análisis
        """
        try:
            # Calcular fecha fin
            start_dt = datetime.strptime(start_time, '%Y-%m-%d %H:%M:%S')
            end_dt = start_dt + timedelta(hours=hours_duration)
            end_time = end_dt.strftime('%Y-%m-%d %H:%M:%S')
            
            # Obtener datos
            df = self.db_service.get_thermal_cycles(horno, start_time, end_time)
            
            if df.empty:
                return {
                    'success': False,
                    'error': 'No hay datos para el período solicitado',
                    'horno': horno,
                    'start_time': start_time
                }
            
            # Aplicar filtros por tipo de cabinas
            df = self._apply_cabin_filters(df, tipo_cabinas)
            
            # Filtrar solo señales de control
            df = df[df['tabla'].astype(str).str.endswith('TemperaturaControl')]
            
            if df.empty:
                return {
                    'success': False,
                    'error': 'No hay señales de control en el período',
                    'horno': horno,
                    'start_time': start_time
                }
            
            # Preparar datos
            df['TIEMPO'] = pd.to_datetime(df['TIEMPO'])
            df = df.sort_values(['tabla', 'TIEMPO']).reset_index(drop=True)
            
            # Análisis por señal
            signals_analysis = {}
            global_inactive_minutes = 0
            grafico_series = []
            
            for tabla, grupo in df.groupby('tabla', sort=False):
                # Análisis de la señal
                result = self._analyze_signal(
                    grupo.copy(),
                    temp_threshold=temp_threshold,
                    time_threshold_min=time_threshold_min,
                    neighbors=neighbors,
                    inactive_temp_hi=inactive_temp_threshold,
                    inactive_temp_lo=inactive_temp_min_threshold
                )
                
                # Agrupar episodios
                episodios = self._group_episodes(
                    grupo,
                    result['inactive_indices'],
                    max_gap_min=5,
                    min_duration_min=10
                )
                
                # Calcular tiempo total
                total_min = sum(ep['duration_min'] for ep in episodios)
                global_inactive_minutes += total_min
                
                signals_analysis[tabla] = {
                    'total_min': round(total_min, 1),
                    'episodios': episodios
                }
                
                # Series para gráfico (señal completa)
                tiempos_iso = grupo['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist()
                valores = [float(v) if pd.notna(v) else None for v in grupo['DATO'].tolist()]
                
                grafico_series.append({
                    'name': tabla,
                    'x': tiempos_iso,
                    'y': valores,
                    'type': 'scatter',
                    'mode': 'lines',
                    'line': {'width': 1.5}
                })
                
                # Puntos inactivos
                if result['inactive_indices']:
                    pts_inactivos = grupo.iloc[result['inactive_indices']]
                    grafico_series.append({
                        'name': f'{tabla} (TM)',
                        'x': pts_inactivos['TIEMPO'].dt.strftime('%Y-%m-%dT%H:%M:%S').tolist(),
                        'y': [float(v) if pd.notna(v) else None for v in pts_inactivos['DATO'].tolist()],
                        'type': 'scatter',
                        'mode': 'markers',
                        'marker': {'color': 'black', 'size': 6, 'symbol': 'x'}
                    })
            
            return {
                'success': True,
                'horno': horno,
                'tipo_cabinas': tipo_cabinas,
                'start_time': start_time,
                'global_inactive_minutes': round(global_inactive_minutes, 1),
                'signals_analysis': signals_analysis,
                'grafico_series': grafico_series
            }
        
        except Exception as e:
            self.logger.error(f"Error en análisis de tiempos muertos: {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'horno': horno,
                'start_time': start_time
            }
    
    def _apply_cabin_filters(self, df: pd.DataFrame, tipo_cabinas: str) -> pd.DataFrame:
        """Aplica filtros según tipo de cabinas"""
        if tipo_cabinas == 'Precalentamientos':
            # PC o Curv
            mask = df['tabla'].astype(str).str.contains(
                'PC1|PC2|PC3|PC4|PC5|Curv|zona1|techocentro', 
                case=False, 
                regex=True, 
                na=False
            )
            return df[mask]
        elif tipo_cabinas == 'Enfriamientos':
            # E1, E2, E3, etc
            mask = df['tabla'].astype(str).str.contains(
                'E1|E2|E3|E4|E5|Curv', 
                case=False, 
                regex=True, 
                na=False
            )
            return df[mask]
        return df
    
    def _analyze_signal(
        self,
        signal_df: pd.DataFrame,
        temp_threshold: float,
        time_threshold_min: float,
        neighbors: float,
        inactive_temp_hi: float,
        inactive_temp_lo: float
    ) -> Dict:
        """
        Analiza una señal específica para detectar inactividad.
        
        Regla de estabilidad:
        - Un punto es "estable" si sus vecinos (izq y der) tienen temperatura y tiempo similares
        - Estable + dentro de banda de temperatura = inactivo
        """
        # Preparar datos
        signal_df = signal_df.copy()
        signal_df['TIEMPO'] = pd.to_datetime(signal_df['TIEMPO'])
        signal_df = signal_df.sort_values('TIEMPO').reset_index(drop=True)
        
        datos_temp = pd.to_numeric(signal_df['DATO'], errors='coerce').to_numpy(dtype=float)
        datos_time = signal_df['TIEMPO'].view('int64').to_numpy()
        
        n = len(signal_df)
        time_threshold_ns = float(time_threshold_min) * 60.0 * 1e9
        neighbors_int = int(neighbors)
        
        # Detección de puntos estables
        inactive_points = []
        
        for i in range(n):
            left_start = max(0, i - neighbors_int)
            left_end = i
            right_start = i + 1
            right_end = min(n, i + 1 + neighbors_int)
            
            # Necesitamos al menos un vecino a cada lado
            if left_end - left_start == 0 or right_end - right_start == 0:
                continue
            
            current_temp = float(datos_temp[i])
            current_time = int(datos_time[i])
            
            if np.isnan(current_temp):
                continue
            
            # Diferencias de temperatura
            temp_diff_left = np.abs(datos_temp[left_start:left_end] - current_temp)
            temp_diff_right = np.abs(datos_temp[right_start:right_end] - current_temp)
            
            # Diferencias de tiempo
            time_diff_left = np.abs(datos_time[left_start:left_end] - current_time)
            time_diff_right = np.abs(datos_time[right_start:right_end] - current_time)
            
            # Validar estabilidad (todos los vecinos dentro de umbral)
            temp_stable = (
                np.all(temp_diff_left < temp_threshold) and
                np.all(temp_diff_right < temp_threshold)
            )
            time_stable = (
                np.all(time_diff_left < time_threshold_ns) and
                np.all(time_diff_right < time_threshold_ns)
            )
            
            if temp_stable and time_stable:
                inactive_points.append(i)
        
        # Filtrar por banda de temperatura
        lo = float(inactive_temp_lo)
        hi = float(inactive_temp_hi)
        
        if lo > hi:
            lo, hi = hi, lo
        
        inactive_under_threshold = [
            i for i in inactive_points
            if lo <= float(datos_temp[i]) <= hi
        ]
        
        return {
            'inactive_indices': inactive_under_threshold,
            'total_inactive': len(inactive_under_threshold)
        }
    
    def _group_episodes(
        self,
        signal_df: pd.DataFrame,
        inactive_indices: List[int],
        max_gap_min: int = 5,
        min_duration_min: float = 10.0
    ) -> List[Dict]:
        """
        Agrupa puntos inactivos contiguos en episodios.
        """
        if not inactive_indices:
            return []
        
        episodios = []
        idxs = np.array(inactive_indices, dtype=int)
        
        # Encontrar saltos en los índices
        splits = np.where(np.diff(idxs) > 1)[0] + 1
        groups = np.split(idxs, splits)
        
        for group in groups:
            if group.size == 0:
                continue
            
            idx_start = int(group[0])
            idx_end = int(group[-1])
            
            t_start = pd.to_datetime(signal_df['TIEMPO'].iloc[idx_start])
            t_end = pd.to_datetime(signal_df['TIEMPO'].iloc[idx_end])
            
            duration_min = (t_end - t_start).total_seconds() / 60.0
            
            # Filtrar por duración mínima
            if duration_min >= min_duration_min:
                temps = pd.to_numeric(
                    signal_df['DATO'].iloc[group], 
                    errors='coerce'
                ).dropna()
                
                episodios.append({
                    'start': t_start.strftime('%Y-%m-%d %H:%M:%S'),
                    'end': t_end.strftime('%Y-%m-%d %H:%M:%S'),
                    'duration_min': round(duration_min, 1),
                    'temp_avg': round(float(temps.mean()), 1) if len(temps) > 0 else 0.0
                })
        
        return episodios


# Singleton
_downtime_service: Optional[DowntimeService] = None

def get_downtime_service() -> DowntimeService:
    """Obtiene instancia singleton del servicio"""
    global _downtime_service
    if _downtime_service is None:
        _downtime_service = DowntimeService()
    return _downtime_service
