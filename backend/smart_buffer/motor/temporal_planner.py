"""
Módulo de Planificación Temporal del Buffer de Hornos

Este módulo simula la distribución de cargues en hornos a lo largo del día operativo
(9pm a 9pm), considerando:
- Hornos Continuos: Cadencia fija entre carros
- Hornos Batch: Tiempo de procesamiento por nivel/receta

Autor: Sistema de Optimización Buffer Curvado
"""

from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from collections import defaultdict
import pandas as pd


class PlanificadorTemporal:
    """
    Planificador de carros en hornos durante el día operativo.
    """
    
    def __init__(self, config_restricciones):
        """
        Inicializa el planificador con la configuración de hornos.
        
        Args:
            config_restricciones: Instancia de ConfiguracionRestricciones
        """
        self.config = config_restricciones
        
        # Mapas de configuración por horno
        self.config_continuos = {h.horno: h for h in config_restricciones.config_hornos_continuos}
        
        # Mapa de recetas: {horno: {nivel: receta}}
        self.recetas_batch = defaultdict(dict)
        for receta in config_restricciones.recetas_hornos_batch:
            self.recetas_batch[receta.horno][receta.nivel] = receta
    
    def calcular_inicio_dia_operativo(self, fecha_referencia: Optional[datetime] = None) -> Tuple[datetime, datetime]:
        """
        Calcula el inicio y fin del día operativo (9pm a 9pm).
        
        Args:
            fecha_referencia: Fecha de referencia (default: ahora)
        
        Returns:
            Tupla (fecha_inicio, fecha_fin)
        """
        if fecha_referencia is None:
            fecha_referencia = datetime.now()
        
        # Si ya pasamos las 9pm hoy, el día operativo empieza hoy a las 9pm
        # Si no, empieza ayer a las 9pm
        if fecha_referencia.hour >= 21:
            dia_inicio = fecha_referencia.date()
        else:
            dia_inicio = fecha_referencia.date() - timedelta(days=1)
        
        fecha_inicio = datetime.combine(dia_inicio, datetime.strptime("21:00", "%H:%M").time())
        fecha_fin = fecha_inicio + timedelta(hours=24)
        
        return fecha_inicio, fecha_fin
    
    def planificar_horno_continuo(self, horno: str, cargues: List[Dict], 
                                   fecha_inicio: datetime, fecha_fin: datetime) -> List[Dict]:
        """
        Planifica cargues en un horno continuo según su cadencia.
        
        Args:
            horno: Nombre del horno (ej: 'h1')
            cargues: Lista de cargues asignados a este horno
            fecha_inicio: Inicio del día operativo
            fecha_fin: Fin del día operativo
        
        Returns:
            Lista de eventos del timeline con hora_ingreso
        """
        if horno not in self.config_continuos:
            return []
        
        config_horno = self.config_continuos[horno]
        timeline = []
        hora_actual = fecha_inicio
        
        for cargue in cargues:
            # Verificar si cabe en el día
            if hora_actual >= fecha_fin:
                break
            
            timeline.append({
                'horno': horno,
                'hora_ingreso': hora_actual,
                'cargue_id': cargue.get('id', cargue.get('Cargue_ID', 'N/A')),
                'nivel': cargue.get('nivel', cargue.get('Nivel', 0)),
                'num_piezas': cargue.get('num_piezas', cargue.get('Num_Piezas', 0)),
                'setarea_cargue': cargue.get('TotalSetArea', 0.0),
                'tipo': 'CONTINUO'
            })
            
            # Siguiente slot según cadencia
            hora_actual += timedelta(minutes=config_horno.minutos_entre_carros)
        
        return timeline
    
    def _buscar_mejor_receta(self, horno, nivel_agp, cargue_dict):
        """
        Busca la mejor receta para un cargue, priorizando recetas con filtros específicos.
        
        Args:
            horno: Nombre del horno ('h10', 's1', etc.)
            nivel_agp: Nivel AGP del cargue (int)
            cargue_dict: Diccionario con información del cargue (Cliente, Vehiculo, Composicion)
        
        Returns:
            RecetaHornoBatch o None si no hay receta aplicable
        """
        if horno not in self.recetas_batch:
            return None
        
        candidatas = []
        
        # Buscar todas las recetas aplicables para este nivel
        for nivel_key, receta in self.recetas_batch[horno].items():
            # Matching de nivel (int o string)
            if nivel_key != nivel_agp and str(nivel_key) != str(nivel_agp):
                continue
            
            # Verificar si los filtros de la receta aplican al cargue
            if receta.aplica_a_cargue(cargue_dict):
                # Calcular prioridad (más filtros = más específica = mayor prioridad)
                prioridad = receta.calcular_prioridad()
                candidatas.append((prioridad, receta))
        
        if not candidatas:
            return None
        
        # Retornar receta con más filtros (más específica)
        candidatas.sort(key=lambda x: x[0], reverse=True)
        return candidatas[0][1]
    
    def planificar_horno_batch(self, horno: str, cargues: List[Dict],
                               fecha_inicio: datetime, fecha_fin: datetime) -> List[Dict]:
        """
        Planifica cargues en un horno batch según tiempos de recetas.
        
        Args:
            horno: Nombre del horno (ej: 's1')
            cargues: Lista de cargues asignados a este horno
            fecha_inicio: Inicio del día operativo
            fecha_fin: Fin del día operativo
        
        Returns:
            Lista de eventos del timeline con hora_ingreso y hora_salida
        """
        if horno not in self.recetas_batch:
            return []
        
        timeline = []
        hora_actual = fecha_inicio
        
        for cargue in cargues:
            nivel_agp = cargue.get('nivel', cargue.get('Nivel', 0))
            
            # Buscar mejor receta usando filtros inteligentes
            receta = self._buscar_mejor_receta(horno, nivel_agp, cargue)
            
            if receta is None:
                print(f"   ⚠️  ADVERTENCIA: No hay receta configurada para {horno.upper()} cargue {cargue.get('id', 'N/A')}")
                print(f"       Nivel: {nivel_agp}, Cliente: {cargue.get('Cliente', 'N/A')}, Vehiculo: {cargue.get('Vehiculo', 'N/A')}, Composicion: {cargue.get('Composicion', 'N/A')}")
                continue
            
            tiempo_proceso = timedelta(minutes=receta.tiempo_minutos)
            hora_salida = hora_actual + tiempo_proceso
            
            # Verificar si cabe en el día
            if hora_salida <= fecha_fin:
                timeline.append({
                    'horno': horno,
                    'hora_ingreso': hora_actual,
                    'hora_salida': hora_salida,
                    'cargue_id': cargue.get('id', cargue.get('Cargue_ID', 'N/A')),
                    'nivel': nivel_agp,
                    'num_piezas': cargue.get('num_piezas', cargue.get('Num_Piezas', 0)),
                    'tiempo_minutos': receta.tiempo_minutos,
                    'receta': receta.nombre_receta,
                    'setarea_cargue': cargue.get('TotalSetArea', 0.0),
                    'tipo': 'BATCH'
                })
                
                # El siguiente carro entra cuando sale el actual
                hora_actual = hora_salida
            else:
                # No cabe más
                break
        
        return timeline
    
    def generar_plan_diario(self, cargues_por_horno: Dict[str, List[Dict]], 
                           fecha_referencia: Optional[datetime] = None) -> Dict:
        """
        Genera el plan completo del día para todos los hornos.
        
        Args:
            cargues_por_horno: Dict {nombre_horno: [lista_cargues]}
            fecha_referencia: Fecha de referencia (default: ahora)
        
        Returns:
            Dict con:
                - 'fecha_inicio': datetime
                - 'fecha_fin': datetime
                - 'timeline': Lista completa de eventos ordenados
                - 'resumen_por_horno': Dict con estadísticas
        """
        fecha_inicio, fecha_fin = self.calcular_inicio_dia_operativo(fecha_referencia)
        
        timeline_completo = []
        resumen_por_horno = {}
        
        # Procesar hornos continuos
        for horno in ['h1', 'h2', 'h9']:
            if horno in cargues_por_horno and len(cargues_por_horno[horno]) > 0:
                timeline_horno = self.planificar_horno_continuo(
                    horno, cargues_por_horno[horno], fecha_inicio, fecha_fin
                )
                timeline_completo.extend(timeline_horno)
                
                setarea_total = sum(t['setarea_cargue'] for t in timeline_horno)
                
                resumen_por_horno[horno] = {
                    'tipo': 'CONTINUO',
                    'cargues_planificados': len(timeline_horno),
                    'cargues_totales': len(cargues_por_horno[horno]),
                    'cargues_no_cabidos': len(cargues_por_horno[horno]) - len(timeline_horno),
                    'setarea_total': setarea_total
                }
        
        # Procesar hornos batch
        for horno in ['s1', 's2', 's3', 'h10']:
            if horno in cargues_por_horno and len(cargues_por_horno[horno]) > 0:
                timeline_horno = self.planificar_horno_batch(
                    horno, cargues_por_horno[horno], fecha_inicio, fecha_fin
                )
                timeline_completo.extend(timeline_horno)
                
                if timeline_horno:
                    tiempo_total = sum(t['tiempo_minutos'] for t in timeline_horno)
                    utilizacion = (tiempo_total / (24 * 60)) * 100
                    setarea_total = sum(t['setarea_cargue'] for t in timeline_horno)
                else:
                    tiempo_total = 0
                    utilizacion = 0
                    setarea_total = 0.0
                
                resumen_por_horno[horno] = {
                    'tipo': 'BATCH',
                    'cargues_planificados': len(timeline_horno),
                    'cargues_totales': len(cargues_por_horno[horno]),
                    'cargues_no_cabidos': len(cargues_por_horno[horno]) - len(timeline_horno),
                    'tiempo_total_minutos': tiempo_total,
                    'utilizacion_porcentaje': utilizacion,
                    'setarea_total': setarea_total
                }
        
        # Ordenar timeline por hora de ingreso
        timeline_completo.sort(key=lambda x: x['hora_ingreso'])
        
        return {
            'fecha_inicio': fecha_inicio,
            'fecha_fin': fecha_fin,
            'timeline': timeline_completo,
            'resumen_por_horno': resumen_por_horno
        }
    
    def exportar_plan_a_excel(self, plan: Dict, archivo_salida: str):
        """
        Exporta el plan diario a un archivo Excel.
        
        Args:
            plan: Resultado de generar_plan_diario()
            archivo_salida: Ruta del archivo Excel de salida
        """
        # Preparar datos para Excel
        datos_timeline = []
        total_setarea_dia = 0.0
        
        for evento in plan['timeline']:
            setarea_evento = evento.get('setarea_cargue', 0.0)
            total_setarea_dia += setarea_evento
            
            fila = {
                'Horno': evento['horno'].upper(),
                'Tipo_Horno': evento['tipo'],
                'Hora_Ingreso': evento['hora_ingreso'].strftime('%Y-%m-%d %H:%M'),
                'Cargue_ID': evento['cargue_id'],
                'Nivel': evento['nivel'],
                'Num_Piezas': evento['num_piezas'],
                'SetArea_m2': f"{setarea_evento:.3f}"
            }
            
            if evento['tipo'] == 'BATCH':
                fila['Hora_Salida'] = evento['hora_salida'].strftime('%Y-%m-%d %H:%M')
                fila['Tiempo_Proceso_Min'] = evento['tiempo_minutos']
                fila['Receta'] = evento['receta']
            else:
                fila['Hora_Salida'] = '-'
                fila['Tiempo_Proceso_Min'] = '-'
                fila['Receta'] = '-'
            
            datos_timeline.append(fila)
        
        # Agregar fila de totales
        fila_total = {
            'Horno': 'TOTAL DIA',
            'Tipo_Horno': '',
            'Hora_Ingreso': '',
            'Cargue_ID': '',
            'Nivel': '',
            'Num_Piezas': sum(int(f['Num_Piezas']) for f in datos_timeline),
            'SetArea_m2': f"{total_setarea_dia:.3f}",
            'Hora_Salida': '',
            'Tiempo_Proceso_Min': '',
            'Receta': ''
        }
        datos_timeline.append(fila_total)
        
        # Crear DataFrame
        df_timeline = pd.DataFrame(datos_timeline)
        
        # Preparar resumen
        datos_resumen = []
        for horno, stats in plan['resumen_por_horno'].items():
            fila_resumen = {
                'Horno': horno.upper(),
                'Tipo': stats['tipo'],
                'Cargues_Planificados': stats['cargues_planificados'],
                'Cargues_Totales': stats['cargues_totales'],
                'Cargues_No_Cabidos': stats['cargues_no_cabidos'],
                'SetArea_Total_m2': f"{stats.get('setarea_total', 0.0):.3f}"
            }
            
            if stats['tipo'] == 'BATCH':
                fila_resumen['Tiempo_Total_Min'] = stats.get('tiempo_total_minutos', 0)
                fila_resumen['Utilizacion_%'] = f"{stats.get('utilizacion_porcentaje', 0):.1f}%"
            else:
                fila_resumen['Tiempo_Total_Min'] = '-'
                fila_resumen['Utilizacion_%'] = '-'
            
            datos_resumen.append(fila_resumen)
        
        df_resumen = pd.DataFrame(datos_resumen)
        
        # Exportar a Excel con dos hojas
        with pd.ExcelWriter(archivo_salida, engine='openpyxl') as writer:
            df_timeline.to_excel(writer, sheet_name='Timeline_Dia', index=False)
            df_resumen.to_excel(writer, sheet_name='Resumen_Hornos', index=False)
        
        return True
