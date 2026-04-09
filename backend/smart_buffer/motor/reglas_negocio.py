from abc import ABC, abstractmethod
from typing import Tuple, Optional, Any
import pandas as pd

def parsear_codigo_pieza(pieza: Any) -> str:
    """Normaliza el código de pieza quitando ceros a la izquierda (excepto si es solo '0')."""
    try:
        # Convierte '09' -> 9 -> '9'. '0' -> 0 -> '0'. Y captura strings con letras a pelo.
        return str(int(float(str(pieza.tipo_pieza_cod).strip())))
    except (ValueError, TypeError):
        return str(pieza.tipo_pieza_cod).strip()

def obtener_familia_espesor(pieza: Any) -> str:
    """
    Retorna la familia según los espesores del cristal:
    - 'FAMILIA_10': Solo 10mm (y otros posibles, pero NO 12mm)
    - 'FAMILIA_12_ONLY': Solo 12mm (y otros posibles, pero NO 10mm)
    - 'FAMILIA_MIX': Ambos (10mm y 12mm simultaneamente)
    - 'OTRO': Ni 10 ni 12.
    """
    if getattr(pieza, "espesores", None) and pd.notna(pieza.espesores):
        lista_espesores = [e.strip() for e in str(pieza.espesores).split(",")]
        tiene_10 = any(e.startswith("10") and e in ("10", "10.0", "10,0") for e in lista_espesores)
        tiene_12 = any(e.startswith("12") and e in ("12", "12.0", "12,0") for e in lista_espesores)
        
        if tiene_10 and tiene_12:
            return "FAMILIA_MIX"
        elif tiene_12:
            return "FAMILIA_12_ONLY"
        elif tiene_10:
            return "FAMILIA_10"
            
    return "OTRO"

class ReglaNegocio(ABC):
    """Clase base para todas las reglas de negocio de cargues."""
    
    @property
    @abstractmethod
    def nombre(self) -> str:
        """Nombre descriptivo de la regla."""
        pass

    @abstractmethod
    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        """Determina si esta regla debe ejecutarse para la pieza dada."""
        pass

    @abstractmethod
    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        """
        Evalúa si la pieza cumple la regla para el cargue y posición actuales.
        Retorna (True, None) si cumple o no aplica.
        Retorna (False, "Motivo") si la regla rechaza la pieza.
        """
        pass


class ReglaEstrictaBMWX5(ReglaNegocio):
    """Regla específica para BMW X5 con el cliente Benteler."""
    
    @property
    def nombre(self) -> str:
        return "Regla Estricta BMW X5 Cajas"

    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        if pieza.vehiculo and "BMW X5" in str(pieza.vehiculo).upper():
            if pieza.cliente and "BENTELER DE MEXICO SA DE CV" in str(pieza.cliente).upper():
                return True
        return False

    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        es_pbs = "WINDSHIELD" in pieza.tipo_pieza_completo.upper() or "PANORAMICO" in pieza.tipo_pieza_completo.upper()
        
        # Regla 6a: PBS (Windshield)
        if es_pbs:
            if cargue.definicion.id_cargue != 3:
                return False, "Restricción X5: PBS sólo puede ir en Cargue Tipo 3"
            if cargue.horno not in {"h2", "s1"}:
                return False, "Restricción X5: PBS sólo puede ir en hornos h2 o s1"
                
        # Regla 6b: Laterales (Todo lo que no sea PBS)
        else:
            if cargue.definicion.id_cargue not in {7, 8}:
                return False, "Restricción X5: Laterales sólo en Cargue Tipo 7 u 8"
            if cargue.horno != "h2":
                return False, "Restricción X5: Laterales sólo en el horno h2"
                
        return True, None


        return True, None


class ReglaBenteler(ReglaNegocio):
    """Restricción de convivencia: Si hay una pieza Benteler, todas deben ser Benteler del mismo vehículo."""
    
    @property
    def nombre(self) -> str:
        return "Restricción de Convivencia Benteler"

    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        return True

    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        es_benteler = bool(pieza.cliente and "BENTELER" in pieza.cliente.upper())
        if cargue.cliente_benteler:
            if not es_benteler or pieza.vehiculo != cargue.vehiculo_benteler:
                return False, f"Restricción Benteler: El cargue requiere piezas Benteler del vehículo {cargue.vehiculo_benteler}"
        elif cargue.piezas_asignadas and es_benteler:
            return False, "Restricción Benteler: No se puede mezclar pieza Benteler en un cargue ya iniciado sin Benteler"
        return True, None


class ReglaH9(ReglaNegocio):
    """Restricción donde el horno h9 solo admite parabrisas y posteriores (WINDSHIELD, BACKLITE) de Nivel 3."""
    
    @property
    def nombre(self) -> str:
        return "Restricción Específica Horno h9"

    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        if cargue.horno == "h9":
            return True
        return False

    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        tipo_upper = str(pieza.tipo_pieza_completo).upper()
        if pieza.nivel_agp != 3:
            return False, "Restricción H9: Solo admite piezas de Nivel 3"
        if "WINDSHIELD" not in tipo_upper and "BACKLITE" not in tipo_upper:
            return False, "Restricción H9: Solo admite WINDSHIELD y BACKLITE"
        return True, None


class ReglaComposicionNivelFallback(ReglaNegocio):
    """Regla de convivencia de composición y nivel (USADO SOLO SI NO EXISTE VALIDADOR_EXCEL)."""
    
    @property
    def nombre(self) -> str:
        return "Fallback Compatibilidad de Composición y Nivel"

    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        return True

    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        nuevo_tipo_comp = pieza.obtener_tipo_composicion()
        if cargue.tipo_composicion is not None:
            if cargue.tipo_composicion != nuevo_tipo_comp:
                return False, "Choque de composición de vidrio dentro del mismo cargue (fallback)"

        if pieza.nivel_agp in {5, 6, 7}:
            if any(n != pieza.nivel_agp for n in cargue.niveles_presentes):
                return False, "Piezas de Nivel Alto solo pueden convivir con piezas de su mismo nivel (fallback)"
        elif cargue.niveles_presentes:
            if any(n in {5, 6, 7} for n in cargue.niveles_presentes):
                return False, "No se puede agregar pieza de Nivel Bajo en un cargue con piezas de Nivel Alto (fallback)"
                
        return True, None

class ReglaBoonEdam(ReglaNegocio):
    """Restricción donde ciertos cargues Boon Edam solo admiten piezas de cliente Boon Edam."""
    
    @property
    def nombre(self) -> str:
        return "Restricción de Cargues Boon Edam"

    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        CARGUES_BOON_EDAM = {11, 12, 32, 33, 34}
        if cargue.definicion.id_cargue in CARGUES_BOON_EDAM:
            return True
        return False

    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        codigo_pieza = parsear_codigo_pieza(pieza)
            
        if codigo_pieza in {"41", "42", "43"} and not pieza.es_boon_edam():
            return False, "Modelo de cargue de Boon Edam solo admite piezas Boon Edam (para los códigos indicados)"
        return True, None


class ReglaEspesoresH2(ReglaNegocio):
    """Validación de espesores (10mm y 12mm) para parabrisas en el horno h2."""
    
    @property
    def nombre(self) -> str:
        return "Restricción Espesores H2 para Parabrisas"

    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        if cargue.horno == "h2" and "WINDSHIELD" in str(pieza.tipo_pieza_completo).upper():
            return True
        return False

    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        if getattr(pieza, "espesores", None) and pd.notna(pieza.espesores):
            lista_espesores = [e.strip() for e in str(pieza.espesores).split(",")]
            
            count_10 = sum(1 for e in lista_espesores if e.startswith("10") and e in ("10", "10.0", "10,0"))
            count_12 = sum(1 for e in lista_espesores if e.startswith("12") and e in ("12", "12.0", "12,0"))
            
            if count_12 >= 1:
                return False, "Restricción espesor: PBS con cristal 12mm no puede ir en h2"
                
            if count_10 >= 2:
                if len(cargue.definicion.posiciones_config) != 1:
                    return False, "Restricción espesor: PBS con 2 cristales de 10mm en h2 debe ir Solo (cargue 1 pos)"
                    
        return True, None


        return True, None

class ReglaConvivenciaLateralesEspesor(ReglaNegocio):
    """
    Laterales y cabinas (1,2,3,4,7,8,21,22): 
    - FAMILIA_10 y FAMILIA_12_ONLY NO DEBEN IR juntas.
    - FAMILIA_10 y FAMILIA_MIX pueden ir juntas PERO las piezas de FAMILIA_10 deben ser molde lleno.
    """
    @property
    def nombre(self) -> str:
        return "Convivencia Espesores en Laterales"
        
    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        cod = parsear_codigo_pieza(pieza)
        return cod in {"1", "2", "3", "4", "7", "8", "21", "22"}
        
    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        from backend.smart_buffer.piezas_complejas import es_molde_lleno 
        
        mi_familia = obtener_familia_espesor(pieza)
        mi_molde = getattr(pieza, "molde_curvado", None)
        yo_soy_lleno = es_molde_lleno(mi_molde)
        
        for p_asignada in cargue.piezas_asignadas:
            if not p_asignada: continue
            cod_asignada = parsear_codigo_pieza(p_asignada)
            if cod_asignada not in {"1", "2", "3", "4", "7", "8", "21", "22"}:
                continue
                
            fam_asignada = obtener_familia_espesor(p_asignada)
            
            if (mi_familia == "FAMILIA_10" and fam_asignada == "FAMILIA_12_ONLY") or \
               (mi_familia == "FAMILIA_12_ONLY" and fam_asignada == "FAMILIA_10"):
               return False, "Restricción Laterales: Pieza solo 10mm no puede ir con pieza solo 12mm"
               
            if mi_familia == "FAMILIA_10" and fam_asignada == "FAMILIA_MIX":
                if not yo_soy_lleno:
                    return False, "Restricción Laterales: Pieza de 10mm debe ser molde lleno si convive con pieza de 10+12mm"
            
            if mi_familia == "FAMILIA_MIX" and fam_asignada == "FAMILIA_10":
                asignada_lleno = es_molde_lleno(getattr(p_asignada, "molde_curvado", None))
                if not asignada_lleno:
                    return False, "Restricción Laterales: El cargue tiene una pieza 10mm en molde anillo, por ende no admite nuevas piezas de 10+12mm"

        return True, None

class ReglaConvivenciaPBSPOS(ReglaNegocio):
    """
    PBS (0) y POS (9): FAMILIA_10 y (FAMILIA_12_ONLY o FAMILIA_MIX) no se mezclan.
    Cualquier cosa que tenga 12mm cuenta como FAMILIA_12 (MIX u ONLY), y no puede ir con 10mm aislados.
    """
    @property
    def nombre(self) -> str:
        return "Convivencia Espesores en PBS y POS"
        
    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        cod = parsear_codigo_pieza(pieza)
        return cod in {"0", "9"}
        
    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        mi_familia = obtener_familia_espesor(pieza)
        es_mi_fam_12 = mi_familia in ("FAMILIA_12_ONLY", "FAMILIA_MIX")
        es_mi_fam_10 = mi_familia == "FAMILIA_10"
        
        if not es_mi_fam_12 and not es_mi_fam_10:
            return True, None
        
        for p_asignada in cargue.piezas_asignadas:
            if not p_asignada: continue
            cod_asignada = parsear_codigo_pieza(p_asignada)
            if cod_asignada in {"0", "9"}:
                fam_asignada = obtener_familia_espesor(p_asignada)
                es_asig_12 = fam_asignada in ("FAMILIA_12_ONLY", "FAMILIA_MIX")
                es_asig_10 = fam_asignada == "FAMILIA_10"
                
                if es_mi_fam_10 and es_asig_12:
                    return False, "Restricción PBS/POS: No se pueden mezclar piezas de 10mm con piezas que contienen 12mm"
                if es_mi_fam_12 and es_asig_10:
                    return False, "Restricción PBS/POS: No se pueden mezclar piezas que contienen 12mm con piezas solo de 10mm"
                    
        return True, None

class ReglaConvivenciaPosteriores(ReglaNegocio):
    """
    Posteriores (9): Si van juntos, misma familia y mismo tipo de vehículo.
    """
    @property
    def nombre(self) -> str:
        return "Convivencia Posteriores (Familia y Vehículo)"
        
    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        cod = parsear_codigo_pieza(pieza)
        return cod == "9"
        
    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        mi_vehiculo = str(getattr(pieza, "vehiculo", "")).strip().upper()
        mi_familia = obtener_familia_espesor(pieza)
        
        for p_asignada in cargue.piezas_asignadas:
            if not p_asignada: continue
            cod_asignada = parsear_codigo_pieza(p_asignada)
            if cod_asignada == "9":
                vehiculo_asignada = str(getattr(p_asignada, "vehiculo", "")).strip().upper()
                fam_asignada = obtener_familia_espesor(p_asignada)
                
                if mi_vehiculo != vehiculo_asignada:
                    return False, f"Restricción Posteriores: No se puede mezclar vehículo '{mi_vehiculo}' con '{vehiculo_asignada}'"
                if mi_familia != fam_asignada:
                    return False, f"Restricción Posteriores: No se pueden mezclar familias de espesor distintas en POS ({mi_familia} vs {fam_asignada})"
                    
        return True, None

class ReglaIncompatibilidadPickUp450(ReglaNegocio):
    """
    Posterior (9) 'FORD F450' NO se debe mezclar con laterales (1,2,3,4,7,8,21,22) que contengan 12mm.
    """
    @property
    def nombre(self) -> str:
        return "Restricción cruzada FORD F450 (Posterior) vs Laterales 12mm"
        
    def es_aplicable(self, pieza: Any, cargue: Any) -> bool:
        return True
        
    def evaluar(self, pieza: Any, cargue: Any, posicion: str) -> Tuple[bool, Optional[str]]:
        cod_mi = parsear_codigo_pieza(pieza)
        mi_vehiculo = str(getattr(pieza, "vehiculo", "")).upper()
        soy_f450_pos = (cod_mi == "9" and "FORD F450" in mi_vehiculo)
        
        mi_fam_12 = obtener_familia_espesor(pieza) in ("FAMILIA_12_ONLY", "FAMILIA_MIX")
        soy_lateral_12 = (cod_mi in {"1", "2", "3", "4", "7", "8", "21", "22"} and mi_fam_12)
        
        if not soy_f450_pos and not soy_lateral_12:
            return True, None
            
        for p_asignada in cargue.piezas_asignadas:
            if not p_asignada: continue
            cod_as = parsear_codigo_pieza(p_asignada)
            vehiculo_as = str(getattr(p_asignada, "vehiculo", "")).upper()
            es_as_f450_pos = (cod_as == "9" and "FORD F450" in vehiculo_as)
            
            as_fam_12 = obtener_familia_espesor(p_asignada) in ("FAMILIA_12_ONLY", "FAMILIA_MIX")
            es_as_lateral_12 = (cod_as in {"1", "2", "3", "4", "7", "8", "21", "22"} and as_fam_12)
            
            if soy_lateral_12 and es_as_f450_pos:
                return False, "Restricción FORD F450: Un lateral de 12mm no puede convivir con un Posterior FORD F450"
            if soy_f450_pos and es_as_lateral_12:
                return False, "Restricción FORD F450: Un Posterior FORD F450 no puede convivir con un lateral de 12mm"
                
        return True, None

class MotorReglasCargue:
    """Motor que orquesta las reglas de negocio en la asignación de cargues."""
    
    def __init__(self):
        # El orden en que se agregan las reglas determinará en qué orden se evalúan
        self.reglas_siempre_activas = [
            ReglaEstrictaBMWX5(),
            ReglaBoonEdam(),
            ReglaEspesoresH2(),
            ReglaBenteler(),
            ReglaH9(),
            ReglaConvivenciaLateralesEspesor(),
            ReglaConvivenciaPBSPOS(),
            ReglaConvivenciaPosteriores(),
            ReglaIncompatibilidadPickUp450(),
        ]
        
        self.regla_fallback_composicion = ReglaComposicionNivelFallback()

    def evaluar_pieza(self, pieza: Any, cargue: Any, posicion: str, usar_fallback_excel: bool = False) -> Tuple[bool, Optional[str]]:
        """
        Evalúa todas las reglas de negocio registradas aplicables a la pieza.
        Si usar_fallback_excel es True, ejecuta la regla de fallback de nivel/composicion.
        Retorna (False, "Motivo") al primer fallo, o (True, None) si todo pasa.
        """
        if usar_fallback_excel:
            if self.regla_fallback_composicion.es_aplicable(pieza, cargue):
                valido, motivo = self.regla_fallback_composicion.evaluar(pieza, cargue, posicion)
                if not valido:
                    print(f"   -> [RECHAZO] Pieza {pieza.id_pieza} bloqueada por '{self.regla_fallback_composicion.nombre}': {motivo}")
                    return False, motivo

        for regla in self.reglas_siempre_activas:
            if regla.es_aplicable(pieza, cargue):
                valido, motivo = regla.evaluar(pieza, cargue, posicion)
                if not valido:
                    print(f"   -> [RECHAZO] Pieza {pieza.id_pieza} bloqueada por '{regla.nombre}': {motivo}")
                    return False, motivo
        return True, None

# Instancia global del motor
motor_reglas = MotorReglasCargue()
