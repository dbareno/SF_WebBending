# motor/constraint_validator.py
"""
Módulo para validar restricciones de negocio sobre piezas y cargues.
Utiliza las configuraciones cargadas desde config_loader.
"""

from typing import Optional, List
try:
    # Contexto web (backend.smart_buffer.motor.*)
    from backend.smart_buffer.motor.config_loader import ConfiguracionRestricciones
except ImportError:
    # Contexto standalone (ejecución directa de motor/)
    from motor.config_loader import ConfiguracionRestricciones


class ValidadorRestricciones:
    """
    Clase para validar si las piezas y cargues cumplen con las restricciones configuradas.
    """
    
    def __init__(self, config: ConfiguracionRestricciones, debug_mode: bool = False):
        """
        Args:
            config: Configuración de restricciones cargada
            debug_mode: Si True, imprime información de validación
        """
        self.config = config
        self.debug_mode = debug_mode
    
    def validar_horno_para_composicion(self, tipo_composicion: str, horno_codigo: str) -> bool:
        """
        Valida si un horno puede procesar un tipo de composición (ej: BORO).
        
        Args:
            tipo_composicion: 'CON_BORO', 'SL_PURO', o None
            horno_codigo: Código del horno (ej: 's1', 'h2')
            
        Returns:
            True si el horno es válido para esa composición
        """
        if tipo_composicion is None or tipo_composicion == 'SL_PURO':
            # Sin restricciones especiales
            return True
        
        # Buscar regla para este tipo de composición
        for regla in self.config.reglas_composicion:
            if regla.tipo_composicion == tipo_composicion:
                permitido = horno_codigo in regla.hornos_permitidos
                
                if self.debug_mode and not permitido:
                    print(f"   ❌ Horno '{horno_codigo}' NO permitido para {tipo_composicion}")
                    print(f"      Hornos válidos: {regla.hornos_permitidos}")
                
                return permitido
        
        # Si no hay regla específica, permitir
        return True
    
    def validar_compatibilidad_composicion(self, tipo_comp_1: str, tipo_comp_2: str) -> bool:
        """
        Valida si dos tipos de composición son compatibles en el mismo cargue.
        
        Args:
            tipo_comp_1: Tipo de composición de la primera pieza
            tipo_comp_2: Tipo de composición de la segunda pieza
            
        Returns:
            True si son compatibles
        """
        if tipo_comp_1 is None or tipo_comp_2 is None:
            return True
        
        if tipo_comp_1 == tipo_comp_2:
            return True  # Misma composición siempre es compatible
        
        # Buscar regla de compatibilidad
        for regla in self.config.reglas_compatibilidad:
            if (regla.tipo_1 == tipo_comp_1 and regla.tipo_2 == tipo_comp_2) or \
               (regla.tipo_1 == tipo_comp_2 and regla.tipo_2 == tipo_comp_1):
                
                if self.debug_mode and not regla.compatible:
                    print(f"   ❌ Incompatible: {tipo_comp_1} vs {tipo_comp_2}")
                    print(f"      Regla: {regla.nombre}")
                
                return regla.compatible
        
        # Si no hay regla, asumir incompatible por seguridad
        if self.debug_mode:
            print(f"   ⚠️  Sin regla para: {tipo_comp_1} vs {tipo_comp_2}. Asumiendo incompatible.")
        return False
    
    def validar_compatibilidad_nivel(self, nivel_1: int, nivel_2: int) -> bool:
        """
        Valida si dos niveles son compatibles en el mismo cargue.
        
        Args:
            nivel_1: Nivel AGP de la primera pieza
            nivel_2: Nivel AGP de la segunda pieza
            
        Returns:
            True si son compatibles
        """
        if nivel_1 == nivel_2:
            return True  # Mismo nivel siempre compatible
        
        # Buscar regla de compatibilidad de niveles
        tipo_1 = f"Nivel_{nivel_1}"
        tipo_2 = f"Nivel_{nivel_2}"
        
        for regla in self.config.reglas_compatibilidad:
            if (regla.tipo_1 == tipo_1 and regla.tipo_2 == tipo_2) or \
               (regla.tipo_1 == tipo_2 and regla.tipo_2 == tipo_1):
                
                if self.debug_mode and not regla.compatible:
                    print(f"   ❌ Niveles incompatibles: {nivel_1} vs {nivel_2}")
                
                return regla.compatible
        
        # Sin regla específica: niveles diferentes son incompatibles por defecto
        return False
    
    def obtener_horno_para_cliente(self, cliente: str, tipo_pieza: str, opcion_col: str) -> Optional[str]:
        """
        Obtiene el horno recomendado para un cliente específico.
        
        Args:
            cliente: Nombre del cliente
            tipo_pieza: Tipo de pieza ('WINDSHIELD', 'Lat', etc.)
            opcion_col: Columna de opción ('Opcion_1', 'Opcion_2', etc.)
            
        Returns:
            Código del horno recomendado, o None si no hay regla
        """
        for regla in self.config.reglas_cliente:
            # Verificar coincidencia de cliente
            cliente_match = (regla.cliente == '*' or regla.cliente in cliente)
            
            # Verificar coincidencia de tipo de pieza
            tipo_match = (regla.condicion_tipo_pieza == '*' or 
                         regla.condicion_tipo_pieza in tipo_pieza)
            
            # Verificar columna de opción
            opcion_match = (regla.opcion_horno == opcion_col)
            
            if cliente_match and tipo_match and opcion_match:
                if self.debug_mode:
                    print(f"   ✓ Regla cliente aplicada: {regla.cliente} → {regla.valor_horno}")
                return regla.valor_horno
        
        return None
    
    def obtener_hornos_por_dimensiones(self, alto: float, largo: float) -> Optional[List[str]]:
        """
        Obtiene hornos recomendados basados en dimensiones de la pieza.
        
        Args:
            alto: Altura de la pieza en mm
            largo: Largo de la pieza en mm
            
        Returns:
            Lista de códigos de hornos recomendados, o None si no aplica
        """
        for regla in self.config.reglas_dimensiones:
            # Verificar si la pieza cae en este rango dimensional
            alto_match = regla.alto_min <= alto <= regla.alto_max
            largo_match = regla.largo_min <= largo <= regla.largo_max
            
            if alto_match and largo_match:
                if self.debug_mode:
                    print(f"   ✓ Regla dimensional aplicada: {regla.nombre} → {regla.opciones_hornos}")
                return regla.opciones_hornos
        
        return None
    
    def validar_cargue_para_pieza(self, pieza, id_cargue: int) -> bool:
        """
        Valida si un cargue es válido para una pieza (especialmente para piezas complejas).
        
        Args:
            pieza: Objeto Pieza con atributos relevantes
            id_cargue: ID del cargue a validar
            
        Returns:
            True si el cargue es permitido, False si no
        """
        # Verificar si la pieza es compleja
        cargues_permitidos = self.config.obtener_cargues_para_pieza(pieza)
        
        if cargues_permitidos is not None:
            # Es pieza compleja: verificar que el cargue esté en la lista
            if id_cargue not in cargues_permitidos:
                if self.debug_mode:
                    print(f"   ❌ Pieza {getattr(pieza, 'id_pieza', '?')} (COMPLEJA): "
                          f"Rechazada de cargue {id_cargue}")
                    print(f"      Razón: Solo permitida en cargues {cargues_permitidos}")
                return False
            else:
                if self.debug_mode:
                    print(f"   ✓ Pieza compleja validada para cargue {id_cargue}")
        
        # Si llegamos aquí, el cargue es válido (o la pieza no es compleja)
        return True
    
    def validar_restriccion_posicion(self, pieza, id_cargue: int, posicion: str, 
                                     restricciones_posicion: List) -> bool:
        """
        Valida restricciones específicas de posición (desde BD_Cargues.xlsx).
        
        Args:
            pieza: Objeto Pieza
            id_cargue: ID del cargue
            posicion: Posición en el cargue ('A', 'B', 'C', etc.)
            restricciones_posicion: Lista de RestriccionPosicion cargadas del archivo
            
        Returns:
            True si la pieza cumple las restricciones de posición
        """
        for restriccion in restricciones_posicion:
            # Verificar si aplica a este cargue y posición
            aplica_cargue = (restriccion.id_cargue == 0 or  # Comodín "todos"
                            restriccion.id_cargue == id_cargue)
            aplica_posicion = (restriccion.posicion == posicion)
            
            if not (aplica_cargue and aplica_posicion):
                continue
            
            # Obtener valor del atributo de la pieza
            valor_pieza = str(getattr(pieza, restriccion.atributo, '')).strip()
            valor_restriccion = restriccion.valor.strip()
            
            # Aplicar operador
            cumple = False
            if restriccion.operador == 'EQUALS':
                cumple = (valor_pieza == valor_restriccion)
            elif restriccion.operador == 'NOT_EQUALS':
                cumple = (valor_pieza != valor_restriccion)
            elif restriccion.operador == 'IN':
                valores = [v.strip() for v in valor_restriccion.split(',')]
                cumple = (valor_pieza in valores)
            elif restriccion.operador == 'NOT_IN':
                valores = [v.strip() for v in valor_restriccion.split(',')]
                cumple = (valor_pieza not in valores)
            
            if not cumple:
                if self.debug_mode:
                    print(f"   ❌ Restricción de posición: Cargue {id_cargue}, Pos {posicion}")
                    print(f"      {restriccion.atributo} {restriccion.operador} {valor_restriccion}")
                    print(f"      Valor pieza: {valor_pieza}")
                return False
        
        return True
    # =========================================================================
    # LÓGICA DE VALIDACIÓN AVANZADA (NUEVO SISTEMA)
    # =========================================================================

    def _evaluar_condicion(self, valor_real, operador, valor_referencia) -> bool:
        """Ayudante para evaluar condiciones genéricas"""
        valor_real = str(valor_real).strip().upper()
        valor_referencia = str(valor_referencia).strip().upper()
        
        if operador == 'IGUAL':
            return valor_real == valor_referencia
        elif operador == 'DIFERENTE':
            return valor_real != valor_referencia
        elif operador == 'CONTIENE':
            return valor_referencia in valor_real
        elif operador == 'NO_CONTIENE':
            return valor_referencia not in valor_real
        elif operador == 'MAYOR':
            try: return float(valor_real) > float(valor_referencia)
            except: return False
        elif operador == 'MENOR':
            try: return float(valor_real) < float(valor_referencia)
            except: return False
        return False

    def validar_convivencia(self, caracteristica: str, valor_1: str, valor_2: str) -> bool:
        """
        Valida si dos valores pueden convivir en un mismo cargue según Reglas_Convivencia.
        Ej: COMPOSICION: SL_PURO vs CON_BORO -> False
        """
        # Si son iguales, por defecto conviven (a menos que haya regla específica que diga NO)
        if valor_1 == valor_2:
            return True # Asumimos convivencia intra-grupo por defecto

        for regla in self.config.reglas_convivencia_lista:
            if regla.caracteristica != caracteristica:
                continue
            
            # Chequear bidireccionalidad
            v1_match = (regla.valor_1 == valor_1 and regla.valor_2 == valor_2)
            v2_match = (regla.valor_1 == valor_2 and regla.valor_2 == valor_1)
            
            if v1_match or v2_match:
                if not regla.permitido and self.debug_mode:
                    print(f"   ❌ Convivencia fallida ({caracteristica}): {valor_1} vs {valor_2}")
                return regla.permitido
        
        return True # Si no hay regla explícita, permitimos

    def validar_reglas_hornos(self, pieza, horno_candidato: str) -> bool:
        """
        Valida si un horno es permitido para una pieza según Reglas_Hornos.
        Retorna True si el horno es válido.
        """
        # Iterar reglas por prioridad (ya ordenadas en loader)
        for regla in self.config.reglas_hornos:
            # 1. Evaluar Parametro 1
            val_p1 = getattr(pieza, regla.parametro_1.lower(), None)
            # Mapeos especiales de atributos
            if regla.parametro_1 == 'CodTipoPieza': val_p1 = pieza.tipo_pieza_cod
            if regla.parametro_1 == 'COMPOSICION': val_p1 = pieza.obtener_tipo_composicion()
            
            if not self._evaluar_condicion(val_p1, regla.operador, regla.valor):
                continue # La regla no aplica a esta pieza

            # 2. Evaluar Parametro 2 (Opcional)
            if regla.parametro_2 and regla.operador2 and regla.valor2:
                val_p2 = getattr(pieza, regla.parametro_2.lower(), None)
                # Mapeos especiales
                if regla.parametro_2 == 'ESPESORES': val_p2 = pieza.espesores
                if regla.parametro_2 == 'POSICIONES_CONCAT': val_p2 = pieza.posiciones_vidrio
                
                if not self._evaluar_condicion(val_p2, regla.operador2, regla.valor2):
                    continue # La regla no aplica

            # Si llegamos aquí, la regla APLICA a esta pieza.
            # Verificamos si el horno candidato está en los permitidos.
            if horno_candidato not in regla.hornos_permitidos:
                if self.debug_mode:
                   print(f"   ❌ Regla Horno rechaza {horno_candidato} para pieza {pieza.id_pieza}")
                   print(f"      Regla: {regla.descripcion} -> Solo {regla.hornos_permitidos}")
                return False
            
            # Si la regla aplica y el horno está permitido, ¿paramos o seguimos buscando restricciones?
            # En sistemas restrictivos, si una regla dice "Solo X, Y", y estamos en X, es válido.
            # PERO, ¿hay otra regla más prioritaria que diga "Solo Z"?
            # Las reglas están ordenadas por prioridad (menor número = mayor prioridad en Excel? O al revés?)
            # En config_loader: self.reglas_hornos.sort(key=lambda x: x.prioridad).
            # Asumimos que prioridad 1 es más importante que prioridad 10.
            # Si encontramos una regla que aplica, esa regla dita los hornos permitidos.
            # Si el horno está en la lista, BIEN. Si no, MAL.
            return True 
            
        return True # Si ninguna regla aplica, el horno es válido por defecto
