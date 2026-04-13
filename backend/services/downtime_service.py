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

    def analyze_batch_downtime(
        self,
        horno: str,
        start_time: str,
        end_time: str,
        temp_threshold: float = 2.0,
        time_threshold_min: float = 500.0,
        neighbors: int = 5,
        inactive_temp_threshold: float = 85.0,
        min_cycle_duration_hours: float = 10.0,
        cycle_threshold_temp: float = 60.0
    ) -> Dict[str, Any]:
        """
        Analiza tiempos muertos en un horno batch (H10, HS1, HS2, HS3).
        Implementa lógica original de agrupar inactividad en secuencias consecutivas.
        """
        try:
            df = self.db_service.get_thermal_cycles(horno, start_time, end_time)
            
            if df.empty:
                return {
                    'success': False,
                    'error': f'No hay datos en la BD para {horno} entre {start_time} y {end_time}. Verifica el rango de fechas.',
                    'horno': horno,
                    'start_time': start_time,
                    'end_time': end_time
                }
            
            # Utilizar solo la primera tabla registrada
            primera_tabla = df['tabla'].iloc[0]
            df_datos = df[df['tabla'] == primera_tabla].copy()
            df_datos['TIEMPO'] = pd.to_datetime(df_datos['TIEMPO'])
            df_datos = df_datos.sort_values('TIEMPO').reset_index(drop=True)
            
            # Convertir la diferencia de tiempo desde Epoch a segundos de manera robusta
            df_datos['TIEMPO_NUM'] = (df_datos['TIEMPO'] - pd.Timestamp("1970-01-01")).dt.total_seconds()
            
            datos_temp = pd.to_numeric(df_datos['DATO'], errors='coerce').to_numpy(dtype=float)
            datos_time = df_datos['TIEMPO_NUM'].to_numpy(dtype=float)
            
            n = len(df_datos)
            time_threshold_sec = time_threshold_min * 60.0
            
            inactive_points = []
            
            for i in range(n):
                left_start = max(0, i - neighbors)
                right_end = min(n, i + 1 + neighbors)
                
                leftie_temp = datos_temp[left_start:i]
                rightie_temp = datos_temp[i + 1:right_end]
                leftie_time = datos_time[left_start:i]
                rightie_time = datos_time[i + 1:right_end]
                
                current_temp = float(datos_temp[i])
                current_time = float(datos_time[i])
                
                if np.isnan(current_temp):
                    continue
                
                temp_similar_left = (len(leftie_temp) == 0) or np.all(np.abs(leftie_temp - current_temp) < temp_threshold)
                temp_similar_right = (len(rightie_temp) == 0) or np.all(np.abs(rightie_temp - current_temp) < temp_threshold)
                
                time_similar_left = (len(leftie_time) == 0) or np.all(np.abs(leftie_time - current_time) < time_threshold_sec)
                time_similar_right = (len(rightie_time) == 0) or np.all(np.abs(rightie_time - current_time) < time_threshold_sec)
                
                if temp_similar_left and temp_similar_right and time_similar_left and time_similar_right:
                    inactive_points.append(i)
                    
            # Puntos por debajo de umbral (según solicitud: incluye cualquier punto < 85)
            inactive_under_threshold = [
                i for i in range(n)
                if float(datos_temp[i]) < inactive_temp_threshold
            ]
            
            total_inactive_min = 0.0
            daily_times = []
            
            episodios = []
            
            if inactive_under_threshold:
                # Agrupar consecutivos
                idxs = np.array(inactive_under_threshold, dtype=int)
                splits = np.where(np.diff(idxs) > 1)[0] + 1
                groups = np.split(idxs, splits)
                
                for group in groups:
                    if group.size == 0:
                        continue
                    
                    duration_sec = 0.0
                    for j in range(len(group) - 1):
                        if group[j + 1] == group[j] + 1:
                            val_next = float(datos_time[group[j + 1]])
                            val_curr = float(datos_time[group[j]])
                            duration_sec += (val_next - val_curr)
                    
                    # Round duration_min to 2 decimals per episode
                    duration_min = round(float(duration_sec) / 60.0, 2)
                    
                    if duration_min > 1.0:
                        start_idx = int(group[0])
                        end_idx = int(group[-1])
                        
                        t_val_start = df_datos['TIEMPO'].values[start_idx]
                        t_val_end = df_datos['TIEMPO'].values[end_idx]
                        t_start = pd.to_datetime(t_val_start)
                        t_end = pd.to_datetime(t_val_end)
                        
                        temps = pd.to_numeric(df_datos['DATO'].iloc[group], errors='coerce').dropna()
                        temp_avg = float(temps.mean()) if len(temps) > 0 else 0.0
                        
                        episodios.append({
                            'start': t_start.strftime('%Y-%m-%d %H:%M:%S'),
                            'end': t_end.strftime('%Y-%m-%d %H:%M:%S'),
                            'duration_min': duration_min,
                            'temp_avg': float(f"{temp_avg:.1f}")
                        })
                
                # Segun solicitud: si episodios están cerca <= 60 min, contar como uno solo
                if episodios:
                    merged = []
                    curr = episodios[0].copy()
                    
                    for i in range(1, len(episodios)):
                        nxt = episodios[i]
                        t_curr_end = pd.to_datetime(curr['end'])
                        t_nxt_start = pd.to_datetime(nxt['start'])
                        
                        gap_min = (t_nxt_start - t_curr_end).total_seconds() / 60.0
                        
                        if gap_min <= 60.0:
                            # Combinar: Inicio del primero, fin del último, suma de duraciones
                            curr['end'] = nxt['end']
                            curr['duration_min'] = round(curr['duration_min'] + nxt['duration_min'], 2)
                            # Para temp_avg podriamos ponderar o dejar el inicial. Dejamos el inicial por simplicidad.
                        else:
                            merged.append(curr)
                            curr = nxt.copy()
                    
                    merged.append(curr)
                    episodios = merged
                    
                # Calcular total_inactive_min final de los episodios (ya sea mezclados o no)
                total_inactive_min = sum(ep['duration_min'] for ep in episodios)
                
                # Resumen diario based on merged episodes
                for ep in episodios:
                    t_start = pd.to_datetime(ep['start'])
                    d = t_start.date()
                    daily_times.append({'Date': str(d), 'Inactive_Duration_Minutes': ep['duration_min']})
            
            daily_resumen = []
            if daily_times:
                daily_df = pd.DataFrame(daily_times)
                daily_df = daily_df.groupby('Date')['Inactive_Duration_Minutes'].sum().reset_index()
                for _, row in daily_df.iterrows():
                    val_min = float(row['Inactive_Duration_Minutes'])
                    daily_resumen.append({
                        'Date': row['Date'],
                        'Inactive_Duration_Minutes': float(f"{val_min:.2f}")
                    })
                    
            from datetime import timedelta
            min_cycle_duration = timedelta(hours=float(min_cycle_duration_hours))
            cycle_count: int = 0
            in_cycle: bool = False
            cycle_start = None
            
            for _, row in df_datos.iterrows():
                temp = float(row['DATO']) if pd.notna(row['DATO']) else 0.0
                t = row['TIEMPO']
                
                if not in_cycle and temp >= cycle_threshold_temp:
                    in_cycle = True
                    cycle_start = t
                elif in_cycle and temp <= cycle_threshold_temp:
                    if cycle_start and (t - cycle_start) >= min_cycle_duration:
                        cycle_count += 1
                    in_cycle = False
                    cycle_start = None
                    
            avg_cycle_time = 0.0
            if cycle_count > 0:
                avg_cycle_time = float(total_inactive_min) / float(cycle_count)
                
            grafico_series = [{
                'x': df_datos['TIEMPO'].dt.strftime('%Y-%m-%d %H:%M:%S').tolist(),
                'y': pd.to_numeric(df_datos['DATO'], errors='coerce').fillna(0).tolist(),
                'type': 'scatter',
                'mode': 'lines',
                'name': primera_tabla,
                'line': {'color': '#3b82f6'}
            }]
            
            if inactive_under_threshold:
                grafico_series.append({
                    'x': df_datos['TIEMPO'].iloc[inactive_under_threshold].dt.strftime('%Y-%m-%d %H:%M:%S').tolist(),
                    'y': pd.to_numeric(df_datos['DATO'].iloc[inactive_under_threshold], errors='coerce').fillna(0).tolist(),
                    'type': 'scatter',
                    'mode': 'markers',
                    'name': 'Inactivo',
                    'marker': {'color': '#ef4444', 'size': 6}
                })

            return {
                'success': True,
                'horno': horno,
                'start_time': start_time,
                'end_time': end_time,
                'total_inactive_time_minutes': float(f"{float(total_inactive_min):.2f}"),
                'cycle_count': cycle_count,
                'average_cycle_time': float(f"{avg_cycle_time:.2f}"),
                'daily_inactive': daily_resumen,
                'signal_analyzed': primera_tabla,
                'episodios': episodios,
                'grafico_series': grafico_series
            }
            
        except Exception as e:
            self.logger.error(f"Error en análisis batch (horno {horno}): {str(e)}")
            return {
                'success': False,
                'error': str(e),
                'horno': horno,
                'start_time': start_time,
                'end_time': end_time
            }


# Singleton
_downtime_service: Optional[DowntimeService] = None

def get_downtime_service() -> DowntimeService:
    """Obtiene instancia singleton del servicio"""
    global _downtime_service
    if _downtime_service is None:
        _downtime_service = DowntimeService()
    return _downtime_service
