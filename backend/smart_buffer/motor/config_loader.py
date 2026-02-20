# motor/config_loader.py
"""
Módulo para cargar configuraciones de restricciones desde archivos Excel.
Parsea reglas de negocio y las convierte en estructuras de datos Python.
"""

import pandas as pd
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Union
from pathlib import Path


# ============================================================================
# DATACLASSES PARA ALMACENAR CONFIGURACIONES
# ============================================================================

@dataclass
class ReglaComposicion:
    """Regla para restricciones de composición de vidrio (BORO)"""
    id_regla: int
    nombre: str
    tipo_composicion: str  # 'CON_BORO' o 'SL_PURO'
    hornos_permitidos: List[str]
    activa: bool
    comentario: str = ""


@dataclass
class ReglaCompatibilidad:
    """Regla para compatibilidad entre tipos de piezas en un mismo cargue"""
    id_regla: int
    nombre: str
    tipo_1: str  # Puede ser tipo de composición o nivel
    tipo_2: str
    compatible: bool  # True si se pueden mezclar, False si no
    activa: bool
    comentario: str = ""


@dataclass
class ReglaCliente:
    """Regla específica para clientes"""
    id_regla: int
    cliente: str
    condicion_tipo_pieza: str  # 'WINDSHIELD', 'Lat', '*'
    opcion_horno: str  # 'Opcion_1', 'Opcion_2', etc.
    valor_horno: str
    prioridad: int  # Para resolver conflictos entre reglas
    activa: bool
    comentario: str = ""


@dataclass
class ReglaDimensiones:
    """Regla basada en dimensiones de piezas"""
    id_regla: int
    nombre: str
    alto_min: float
    alto_max: float
    largo_min: float
    largo_max: float
    opciones_hornos: List[str]
    activa: bool
    comentario: str = ""


@dataclass
class RestriccionPosicion:
    """Restricción específica para una posición de un cargue"""
    id_cargue: int  # Numero de cargue o 0 para "todos"
    posicion: str  # 'A', 'B', 'C', etc.
    atributo: str  # 'Molde', 'CodTipoPieza', 'ZFER', etc.
    operador: str  # 'EQUALS', 'NOT_EQUALS', 'IN', 'NOT_IN'
    valor: str
    activa: bool
    comentario: str = ""


@dataclass
class PiezaCompleja:
    """Pieza que requiere cargues específicos"""
    id_regla: int
    zfer: str  # Puede ser "*"
    vehiculo: str  # Puede ser "*"
    tipo_pieza: str  # Puede ser "*"
    cargues_permitidos: List[int]
    activa: bool
    especificidad: int  # Calculado: mayor = más específico
    comentario: str = ""


@dataclass
class ParametrosOptimizacion:
    """Parámetros generales del sistema de optimización"""
    meta_set_area: float = 450.0
    prioridad_colortoc: List[str] = field(default_factory=lambda: ['Negro', 'Rojo', 'Amarillo', 'Verde', 'Cian'])
    tolerancia_set_area: float = 0.05
    max_cargues_generados: int = 100
    umbral_horas_quietas: float = 72.0
    activar_priorizacion_horas_quietas: bool = True


# ===========================================================================
# NUEVAS DATACLASSES PARA SISTEMA AVANZADO
# ===========================================================================

@dataclass
class ReglaHorno:
    """Regla avanzada para restricciones de hornos (multicriterio)"""
    tipo_regla: str  # 'COMPOSICION', 'ESPESOR', 'GENERAL'
    parametro_1: str
    operador: str  # 'CONTIENE', 'IGUAL', '-'
    valor: str
    parametro_2: str
    operador2: str
    valor2: str
    hornos_permitidos: List[str]
    prioridad: int
    descripcion: str = ""


@dataclass
class CompatibilidadNivel:
    """Define grupos de niveles compatibles"""
    nivel_base: int
    niveles_permitidos: List[int]
    tipo: str  # 'EXCLUSIVO' o 'MIXTO'
    descripcion: str = ""


@dataclass
class ReglaConvivencia:
    """Define qué valores pueden coexistir en un cargue"""
    caracteristica: str  # 'COMPOSICION', etc.
    valor_1: str
    valor_2: str
    permitido: bool
    descripcion: str = ""


@dataclass
class PreferenciaHornoNivel:
    """Preferencia soft para optimización horno-nivel"""
    horno: str
    niveles_preferidos: List[int]
    peso: int  # Mayor peso = mayor preferencia
    descripcion: str = ""


@dataclass
class ConfigHornoContinuo:
    """Configuración temporal para hornos continuos"""
    horno: str
    tipo: str  # 'CONTINUO'
    carros_por_dia: int
    minutos_entre_carros: int
    hora_inicio: str  # "HH:MM"
    hora_fin: str  # "HH:MM"
    descripcion: str = ""


@dataclass
class RecetaHornoBatch:
    """
    Receta de procesamiento para hornos batch.
    Incluye filtros opcionales para matching avanzado.
    """
    horno: str
    nivel: Union[int, str]  # Puede ser int (3, 5, 7) o identificador custom ('x5', '7_AL_PLUS')
    tiempo_minutos: int
    nombre_receta: str
    
    # NUEVO: Filtros opcionales para matching específico
    filtro_cliente: Optional[str] = None      # Wildcards con *, ej: "*Benteler*"
    filtro_vehiculo: Optional[str] = None     # Wildcards con *, ej: "*BMW X5*"
    filtro_composicion: Optional[str] = None  # 'CON_BORO' o 'SL_PURO'
    
    # NOTA: No tiene capacidad_carros porque solo entra 1 carro a la vez
    
    def aplica_a_cargue(self, cargue_dict: Dict) -> bool:
        """
        Verifica si esta receta aplica al cargue según sus filtros.
        
        Args:
            cargue_dict: Diccionario con información del cargue
            
        Returns:
            True si todos los filtros de la receta coinciden con el cargue
        """
        import re
        
        # Extraer info del cargue
        cliente = str(cargue_dict.get('Cliente', ''))
        vehiculo = str(cargue_dict.get('Vehiculo', ''))
        composicion = str(cargue_dict.get('Composicion', ''))
        
        # Verificar filtro de cliente
        if self.filtro_cliente:
            patron = self.filtro_cliente.replace('*', '.*')
            if not re.search(patron, cliente, re.IGNORECASE):
                return False
        
        # Verificar filtro de vehículo
        if self.filtro_vehiculo:
            patron = self.filtro_vehiculo.replace('*', '.*')
            if not re.search(patron, vehiculo, re.IGNORECASE):
                return False
        
        # Verificar filtro de composición
        if self.filtro_composicion:
            if composicion != self.filtro_composicion:
                return False
        
        return True
    
    def calcular_prioridad(self) -> int:
        """
        Calcula la prioridad de la receta basada en cuántos filtros tiene.
        Más filtros = más específica = mayor prioridad.
        """
        return sum([
            1 if self.filtro_cliente else 0,
            1 if self.filtro_vehiculo else 0,
            1 if self.filtro_composicion else 0
        ])


# ============================================================================
# CLASE PRINCIPAL DE CARGA DE CONFIGURACIÓN
# ============================================================================

class ConfiguracionRestricciones:
    """
    Clase principal para cargar y gestionar todas las restricciones
    desde el archivo Excel de configuración.
    """
    
    def __init__(self, ruta_archivo: str, debug_mode: bool = False):
        """
        Args:
            ruta_archivo: Ruta al archivo Restricciones_Negocio.xlsx
            debug_mode: Si True, imprime información detallada durante la carga
        """
        self.ruta_archivo = Path(ruta_archivo)
        self.debug_mode = debug_mode
        
        # Estructuras de datos para almacenar reglas
        self.reglas_composicion: List[ReglaComposicion] = []
        self.reglas_compatibilidad: List[ReglaCompatibilidad] = []
        self.reglas_cliente: List[ReglaCliente] = []
        self.reglas_dimensiones: List[ReglaDimensiones] = []
        self.restricciones_posicion: List[RestriccionPosicion] = []
        self.piezas_complejas: List[PiezaCompleja] = []
        self.parametros: ParametrosOptimizacion = ParametrosOptimizacion()
        
        # NUEVO: Estructuras para sistema avanzado
        self.reglas_hornos: List[ReglaHorno] = []
        self.compatibilidad_niveles: List[CompatibilidadNivel] = []
        self.reglas_convivencia_lista: List[ReglaConvivencia] = []
        self.preferencias_horno_nivel: List[PreferenciaHornoNivel] = []
        self.config_hornos_continuos: List[ConfigHornoContinuo] = []
        self.recetas_hornos_batch: List[RecetaHornoBatch] = []
        
        # Validaciones
        self.errores: List[str] = []
        self.advertencias: List[str] = []
    
    def cargar(self) -> bool:
        """
        Carga todas las configuraciones desde el archivo Excel.
        
        Returns:
            True si la carga fue exitosa, False si hubo errores críticos
        """
        if not self.ruta_archivo.exists():
            self.errores.append(f"❌ Archivo no encontrado: {self.ruta_archivo}")
            return False
        
        if self.debug_mode:
            print(f"\n{'='*70}")
            print(f"CARGANDO CONFIGURACIÓN DE RESTRICCIONES")
            print(f"{'='*70}")
            print(f"Archivo: {self.ruta_archivo}")
        
        try:
            # Cargar archivo Excel
            xls = pd.ExcelFile(self.ruta_archivo)
            
            # Cargar cada hoja (sistema anterior)
            self._cargar_composicion(xls)
            self._cargar_compatibilidad(xls)
            self._cargar_clientes(xls)
            self._cargar_dimensiones(xls)
            self._cargar_piezas_complejas(xls)
            self._cargar_parametros(xls)
            
            # NUEVO: Cargar hojas del sistema avanzado
            self._cargar_reglas_hornos(xls)
            self._cargar_compatibilidad_niveles(xls)
            self._cargar_reglas_convivencia(xls)
            self._cargar_preferencias_horno_nivel(xls)
            self._cargar_config_hornos_continuos(xls)
            self._cargar_recetas_hornos_batch(xls)
            
            # Mostrar resumen
            if self.debug_mode:
                self._imprimir_resumen()
            
            # Verificar errores
            if self.errores:
                print(f"\n❌ ERRORES ENCONTRADOS ({len(self.errores)}):")
                for error in self.errores:
                    print(f"   {error}")
                return False
            
            if self.advertencias and self.debug_mode:
                print(f"\n⚠️  ADVERTENCIAS ({len(self.advertencias)}):")
                for adv in self.advertencias:
                    print(f"   {adv}")
            
            return True
            
        except Exception as e:
            self.errores.append(f"❌ Error al cargar archivo: {str(e)}")
            if self.debug_mode:
                import traceback
                print(traceback.format_exc())
            return False
    
    def _cargar_composicion(self, xls: pd.ExcelFile):
        """Carga reglas de composición (hoja Globales_Composicion)"""
        try:
            df = pd.read_excel(xls, sheet_name='Globales_Composicion')
            
            for idx, row in df.iterrows():
                if not row['Activa']:
                    continue
                
                # Parsear lista de hornos
                hornos_str = str(row['Hornos_Permitidos']).strip()
                hornos = [h.strip() for h in hornos_str.split(',') if h.strip()]
                
                # Validar hornos
                hornos_validos = {'h1', 'h2', 'h9', 'h10', 's1', 's2', 's3'}
                for horno in hornos:
                    if horno not in hornos_validos:
                        self.errores.append(
                            f"Hoja 'Globales_Composicion', Fila {idx+2}: "
                            f"Horno '{horno}' no reconocido. Válidos: {hornos_validos}"
                        )
                
                regla = ReglaComposicion(
                    id_regla=int(row['ID_Regla']),
                    nombre=str(row['Nombre_Regla']),
                    tipo_composicion=str(row['Tipo_Composicion']),
                    hornos_permitidos=hornos,
                    activa=bool(row['Activa']),
                    comentario=str(row.get('Comentario', ''))
                )
                self.reglas_composicion.append(regla)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.reglas_composicion)} reglas de composición")
                
        except ValueError as e:
            # Hoja no encontrada - no es error, es opcional
            if self.debug_mode:
                print(f"⚠️  Hoja 'Globales_Composicion' no encontrada (opcional)")
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Globales_Composicion': Falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Globales_Composicion': {str(e)}")
    
    def _cargar_compatibilidad(self, xls: pd.ExcelFile):
        """Carga reglas de compatibilidad (hoja Globales_Compatibilidad)"""
        try:
            df = pd.read_excel(xls, sheet_name='Globales_Compatibilidad')
            
            for idx, row in df.iterrows():
                if not row['Activa']:
                    continue
                
                regla = ReglaCompatibilidad(
                    id_regla=int(row['ID_Regla']),
                    nombre=str(row['Nombre_Regla']),
                    tipo_1=str(row['Tipo_1']),
                    tipo_2=str(row['Tipo_2']),
                    compatible=bool(row['Compatible']),
                    activa=bool(row['Activa']),
                    comentario=str(row.get('Comentario', ''))
                )
                self.reglas_compatibilidad.append(regla)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.reglas_compatibilidad)} reglas de compatibilidad")
                
        except ValueError as e:
            if self.debug_mode:
                print(f"⚠️  Hoja 'Globales_Compatibilidad' no encontrada (opcional)")
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Globales_Compatibilidad': Falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Globales_Compatibilidad': {str(e)}")
    
    def _cargar_clientes(self, xls: pd.ExcelFile):
        """Carga reglas específicas de clientes (hoja Especificas_Cliente)"""
        try:
            df = pd.read_excel(xls, sheet_name='Especificas_Cliente')
            
            for idx, row in df.iterrows():
                if not row['Activa']:
                    continue
                
                regla = ReglaCliente(
                    id_regla=int(row['ID_Regla']),
                    cliente=str(row['Cliente']).strip(),
                    condicion_tipo_pieza=str(row['Condicion_Tipo_Pieza']),
                    opcion_horno=str(row['Opcion_Horno']),
                    valor_horno=str(row['Valor_Horno']),
                    prioridad=int(row['Prioridad']),
                    activa=bool(row['Activa']),
                    comentario=str(row.get('Comentario', ''))
                )
                self.reglas_cliente.append(regla)
            
            # Ordenar por prioridad
            self.reglas_cliente.sort(key=lambda x: x.prioridad)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.reglas_cliente)} reglas de clientes")
                
        except ValueError as e:
            if self.debug_mode:
                print(f"⚠️  Hoja 'Especificas_Cliente' no encontrada (opcional)")
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Especificas_Cliente': Falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Especificas_Cliente': {str(e)}")
    
    def _cargar_dimensiones(self, xls: pd.ExcelFile):
        """Carga reglas basadas en dimensiones (hoja Especificas_Dimensiones)"""
        try:
            df = pd.read_excel(xls, sheet_name='Especificas_Dimensiones')
            
            for idx, row in df.iterrows():
                if not row['Activa']:
                    continue
                
                # Parsear lista de hornos
                hornos_str = str(row['Opciones_Hornos']).strip()
                hornos = [h.strip() for h in hornos_str.split(',') if h.strip()]
                
                regla = ReglaDimensiones(
                    id_regla=int(row['ID_Regla']),
                    nombre=str(row['Nombre_Regla']),
                    alto_min=float(row['Alto_Min']),
                    alto_max=float(row['Alto_Max']),
                    largo_min=float(row['Largo_Min']),
                    largo_max=float(row['Largo_Max']),
                    opciones_hornos=hornos,
                    activa=bool(row['Activa']),
                    comentario=str(row.get('Comentario', ''))
                )
                self.reglas_dimensiones.append(regla)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.reglas_dimensiones)} reglas de dimensiones")
                
        except ValueError as e:
            if self.debug_mode:
                print(f"⚠️  Hoja 'Especificas_Dimensiones' no encontrada (opcional)")
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Especificas_Dimensiones': Falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Especificas_Dimensiones': {str(e)}")
    
    def _cargar_piezas_complejas(self, xls: pd.ExcelFile):
        """Carga catálogo de piezas complejas (hoja Catalogo_Piezas_Complejas)"""
        try:
            df = pd.read_excel(xls, sheet_name='Catalogo_Piezas_Complejas')
            
            for idx, row in df.iterrows():
                if not row['Activa']:
                    continue
                
                # Parsear lista de cargues permitidos
                cargues_str = str(row['Cargues_Permitidos']).strip()
                cargues = [int(c.strip()) for c in cargues_str.split(',') if c.strip()]
                
                # Calcular especificidad
                especificidad = 0
                if str(row['ZFER']) != '*':
                    especificidad += 100
                if str(row['Vehiculo']) != '*':
                    especificidad += 10
                if str(row['TipoPieza']) != '*':
                    especificidad += 1
                
                pieza = PiezaCompleja(
                    id_regla=int(row['ID_Regla']),
                    zfer=str(row['ZFER']),
                    vehiculo=str(row['Vehiculo']),
                    tipo_pieza=str(row['TipoPieza']),
                    cargues_permitidos=cargues,
                    activa=bool(row['Activa']),
                    especificidad=especificidad,
                    comentario=str(row.get('Comentario', ''))
                )
                self.piezas_complejas.append(pieza)
            
            # Ordenar por especificidad (más específicas primero)
            self.piezas_complejas.sort(key=lambda x: (-x.especificidad, -x.id_regla))
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.piezas_complejas)} piezas complejas")
                
        except ValueError as e:
            if self.debug_mode:
                print(f"⚠️  Hoja 'Catalogo_Piezas_Complejas' no encontrada (opcional)")
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Catalogo_Piezas_Complejas': Falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en'Catalogo_Piezas_Complejas': {str(e)}")
    
    def _cargar_parametros(self, xls: pd.ExcelFile):
        """Carga parámetros de optimización (hoja Parametros_Optimizacion)"""
        try:
            df = pd.read_excel(xls, sheet_name='Parametros_Optimizacion')
            
            # Convertir a diccionario para fácil acceso
            params_dict = {}
            for _, row in df.iterrows():
                nombre_param = row['Parametro']
                valor = row['Valor']
                tipo = row['Tipo']
                
                # Convertir según el tipo
                if tipo == 'float':
                    params_dict[nombre_param] = float(valor)
                elif tipo == 'int':
                    params_dict[nombre_param] = int(valor)
                elif tipo == 'boolean':
                    params_dict[nombre_param] = str(valor).upper() == 'TRUE'
                elif tipo == 'string':
                    if ',' in str(valor):
                        params_dict[nombre_param] = [v.strip() for v in str(valor).split(',')]
                    else:
                        params_dict[nombre_param] = str(valor)
            
            # Crear objeto ParametrosOptimizacion
            self.parametros = ParametrosOptimizacion(
                meta_set_area=params_dict.get('Meta_SetArea', 450.0),
                prioridad_colortoc=params_dict.get('Prioridad_ColorTOC', ['Negro', 'Rojo', 'Amarillo', 'Verde', 'Cian']),
                tolerancia_set_area=params_dict.get('Tolerancia_SetArea', 0.05),
                max_cargues_generados=params_dict.get('Max_Cargues_Generados', 100),
                umbral_horas_quietas=params_dict.get('Umbral_HorasQuietas', 72.0),
                activar_priorizacion_horas_quietas=params_dict.get('Activar_Priorizacion_HorasQuietas', True)
            )
            
            if self.debug_mode:
                print(f"✓ Parámetros de optimización cargados")
                
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Parametros_Optimizacion': Falta columna {e}. Usando valores por defecto.")
        except Exception as e:
            self.advertencias.append(f"Error en 'Parametros_Optimizacion': {str(e)}. Usando valores por defecto.")
    
    def _imprimir_resumen(self):
        """Imprime un resumen de las configuraciones cargadas"""
        print(f"\n{'='*70}")
        print(f"RESUMEN DE CONFIGURACIÓN CARGADA")
        print(f"{'='*70}")
        if self.reglas_composicion: print(f"  📋 Reglas de Composición (Legacy): {len(self.reglas_composicion)}")
        if self.reglas_compatibilidad: print(f"  🔄 Reglas de Compatibilidad (Legacy): {len(self.reglas_compatibilidad)}")
        if self.reglas_cliente: print(f"  👥 Reglas de Clientes: {len(self.reglas_cliente)}")
        if self.piezas_complejas: print(f"  ⚙️  Piezas Complejas: {len(self.piezas_complejas)}")
        
        # Nuevas reglas
        print(f"  🔥 Reglas de Hornos (Avanzadas): {len(self.reglas_hornos)}")
        print(f"  🤝 Reglas de Convivencia: {len(self.reglas_convivencia_lista)}")
        
        print(f"  🎯 Umbral HorasQuietas: {self.parametros.umbral_horas_quietas}h")
        print(f"  🔄 Priorización Dinámica: {'✓ Activada' if self.parametros.activar_priorizacion_horas_quietas else '✗ Desactivada'}")
        print(f"{'='*70}\n")
    
    def obtener_cargues_para_pieza(self, pieza) -> Optional[List[int]]:
        """
        Retorna lista de IDs de cargue permitidos para una pieza compleja.
        
        Args:
            pieza: Objeto Pieza con atributos zfer, vehiculo (opcional), tipo_pieza
            
        Returns:
            Lista de IDs de cargue permitidos, o None si no es pieza compleja
        """
        zfer = str(pieza.zfer).strip()
        vehiculo = str(getattr(pieza, 'vehiculo', '')).strip()
        tipo_pieza = str(getattr(pieza, 'tipo_pieza', '')).strip()
        
        for regla in self.piezas_complejas:
            # Verificar coincidencias
            zfer_match = (regla.zfer == '*' or regla.zfer == zfer)
            vehiculo_match = (regla.vehiculo == '*' or regla.vehiculo == vehiculo)
            tipo_match = (regla.tipo_pieza == '*' or regla.tipo_pieza == tipo_pieza)
            
            if zfer_match and vehiculo_match and tipo_match:
                # Encontramos la regla más específica que aplica
                if self.debug_mode:
                    print(f"  🔍 Pieza {getattr(pieza, 'id_pieza', '?')} → Regla {regla.id_regla}: Cargues {regla.cargues_permitidos}")
                return regla.cargues_permitidos
        
        return None  # No es pieza compleja
    
    # ========================================================================
    # NUEVOS MÉTODOS PARA CARGAR SISTEMA AVANZADO
    # ========================================================================
    
    def _cargar_reglas_hornos(self, xls:pd.ExcelFile):
        """Carga reglas avanzadas de hornos (hoja Reglas_Hornos)"""
        try:
            df = pd.read_excel(xls, sheet_name='Reglas_Hornos')
            
            for idx, row in df.iterrows():
                # Parsear hornos permitidos
                hornos_str = str(row['Hornos_Permitidos']).strip()
                if hornos_str.upper() == 'TODOS':
                    hornos = ['h1', 'h2', 'h9', 'h10', 's1', 's2', 's3']
                else:
                    hornos = [h.strip() for h in hornos_str.split(',') if h.strip()]
                
                # Manejar alias de columnas (ESPESORES -> Parametro_2)
                param2 = str(row.get('Parametro_2', ''))
                if pd.isna(row.get('Parametro_2')) and 'ESPESORES' in row:
                     param2 = str(row['ESPESORES'])
                
                # Si ambos están vacíos/NaN, asignar string vacío
                if pd.isna(param2) or param2 == 'nan':
                    param2 = ""

                regla = ReglaHorno(
                    tipo_regla=str(row['Tipo_Regla']),
                    parametro_1=str(row['Parametro_1']),
                    operador=str(row['Operador']),
                    valor=str(row['Valor']),
                    parametro_2=param2,
                    operador2=str(row.get('Operador2', '') or ''),
                    valor2=str(row.get('Valor2', '') or ''),
                    hornos_permitidos=hornos,
                    prioridad=int(row['Prioridad']),
                    descripcion=str(row.get('Descripcion', ''))
                )
                self.reglas_hornos.append(regla)
            
            # Ordenar por prioridad
            self.reglas_hornos.sort(key=lambda x: x.prioridad)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.reglas_hornos)} reglas de hornos")
                
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Reglas_Hornos' no encontrada o falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Reglas_Hornos': {str(e)}")
    
    def _cargar_compatibilidad_niveles(self, xls: pd.ExcelFile):
        """Carga matriz de compatibilidad de niveles (hoja Compatibilidad_Niveles)"""
        try:
            df = pd.read_excel(xls, sheet_name='Compatibilidad_Niveles')
            
            for idx, row in df.iterrows():
                # Parsear niveles permitidos
                niveles_str = str(row['Niveles_Permitidos']).strip()
                niveles = [int(n.strip()) for n in niveles_str.split(',') if n.strip()]
                
                compat = CompatibilidadNivel(
                    nivel_base=int(row['Nivel_Base']),
                    niveles_permitidos=niveles,
                    tipo=str(row['Tipo']),
                    descripcion=str(row.get('Descripcion', ''))
                )
                self.compatibilidad_niveles.append(compat)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.compatibilidad_niveles)} reglas de niveles")
                
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Compatibilidad_Niveles' no encontrada o falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Compatibilidad_Niveles': {str(e)}")
    
    def _cargar_reglas_convivencia(self, xls: pd.ExcelFile):
        """Carga reglas de convivencia (hoja Reglas_Convivencia)"""
        try:
            df = pd.read_excel(xls, sheet_name='Reglas_Convivencia')
            
            for idx, row in df.iterrows():
                regla = ReglaConvivencia(
                    caracteristica=str(row['Caracteristica']),
                    valor_1=str(row['Valor_1']),
                    valor_2=str(row['Valor_2']),
                    permitido=bool(row['Permitido']),
                    descripcion=str(row.get('Descripcion', ''))
                )
                self.reglas_convivencia_lista.append(regla)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.reglas_convivencia_lista)} reglas de convivencia")
                
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Reglas_Convivencia' no encontrada o falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Reglas_Convivencia': {str(e)}")
    
    def _cargar_preferencias_horno_nivel(self, xls: pd.ExcelFile):
        """Carga preferencias horno-nivel (hoja Preferencias_Horno_Nivel)"""
        try:
            df = pd.read_excel(xls, sheet_name='Preferencias_Horno_Nivel')
            
            for idx, row in df.iterrows():
                # Parsear niveles preferidos
                niveles_str = str(row['Niveles_Preferidos']).strip()
                niveles = [int(n.strip()) for n in niveles_str.split(',') if n.strip()]
                
                pref = PreferenciaHornoNivel(
                    horno=str(row['Horno']),
                    niveles_preferidos=niveles,
                    peso=int(row['Peso']),
                    descripcion=str(row.get('Descripcion', ''))
                )
                self.preferencias_horno_nivel.append(pref)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.preferencias_horno_nivel)} preferencias horno-nivel")
                
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Preferencias_Horno_Nivel' no encontrada o falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Preferencias_Horno_Nivel': {str(e)}")
    
    def _cargar_config_hornos_continuos(self, xls: pd.ExcelFile):
        """Carga configuración de hornos continuos (hoja Config_Hornos_Continuos)"""
        try:
            df = pd.read_excel(xls, sheet_name='Config_Hornos_Continuos')
            
            for idx, row in df.iterrows():
                config = ConfigHornoContinuo(
                    horno=str(row['Horno']),
                    tipo=str(row['Tipo']),
                    carros_por_dia=int(row['Carros_Por_Dia']),
                    minutos_entre_carros=int(row['Minutos_Entre_Carros']),
                    hora_inicio=str(row['Hora_Inicio']),
                    hora_fin=str(row['Hora_Fin']),
                    descripcion=str(row.get('Descripcion', ''))
                )
                self.config_hornos_continuos.append(config)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.config_hornos_continuos)} configs de hornos continuos")
                
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Config_Hornos_Continuos' no encontrada o falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Config_Hornos_Continuos': {str(e)}")
    
    def _cargar_recetas_hornos_batch(self, xls: pd.ExcelFile):
        """Carga recetas de hornos batch (hoja Recetas_Hornos_Batch)"""
        try:
            df = pd.read_excel(xls, sheet_name='Recetas_Hornos_Batch')
            
            for idx, row in df.iterrows():
                # Parsear nivel (puede ser int o string como 'x5', '7_AL_PLUS')
                nivel_raw = row['Nivel']
                if pd.notna(nivel_raw):
                    # Intentar convertir a int si es posible, sino dejar como string
                    try:
                        nivel = int(nivel_raw)
                    except (ValueError, TypeError):
                        nivel = str(nivel_raw).strip()
                else:
                    continue  # Skip si no hay nivel
                
                # Parsear filtros opcionales
                filtro_cliente = row.get('Filtro_Cliente', None)
                if pd.isna(filtro_cliente) or filtro_cliente == '':
                    filtro_cliente = None
                else:
                    filtro_cliente = str(filtro_cliente).strip()
                
                filtro_vehiculo = row.get('Filtro_Vehiculo', None)
                if pd.isna(filtro_vehiculo) or filtro_vehiculo == '':
                    filtro_vehiculo = None
                else:
                    filtro_vehiculo = str(filtro_vehiculo).strip()
                
                filtro_composicion = row.get('Filtro_Composicion', None)
                if pd.isna(filtro_composicion) or filtro_composicion == '':
                    filtro_composicion = None
                else:
                    filtro_composicion = str(filtro_composicion).strip()
                
                receta = RecetaHornoBatch(
                    horno=str(row['Horno']).lower().strip(),
                    nivel=nivel,
                    tiempo_minutos=int(row['Tiempo_Minutos']),
                    nombre_receta=str(row['Nombre_Receta']),
                    filtro_cliente=filtro_cliente,
                    filtro_vehiculo=filtro_vehiculo,
                    filtro_composicion=filtro_composicion
                )
                self.recetas_hornos_batch.append(receta)
            
            if self.debug_mode:
                print(f"✓ Cargadas {len(self.recetas_hornos_batch)} recetas de hornos batch")
                # Mostrar recetas con filtros
                recetas_con_filtros = [r for r in self.recetas_hornos_batch if r.filtro_cliente or r.filtro_vehiculo or r.filtro_composicion]
                if recetas_con_filtros:
                    print(f"  → {len(recetas_con_filtros)} recetas con filtros específicos")
                
        except KeyError as e:
            self.advertencias.append(f"Hoja 'Recetas_Hornos_Batch' no encontrada o falta columna {e}")
        except Exception as e:
            self.advertencias.append(f"Error en 'Recetas_Hornos_Batch': {str(e)}")
