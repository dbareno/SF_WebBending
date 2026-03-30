# -*- coding: utf-8 -*-
"""
Armador de Cargues - Sistema de Optimización de Buffer de Hornos
================================================================
Módulo principal que arma los cargues de piezas para los hornos de curvado.

Estrategia:
    - Carga datos reales desde SQL Server (via prioridad_piezas.py / DatabaseService)
    - Aplica sistema híbrido de restricciones: Excel configurable + lógica hardcodeada
    - Genera cargues completos respetando capacidad diaria por horno

Dependencias internas:
    - prioridad_piezas.py  : Conexión SQL, cálculo de prioridades y opciones de hornos
    - motor/               : Sistema configurable de restricciones y planificación temporal

Recursos externos (en xlsx_db/ junto a este módulo):
    - Cargues_BD.xlsx              : Definiciones de tipos de cargue y posiciones
    - Restricciones_Negocio.xlsx   : Reglas de negocio configurables
    - TablasVista_PrioridadHornos.xlsx : Tablas de referencia para asignación de hornos
"""

import os
from datetime import datetime
from collections import defaultdict
from typing import Optional

import pandas as pd

# ── Sistema configurable (motor/) ─────────────────────────────────────────────
try:
    from backend.smart_buffer.motor.config_loader import ConfiguracionRestricciones
    from backend.smart_buffer.motor.constraint_validator import ValidadorRestricciones
    from backend.smart_buffer.motor.temporal_planner import PlanificadorTemporal
    USAR_SISTEMA_CONFIG = True
except ImportError as e:
    print(f"⚠️  Sistema de configuración no disponible: {e}")
    print("   Usando solo lógica hardcodeada")
    USAR_SISTEMA_CONFIG = False

# ── Funciones de prioridad_piezas ──────────────────────────────────────────────
from backend.smart_buffer.prioridad_piezas import (
    obtener_datos_sql,
    cargar_archivos_excel,
    determinar_molde,
    obtener_opcion_horno,
    validar_espacio_horno,
    calcular_prioridades,
    obtener_formulas_sql,
    obtener_hornos_por_zfer,
    aplicar_override_hornos_db,
    obtener_piezas_en_horno,
    calcular_disponibilidad_molde,
)

# ── Piezas complejas ──────────────────────────────────────────────────────────
from backend.smart_buffer.piezas_complejas import (
    cargar_piezas_complejas,
    obtener_info_compleja,
    es_molde_lleno,
    es_companera,
)

# DataFrame global de piezas complejas (se carga una vez por ejecución)
_DF_PIEZAS_COMPLEJAS = None


# ============================================================================
# CONFIGURACIÓN Y CONSTANTES
# ============================================================================

# Mapeo BD → código corto de horno
MAPEO_HORNOS = {
    "01-HCS01":  "s1",
    "01-HCV001": "h1",
    "01-HCV002": "h2",
    "01-HCS02":  "s2",
    "01-HCS03":  "s3",
    "01-HCV09":  "h9",
    "01-HCV10":  "h10",
}

# Rutas de recursos calculadas desde la ubicación de este módulo
_MODULE_DIR      = os.path.dirname(os.path.abspath(__file__))
DB_CARGUES_PATH  = os.path.join(_MODULE_DIR, "xlsx_db", "Cargues_BD.xlsx")
RESTRICCIONES_PATH = os.path.join(_MODULE_DIR, "xlsx_db", "Restricciones_Negocio.xlsx")

# Variables globales para el sistema configurable (se inicializan en ejecutar_armado)
CONFIG_RESTRICCIONES    = None
VALIDADOR_RESTRICCIONES = None


# ============================================================================
# ESTRUCTURAS DE DATOS
# ============================================================================

class Pieza:
    """
    Representa una pieza de vidrio a procesar en un horno.

    Atributos principales mapeados desde el DataFrame de prioridad_piezas:
        id_pieza        : Número de orden (identificador único)
        tipo_pieza_cod  : Código numérico del tipo de pieza
        prioridad       : Prioridad calculada (1 = más urgente)
        nivel_agp       : Nivel AGP numérico (2-7)
        opciones_horno  : Lista de {codigo_corto, espacio} ordenada por preferencia
        tipos_vidrio    : Tipos de vidrio por capa (TIPOS_CONCAT), ej: "SL,SL,BORO"
        set_area        : Área del set (Area / 4.5)
    """

    def __init__(self, data: dict):
        self.id_pieza         = data.get("Orden")
        self.tipo_pieza_cod   = data.get("CodTipoPieza")
        self.tipo_pieza_nombre = data.get("TipoPieza", "")
        self.prioridad        = data.get("Prioridad", 999)
        self.nivel_agp        = data.get("NivelAGP_Numerico", 0)
        self.horno_asignado   = None

        # ── Identificación de piezas complejas ──────────────────────────────
        # Si la pieza está en el Excel de piezas complejas se marca con es_compleja=True
        # y se conserva el tipo de cargue (Cargue column). Los hornos se asignan
        # siempre por el flujo normal; el Excel de piezas complejas NO dicta hornos.
        self.es_compleja            = False
        self.cargue_tipo_compleja   = None   # "Solo" | "Normal" | "Molde Lleno / Compañera"
        self.cod_veh_compleja       = None
        self.pieza_nombre_compleja  = None

        _info_compleja = None
        if _DF_PIEZAS_COMPLEJAS is not None and not _DF_PIEZAS_COMPLEJAS.empty:
            # CodVehiculo puede llegar como float('nan') si el merge no encontró la fila;
            # hay que distinguirlo de un valor real antes de convertirlo a string.
            _cod_veh_raw = data.get("CodVehiculo")
            if _cod_veh_raw is None or (isinstance(_cod_veh_raw, float) and pd.isna(_cod_veh_raw)):
                _cod_veh = ""
            else:
                _cod_veh = str(_cod_veh_raw).strip()
            _tipo_p  = str(data.get("CodTipoPieza") or "").strip()
            _info_compleja = obtener_info_compleja(_cod_veh, _tipo_p, _DF_PIEZAS_COMPLEJAS)

        if _info_compleja:
            self.es_compleja           = True
            self.cargue_tipo_compleja  = _info_compleja["cargue"]
            self.cod_veh_compleja      = _info_compleja["cod_veh"]
            self.pieza_nombre_compleja = _info_compleja["pieza"]
            print(f"   [COMPLEJA] Orden={data.get('Orden')} | CodVeh={_cod_veh} | Pieza={_tipo_p} | Cargue='{self.cargue_tipo_compleja}'")

        # Opciones de horno: flujo estándar para TODAS las piezas (incluidas las complejas)
        self.opciones_horno = []
        for i in range(1, 7):
            opcion  = data.get(f"Opcion_{i}")
            espacio = data.get(f"Op{i}_Espacio")
            if pd.notna(opcion) and pd.notna(espacio):
                self.opciones_horno.append({"codigo_corto": opcion, "espacio": espacio})

        # Datos de identificación
        self.zfer      = data.get("ZFER")
        self.vehiculo  = data.get("Vehiculo")
        self.cliente   = data.get("Cliente")
        self.mercado   = str(data.get("Mercado") or "")
        
        # Familia ya no viene de la DB, la inferimos del Vehiculo
        self.familia   = str(data.get("Vehiculo") or "")
        self.color_toc = data.get("ColorTOC")
        self.molde_curvado = str(data.get("MoldeCurvado") or "") or None  # campo visible en UI
        
        # Disponibilidad de moldes (inventario - en uso) precalculado en la vista SQL
        disp_molde = data.get("Disponibilidad_Molde")
        self.molde_disponible = int(disp_molde) if pd.notna(disp_molde) else 9999
        
        # Horas quietas (usado como tie-breaker de prioridad)
        self.horas_quietas = float(data.get("HorasQuietas", 0.0))
        if pd.isna(self.horas_quietas):
            self.horas_quietas = 0.0

        # Área del set
        self.set_area = data.get("SetArea", 0.0)
        if pd.isna(self.set_area):
            self.set_area = 0.0

        # Composición de vidrio (para restricción BORO)
        self.espesores       = data.get("ESPESORES_CONCAT")
        self.tipos_vidrio    = data.get("TIPOS_CONCAT")
        self.posiciones_vidrio = data.get("POSICIONES_CONCAT")

    @property
    def tipo_pieza_completo(self) -> str:
        if self.tipo_pieza_nombre:
            return f"{self.tipo_pieza_cod}-{self.tipo_pieza_nombre}"
        return str(self.tipo_pieza_cod)

    def obtener_tipo_composicion(self):
        if not self.tipos_vidrio or pd.isna(self.tipos_vidrio):
            return None
        try:
            tipos = [t.strip().upper() for t in str(self.tipos_vidrio).split(",")]
            return "CON_BORO" if "BORO" in tipos else "SL_PURO"
        except (ValueError, AttributeError):
            return None

    def horno_permitido_segun_composicion(self, horno_codigo: str) -> bool:
        tipo_comp = self.obtener_tipo_composicion()
        if tipo_comp == "CON_BORO":
            return horno_codigo in {"s1", "s2", "s3", "h10"}
        return True

    def es_boon_edam(self) -> bool:
        if self.vehiculo and "BOON EDAM" in str(self.vehiculo).upper():
            return True
        if self.cliente and "BOON EDAM" in str(self.cliente).upper():
            return True
        return False

    def __repr__(self) -> str:
        return f"Pieza(ID={self.id_pieza}, Tipo={self.tipo_pieza_completo}, Horno={self.horno_asignado})"


class DefinicionCargue:
    """Template de un tipo de cargue (estructura del carro)."""

    def __init__(self, id_cargue: int, nombre: str,
                 posiciones_config: dict, hornos_compatibles: list = None):
        self.id_cargue         = id_cargue
        self.nombre            = nombre
        self.posiciones_config = posiciones_config
        self.hornos_compatibles = hornos_compatibles or []


class InstanciaCargue:
    """Cargue en proceso de armado (instancia de un DefinicionCargue en un horno)."""

    _CARGUES_BOON_EDAM = {11, 12, 32, 33, 34}

    def __init__(self, id_instancia: int, definicion: DefinicionCargue, horno: str, inventario_moldes_global: dict = None, ignorar_moldes: bool = False):
        self.id_instancia    = id_instancia
        self.carro_id        = id_instancia
        self.definicion      = definicion
        self.horno           = horno
        self.inventario_moldes_global = inventario_moldes_global if inventario_moldes_global is not None else {}
        self.ignorar_moldes  = ignorar_moldes

        self.posiciones_ocupadas = {pos: None for pos in definicion.posiciones_config}
        self.piezas_asignadas    = []
        self.total_set_area      = 0.0
        self.total_score         = 0.0
        self.tipo_composicion    = None
        self.niveles_presentes   = set()

        self.cliente_benteler  = False
        self.vehiculo_benteler = None
        self.estado            = "Pendiente"   # ← se sobreescribe en etiquetar_cargues()
        
        # Conteo de moldes específicos utilizados en este cargue (para restricción intra-cargue)
        self.moldes_en_uso     = {}

        self.es_cargue_boon_edam_restriccion = (
            definicion.id_cargue in self._CARGUES_BOON_EDAM
        )

    @property
    def esta_completo(self) -> bool:
        return all(p is not None for p in self.posiciones_ocupadas.values())

    def validar_pieza(self, pieza: Pieza, posicion: str) -> bool:
        """
        Valida si una pieza puede ocupar una posición específica.
        """
        # 1. Tipo de pieza en posición
        tipos_permitidos = self.definicion.posiciones_config.get(posicion, [])
        # Normalizar: float '0.0' -> '0', evitar rstrip que destruye tipo_cod '0'
        try:
            codigo_pieza = str(int(float(str(pieza.tipo_pieza_cod).strip())))
        except (ValueError, TypeError):
            codigo_pieza = str(pieza.tipo_pieza_cod).strip()
        if tipos_permitidos and codigo_pieza not in tipos_permitidos:
            return False

        # 2. Restricción Boon Edam
        if self.es_cargue_boon_edam_restriccion:
            if codigo_pieza in {"41", "42", "43"} and not pieza.es_boon_edam():
                return False

        # 3 & 4. Composición y nivel (sistema híbrido)
        if VALIDADOR_RESTRICCIONES:
            pieza_comp = pieza.obtener_tipo_composicion()

            if self.tipo_composicion:
                if not VALIDADOR_RESTRICCIONES.validar_convivencia(
                    "COMPOSICION", self.tipo_composicion, pieza_comp
                ):
                    return False
                for p_asignada in self.piezas_asignadas:
                    if not VALIDADOR_RESTRICCIONES.validar_convivencia(
                        "COMPOSICION", p_asignada.obtener_tipo_composicion(), pieza_comp
                    ):
                        return False

            for nivel_existente in self.niveles_presentes:
                if not VALIDADOR_RESTRICCIONES.validar_compatibilidad_nivel(
                    nivel_existente, pieza.nivel_agp
                ):
                    return False

            if not VALIDADOR_RESTRICCIONES.validar_cargue_para_pieza(
                pieza, self.definicion.id_cargue
            ):
                return False

        else:
            # Lógica hardcodeada de respaldo
            nuevo_tipo_comp = pieza.obtener_tipo_composicion()
            if self.tipo_composicion is not None:
                if self.tipo_composicion != nuevo_tipo_comp:
                    return False

            if pieza.nivel_agp in {5, 6, 7}:
                if any(n != pieza.nivel_agp for n in self.niveles_presentes):
                    return False
            elif self.niveles_presentes:
                if any(n in {5, 6, 7} for n in self.niveles_presentes):
                    return False

        # 5. Restricción Benteler
        es_benteler = bool(pieza.cliente and "BENTELER" in pieza.cliente.upper())
        if self.cliente_benteler:
            if not es_benteler or pieza.vehiculo != self.vehiculo_benteler:
                return False
        elif self.piezas_asignadas and es_benteler:
            return False

        # 6. REGLA DE NEGOCIO: X5 ESTRICTO (Vehiculo + Cliente específico)
        es_x5 = False
        if (pieza.vehiculo and "BMW X5" in str(pieza.vehiculo).upper() and 
            pieza.cliente and "BENTELER DE MEXICO SA DE CV" in str(pieza.cliente).upper()):
            es_x5 = True
            
        if es_x5:
            # Regla 6a: PBS (Windshield)
            if "WINDSHIELD" in pieza.tipo_pieza_completo.upper() or "PANORAMICO" in pieza.tipo_pieza_completo.upper():
                # Solo Cargue Tipo 3
                if self.definicion.id_cargue != 3:
                    return False
                # Solo hornos h2 o s1
                if self.horno not in {"h2", "s1"}:
                    return False
            
            # Regla 6b: Laterales (Todo lo que no sea PBS)
            else:
                # Solo Cargue Tipo 7 u 8
                if self.definicion.id_cargue not in {7, 8}:
                    return False
                # Solo horno h2
                if self.horno != "h2":
                    return False

        # 7. Regla de negocio H9: Únicamente parabrisas y posteriores (WINDSHIELD, BACKLITE) de Nivel 3
        if self.horno == "h9":
            tipo_upper = pieza.tipo_pieza_completo.upper()
            if pieza.nivel_agp != 3:
                return False
            if "WINDSHIELD" not in tipo_upper and "BACKLITE" not in tipo_upper:
                return False

        # 8. Regla de negocio ESPESORES en h2 (Parabrisas)
        if self.horno == "h2" and "WINDSHIELD" in pieza.tipo_pieza_completo.upper():
            if pieza.espesores and pd.notna(pieza.espesores):
                lista_espesores = [e.strip() for e in str(pieza.espesores).split(",")]
                
                # Contar cuántos cristales de 10 y de 12 tiene (considerando posibles decimales .0 o ,0)
                count_10 = sum(1 for e in lista_espesores if e.startswith("10") and e in ("10", "10.0", "10,0"))
                count_12 = sum(1 for e in lista_espesores if e.startswith("12") and e in ("12", "12.0", "12,0"))
                
                if count_12 >= 1:
                    pieza.motivo_no_asignado = "Restricción espesor: PBS con cristal 12mm no puede ir en h2"
                    return False
                    
                if count_10 >= 2:
                    if len(self.definicion.posiciones_config) != 1:
                        pieza.motivo_no_asignado = "Restricción espesor: PBS con 2 cristales de 10mm en h2 debe ir Solo (cargue 1 pos)"
                        return False

        # 9. Restricción dinámica de disponibilidad de Moldes (Global e Intra-cargue)
        # Una pieza no puede asignarse si el inventario global reporta 0 moldes disponibles
        # Ojo: la disponibilidad inicial se saca de BBDD al arranque.
        if pieza.molde_curvado:
            disponible_ahora = self.inventario_moldes_global.get(pieza.molde_curvado, pieza.molde_disponible)
            # Primero descontar temporalmente los moldes que ESTE mismo carro ya consumió
            en_uso_aqui = self.moldes_en_uso.get(pieza.molde_curvado, 0)
            
            if (disponible_ahora - en_uso_aqui) <= 0:
                pieza.motivo_no_asignado = f"Insuficientes herramentales para molde {pieza.molde_curvado} (disp global: {disponible_ahora})"
                return False

        return True

    def asignar_pieza(self, pieza: Pieza) -> bool:
        for pos, pieza_actual in self.posiciones_ocupadas.items():
            if pieza_actual is not None:
                continue
            if not self.validar_pieza(pieza, pos):
                continue

            self.posiciones_ocupadas[pos] = pieza
            self.piezas_asignadas.append(pieza)
            self.total_set_area += pieza.set_area
            self.total_score    += score_candidato(pieza, self.horno, self)
            self.niveles_presentes.add(pieza.nivel_agp)
            
            if pieza.molde_curvado:
                self.moldes_en_uso[pieza.molde_curvado] = self.moldes_en_uso.get(pieza.molde_curvado, 0) + 1

            if self.tipo_composicion is None:
                self.tipo_composicion = pieza.obtener_tipo_composicion()

            es_benteler = bool(pieza.cliente and "BENTELER" in str(pieza.cliente).upper())
            if es_benteler and not self.cliente_benteler:
                self.cliente_benteler = True
                self.vehiculo_benteler = pieza.vehiculo

            return True

    def comprometer_moldes_global(self):
        """Resta definitivamente los moldes en uso de este carro del inventario global."""
        if self.ignorar_moldes:
            return
        for molde_nombre, cantidad in self.moldes_en_uso.items():
            if molde_nombre in self.inventario_moldes_global:
                self.inventario_moldes_global[molde_nombre] -= cantidad

    def revertir_moldes_temporal(self):
        """(Opcional) Libera moldes temporales. El control principal lo hacemos al NO comprometerlos."""
        self.moldes_en_uso.clear()
        return False

    def to_dict(self) -> dict:
        """Serializa el cargue a un diccionario JSON-serializable."""
        posiciones_output = {}
        for pos, pieza in self.posiciones_ocupadas.items():
            if pieza:
                posiciones_output[pos] = {
                    "orden":         str(pieza.id_pieza),
                    "tipo":          pieza.tipo_pieza_completo,
                    "tipo_pieza_cod": str(pieza.tipo_pieza_cod) if pieza.tipo_pieza_cod is not None else "N/A",
                    "nivel":         pieza.nivel_agp,
                    "set_area":      round(pieza.set_area, 4),
                    "color_toc":     str(pieza.color_toc) if pieza.color_toc else "N/A",
                    "vehiculo":      str(pieza.vehiculo) if pieza.vehiculo else "N/A",
                    "molde_curvado": pieza.molde_curvado or "N/A",
                    "composicion":   pieza.obtener_tipo_composicion() or "N/A",
                    "posicion":      pos,
                    "es_compleja":           getattr(pieza, "es_compleja", False),
                    "cargue_tipo_compleja":  getattr(pieza, "cargue_tipo_compleja", None),
                    "score_total":           round(self.total_score, 2),
                    # ── Campos para registro de rechazo (invisibles en UI) ──
                    "espesores_concat":   str(pieza.espesores)       if pieza.espesores       and pd.notna(pieza.espesores)       else "",
                    "tipos_concat":      str(pieza.tipos_vidrio)    if pieza.tipos_vidrio    and pd.notna(pieza.tipos_vidrio)    else "",
                    "posiciones_concat": str(pieza.posiciones_vidrio) if pieza.posiciones_vidrio and pd.notna(pieza.posiciones_vidrio) else "",
                    "zfer":             str(pieza.zfer)    if pieza.zfer    and pd.notna(pieza.zfer)    else "",
                    "cliente":          str(pieza.cliente) if pieza.cliente and pd.notna(pieza.cliente) else "",
                }
            else:
                posiciones_output[pos] = None


        return {
            "carro_id":    self.carro_id,
            "id_cargue":   self.definicion.id_cargue,
            "nombre":      self.definicion.nombre,
            "horno":       self.horno,
            "estado":      self.estado,
            "total_set_area": round(self.total_set_area, 4),
            "score_total":    round(self.total_score, 2),
            "num_piezas":  len(self.piezas_asignadas),
            "composicion": self.tipo_composicion,
            "posiciones":  posiciones_output,
        }


# ============================================================================
# CARGA DE DATOS
# ============================================================================

def cargar_definiciones_bd() -> list:
    """
    Carga las definiciones de cargues desde Cargues_BD.xlsx.

    Raises:
        RuntimeError si el archivo no existe o hay error fatal.
    Returns:
        Lista de DefinicionCargue.
    """
    print("\nCargando definiciones de cargues desde BD...")
    try:
        df_posiciones = pd.read_excel(DB_CARGUES_PATH, sheet_name="Cargue_Posiciones")
        df_hornos     = pd.read_excel(DB_CARGUES_PATH, sheet_name="Cargue_Horno")
        df_estandar   = pd.read_excel(DB_CARGUES_PATH, sheet_name="Cargues_Estandar")

        cargues_inactivos = set()
        if "Estado_uso" in df_estandar.columns:
            inactivos = df_estandar[
                df_estandar["Estado_uso"].astype(str).str.contains("INACTIVO", case=False, na=False)
            ]
            cargues_inactivos = set(inactivos["ID_Cargue"].unique())

        config_cargues = {}
        for _, row in df_posiciones.iterrows():
            id_cargue = row["ID_Cargue"]
            if id_cargue in cargues_inactivos:
                continue

            posicion    = row["Posicion"]
            cod_tipo_raw = row["Cod_Tipo_Pieza"]

            config_cargues.setdefault(id_cargue, {})

            tipos_permitidos = []
            if pd.notna(cod_tipo_raw):
                val_str = str(cod_tipo_raw).strip()
                if "," in val_str:
                    tipos_permitidos = [t.strip() for t in val_str.split(",") if t.strip()]
                else:
                    try:
                        val_float = float(val_str)
                        if val_float.is_integer():
                            tipos_permitidos = [str(int(val_float))]
                        else:
                            # Excel auto-formató "1,2" como el decimal 1.2
                            tipos_permitidos = [t.strip() for t in val_str.replace(".", ",").split(",")]
                    except ValueError:
                        tipos_permitidos = [val_str]

            config_cargues[id_cargue][posicion] = tipos_permitidos

        hornos_por_cargue = {}
        codigos_no_reconocidos = set()
        for _, row in df_hornos.iterrows():
            id_cargue = row["ID_Cargue"]
            if id_cargue in cargues_inactivos:
                continue
            nombre_horno_bd = str(row["Horno"]).strip()
            codigo_horno    = MAPEO_HORNOS.get(nombre_horno_bd)
            if codigo_horno:
                hornos_por_cargue.setdefault(id_cargue, [])
                if codigo_horno not in hornos_por_cargue[id_cargue]:
                    hornos_por_cargue[id_cargue].append(codigo_horno)
            else:
                codigos_no_reconocidos.add(nombre_horno_bd)

        if codigos_no_reconocidos:
            print(f"   ⚠️  Códigos de horno en Cargue_Horno NO reconocidos por MAPEO_HORNOS:")
            for cod in sorted(codigos_no_reconocidos):
                print(f"      '{cod}'  ← agregar a MAPEO_HORNOS si es válido")
            print(f"   MAPEO_HORNOS actual: {list(MAPEO_HORNOS.keys())}")

        definiciones = []
        cargues_sin_horno = []
        for id_cargue, posiciones_dict in config_cargues.items():
            hornos = hornos_por_cargue.get(id_cargue, [])
            if not hornos:
                cargues_sin_horno.append(id_cargue)
                # Excluir cargues sin horno definido — no deben aceptarse en ningún horno
                continue
            def_cargue = DefinicionCargue(
                id_cargue=id_cargue,
                nombre=f"Cargue Tipo {id_cargue}",
                posiciones_config=posiciones_dict,
                hornos_compatibles=hornos,
            )
            definiciones.append(def_cargue)

        print(f"   OK - {len(definiciones)} definiciones cargadas")
        if cargues_sin_horno:
            print(f"   ⚠️  {len(cargues_sin_horno)} cargues SIN horno asignado (excluidos): {sorted(cargues_sin_horno)}")
        for d in sorted(definiciones, key=lambda x: x.id_cargue):
            print(f"      Cargue {d.id_cargue:>3}: hornos={d.hornos_compatibles}  posiciones={len(d.posiciones_config)}")
        return definiciones

    except Exception as e:
        raise RuntimeError(
            f"Error fatal al cargar definiciones de cargues desde {DB_CARGUES_PATH}: {e}"
        )


def cargar_datos_reales():
    """
    Carga y prepara todos los datos necesarios para el armado de cargues.

    Returns:
        Tuple (piezas, definiciones, df_empalme, df_proyeccion)
    Raises:
        RuntimeError si no hay datos SQL o no se pueden cargar los Excel.
    """
    print("\nCargando datos reales desde SQL Server...")

    df_calendario = obtener_datos_sql()
    if df_calendario is None or df_calendario.empty:
        raise RuntimeError("No se pudo conectar con SQL Server o no hay piezas en 05EMPAL.")
    print(f"   OK - {len(df_calendario)} registros obtenidos de SQL")

    # Integrar fórmulas de vidrio desde SAP
    print("   - Integrando fórmulas desde SAP...")
    try:
        df_formulas = obtener_formulas_sql()
        if df_formulas is not None:
            df_calendario["ZFER"]   = df_calendario["ZFER"].astype(str).str.strip()
            df_formulas["MATERIAL"] = df_formulas["MATERIAL"].astype(str).str.strip()
            df_formulas             = df_formulas.drop_duplicates(subset=["MATERIAL"])
            df_calendario = pd.merge(
                df_calendario,
                df_formulas[["MATERIAL", "ESPESORES_CONCAT", "TIPOS_CONCAT", "POSICIONES_CONCAT"]],
                left_on="ZFER",
                right_on="MATERIAL",
                how="left",
            )
            print("   OK - Merge de fórmulas completado")
    except Exception as e:
        print(f"   WARNING: Falló integración de fórmulas SAP: {e}")
        for col in ["ESPESORES_CONCAT", "TIPOS_CONCAT", "POSICIONES_CONCAT"]:
            df_calendario[col] = None

    # Cargar tablas de referencia Excel
    print("\nCargando tablas de referencia (Excel)...")
    xls_pzhornos, xls_zfercomplejos, xls_tamano_hornos = cargar_archivos_excel()
    if xls_pzhornos is None:
        raise RuntimeError("No se pudieron cargar archivos Excel de referencia (TablasVista_PrioridadHornos.xlsx).")

    # Procesamiento de columnas
    print("\nProcesando datos...")
    df_calendario["Alto"]  = pd.to_numeric(df_calendario["Alto"],  errors="coerce").fillna(0).astype(int)
    df_calendario["Largo"] = pd.to_numeric(df_calendario["Largo"], errors="coerce").fillna(0).astype(int)
    df_calendario["Area"]  = pd.to_numeric(df_calendario["Area"],  errors="coerce").fillna(0)
    df_calendario["SetArea"] = df_calendario["Area"] / 4.5
    df_calendario["NivelAGP_Numerico"] = (
        pd.to_numeric(df_calendario["NivelAGP"], errors="coerce").fillna(0).astype(int)
    )
    df_calendario["Molde"]               = df_calendario["MoldeCurvado"].apply(determinar_molde)

    df_calendario = calcular_prioridades(df_calendario)

    # Calcular opciones de horno (1-6) y validar espacio
    print("   - Calculando opciones de hornos...")
    # Reset debug flag so it prints for each run
    if hasattr(obtener_opcion_horno, "_debug_printed"):
        del obtener_opcion_horno._debug_printed

    for i in range(1, 7):
        opcion_col = f"Opcion_{i}"
        df_calendario[opcion_col] = df_calendario.apply(
            lambda row, col=opcion_col: obtener_opcion_horno(
                row, xls_pzhornos, xls_zfercomplejos, col
            ),
            axis=1,
        )

    print("   - Validando espacio en hornos...")
    for i in range(1, 7):
        opcion_col  = f"Opcion_{i}"
        espacio_col = f"Op{i}_Espacio"
        df_calendario[espacio_col] = df_calendario.apply(
            lambda row, col=opcion_col: validar_espacio_horno(
                row["Alto"], row["Largo"], row[col], xls_tamano_hornos
            ),
            axis=1,
        )

    # ── Override de hornos por ZFER desde dbo.CAL_App_HornosPorZFER ──────────
    # Este paso tiene MAYOR PRECEDENCIA que las reglas automáticas.
    # Solo actúa sobre ZFERs que están en la tabla; los demás no se modifican.
    # Las piezas complejas también pasan por este override (sus hornos los dicta el flujo normal).
    print("\n   - Consultando asignaciones manuales de hornos (CAL_App_HornosPorZFER)...")
    override_map = obtener_hornos_por_zfer()
    if override_map:
        df_calendario = aplicar_override_hornos_db(df_calendario, override_map)

    # Separar empalme vs proyección
    print("\nSeparando datos Ejecución vs Proyección...")
    df_empalme    = df_calendario[df_calendario["Puestodetrabajo"] == "05EMPAL"].copy()
    df_proyeccion = df_calendario[df_calendario["Puestodetrabajo"] != "05EMPAL"].copy()
    print(f"   - Empalme (05EMPAL)     : {len(df_empalme)} piezas")
    print(f"   - Proyección (en proceso): {len(df_proyeccion)} piezas")

    # Crear objetos Pieza (solo empalme)
    print("\nCreando objetos Pieza...")
    piezas = [Pieza(row.to_dict()) for _, row in df_empalme.iterrows()]
    print(f"   OK - {len(piezas)} piezas listas para armado")

    definiciones = cargar_definiciones_bd()
    if not definiciones:
        raise RuntimeError("No se pudieron cargar definiciones de cargues")

    return piezas, definiciones, df_empalme, df_proyeccion


# ============================================================================
# MOTOR DE ARMADO
# ============================================================================

def calcular_limites_capacidad() -> dict:
    """
    Calcula los límites de carros por horno para el día operativo.
    Para hornos batch usa el tiempo MÍNIMO de receta (máxima capacidad teórica).
    Returns: {nombre_horno: limite_carros}
    """
    if not CONFIG_RESTRICCIONES:
        return {}

    limites = {}

    # Hornos continuos: límite fijo configurado
    for cfg in CONFIG_RESTRICCIONES.config_hornos_continuos:
        limites[cfg.horno] = cfg.carros_por_dia

    # Hornos batch: límite = minutos_día / tiempo_mínimo_receta
    # Usar el tiempo mínimo garantiza el límite más permisivo (se ajusta fino pieza a pieza)
    recetas_por_horno = defaultdict(list)
    for receta in CONFIG_RESTRICCIONES.recetas_hornos_batch:
        recetas_por_horno[receta.horno].append(receta.tiempo_minutos)

    minutos_dia = 24 * 60
    for horno, tiempos in recetas_por_horno.items():
        if tiempos:
            tiempo_min = min(tiempos)  # receta más rápida → mayor turno teórico
            limites[horno] = max(1, int(minutos_dia / tiempo_min))

    print("   INFO - Límites de capacidad de hornos:")
    for h, lim in sorted(limites.items()):
        print(f"      {h}: {lim} cargues/día")
    return limites


def obtener_tiempo_receta_para_pieza(horno: str, pieza) -> Optional[int]:
    """
    Devuelve el tiempo (minutos) de la receta batch que aplica a esta pieza en este horno.
    Prioriza recetas con más filtros específicos (más específica gana).
    Retorna None si el horno no es batch o no hay receta que aplique.
    """
    if not CONFIG_RESTRICCIONES:
        return None

    candidatas = []
    for receta in CONFIG_RESTRICCIONES.recetas_hornos_batch:
        if receta.horno != horno:
            continue
        # Verificar que el nivel coincide (None / '*' = sin restricción)
        if receta.nivel is not None and receta.nivel != '*':
            try:
                if int(receta.nivel) != int(pieza.nivel_agp):
                    continue
            except (ValueError, TypeError):
                pass  # nivel con identificador custom, no se filtra por int
        # Verificar filtros usando aplica_a_cargue
        cargue_dict = {
            'Cliente':     str(pieza.cliente or ''),
            'Vehiculo':    str(pieza.vehiculo or ''),
            'Composicion': str(pieza.obtener_tipo_composicion() or ''),
        }
        if not receta.aplica_a_cargue(cargue_dict):
            continue
        candidatas.append(receta)

    if not candidatas:
        return None

    # Receta más específica gana (mayor prioridad = más filtros)
    candidatas.sort(key=lambda r: r.calcular_prioridad(), reverse=True)
    return candidatas[0].tiempo_minutos



def reasignar_overflow(
    cargues_generados: list,
    limites_hornos: dict,
    contadores_hornos: dict,
    piezas_asignadas_ids: set,
) -> None:
    """
    Post-proceso: cuando un horno supera o está al límite de su capacidad,
    intenta reasignar cargues completos a un horno alternativo si todas las
    piezas del cargue tienen ese horno como una de sus opciones.

    Modifica `cargues_generados` y `contadores_hornos` in-place.
    """
    if not limites_hornos:
        return

    # Hornos que están al límite
    hornos_llenos = {
        h for h, lim in limites_hornos.items()
        if contadores_hornos.get(h, 0) >= lim
    }
    if not hornos_llenos:
        return

    print(f"\n   🔄 Post-proceso overflow: hornos llenos = {sorted(hornos_llenos)}")

    for cargue in list(cargues_generados):
        if cargue.horno not in hornos_llenos:
            continue

        piezas_en_cargue = [p for p in cargue.piezas_asignadas if p is not None]
        if not piezas_en_cargue:
            continue

        # Encontrar opciones alternativas comunes a TODAS las piezas del cargue
        horno_origen = cargue.horno
        sets_opciones = [
            {op["codigo_corto"] for op in p.opciones_horno if op["codigo_corto"] != horno_origen}
            for p in piezas_en_cargue
        ]
        opciones_comunes = sets_opciones[0].intersection(*sets_opciones[1:]) if sets_opciones else set()

        # Ordenar por preferencia: usar el orden de opciones de la primera pieza
        primera_pieza = piezas_en_cargue[0]
        opciones_ordenadas = [
            op["codigo_corto"] for op in primera_pieza.opciones_horno
            if op["codigo_corto"] in opciones_comunes
        ]

        for horno_alt in opciones_ordenadas:
            # ✅ Verificar que el TIPO DE CARGUE es compatible con el horno alternativo
            if (cargue.definicion.hornos_compatibles
                    and horno_alt not in cargue.definicion.hornos_compatibles):
                print(f"      ⛔ Cargue {cargue.carro_id} (tipo {cargue.definicion.id_cargue}): "
                      f"no puede ir a {horno_alt} (tipos permitidos: {cargue.definicion.hornos_compatibles})")
                continue

            # Verificar que el horno alternativo tiene capacidad
            if limites_hornos and horno_alt in limites_hornos:
                if contadores_hornos.get(horno_alt, 0) >= limites_hornos[horno_alt]:
                    continue  # ese alternativo también lleno

            # Verificar composición para todas las piezas
            if not all(p.horno_permitido_segun_composicion(horno_alt) for p in piezas_en_cargue):
                continue

            # Reasignar
            print(f"      ✅ Cargue {cargue.carro_id} (tipo {cargue.definicion.id_cargue}): {horno_origen} → {horno_alt}")
            contadores_hornos[horno_origen] = max(0, contadores_hornos.get(horno_origen, 1) - 1)
            cargue.horno = horno_alt
            for p in piezas_en_cargue:
                p.horno_asignado = horno_alt
            contadores_hornos[horno_alt] = contadores_hornos.get(horno_alt, 0) + 1
            break  # reasignado, pasar al siguiente cargue


def etiquetar_cargues(cargues_generados: list, limites_hornos: dict) -> None:
    """
    Fase 2 del Full Queue Mode: etiqueta cada cargue como 'Programado hoy' o 'Pendiente'.

    Recorre los cargues en orden de prioridad (carro_id asc = orden de generación).
    Para cada cargue:
      a) Si el horno tiene cupo hoy → 'Programado hoy', reserva el slot.
      b) Si el horno está lleno hoy → intenta un horno alternativo (lógica de
         reasignar_overflow): si todas las piezas tienen ese horno como opción
         y el tipo de cargue es compatible → reasigna y marca 'Programado hoy'.
      c) Si no hay alternativa → 'Pendiente'.

    Modifica `cargues_generados` in-place (campo `estado` y `horno` si hay reasignación).
    """
    if not limites_hornos:
        # Sin límites configurados → todos programados hoy
        for c in cargues_generados:
            if getattr(c, "estado", None) == "Falta Molde":
                continue
            c.estado = "Programado hoy"
        print(f"   INFO - etiquetar_cargues: sin límites → {len(cargues_generados)} cargues 'Programado hoy'")
        return

    contadores: dict = defaultdict(int)
    n_hoy = 0
    n_pendiente = 0

    for cargue in cargues_generados:
        if getattr(cargue, "estado", None) == "Falta Molde":
            continue
            
        horno = cargue.horno

        # a) Horno tiene cupo hoy
        if contadores[horno] < limites_hornos.get(horno, 99999):
            cargue.estado = "Programado hoy"
            contadores[horno] += 1
            n_hoy += 1
            continue

        # b) Horno lleno → buscar alternativa (mismo criterio que reasignar_overflow)
        piezas_en_cargue = [p for p in cargue.piezas_asignadas if p is not None]
        reasignado = False

        if piezas_en_cargue:
            # Opciones comunes a todas las piezas (excluyendo el horno actual)
            sets_opciones = [
                {op["codigo_corto"] for op in p.opciones_horno if op["codigo_corto"] != horno}
                for p in piezas_en_cargue
            ]
            opciones_comunes = sets_opciones[0].intersection(*sets_opciones[1:]) if sets_opciones else set()

            # Ordenar por preferencia de la primera pieza
            primera_pieza = piezas_en_cargue[0]
            opciones_ordenadas = [
                op["codigo_corto"] for op in primera_pieza.opciones_horno
                if op["codigo_corto"] in opciones_comunes
            ]

            for horno_alt in opciones_ordenadas:
                # Verificar compatibilidad de tipo de cargue
                if (cargue.definicion.hornos_compatibles
                        and horno_alt not in cargue.definicion.hornos_compatibles):
                    # print(f"      ⛔ [DEBUG] {horno_alt} no compatible con def {cargue.definicion.id_cargue}")
                    continue
                # Verificar cupo en el alternativo
                if contadores[horno_alt] >= limites_hornos.get(horno_alt, 99999):
                    # print(f"      ⛔ [DEBUG] {horno_alt} ya lleno")
                    continue
                # Verificar composición para todas las piezas
                if not all(p.horno_permitido_segun_composicion(horno_alt) for p in piezas_en_cargue):
                    # print(f"      ⛔ [DEBUG] {horno_alt} rechazado por composición")
                    continue

                # Reasignar
                print(f"      🔄 Cargue #{cargue.carro_id} (tipo {cargue.definicion.id_cargue}): "
                      f"{horno} lleno → reasignado a {horno_alt}")
                cargue.horno = horno_alt
                for p in piezas_en_cargue:
                    p.horno_asignado = horno_alt
                cargue.estado = "Programado hoy"
                contadores[horno_alt] += 1
                n_hoy += 1
                reasignado = True
                break

        if not reasignado:
            cargue.estado = "Pendiente"
            n_pendiente += 1

    print(f"   ✅ etiquetar_cargues: {n_hoy} 'Programado hoy' | {n_pendiente} 'Pendiente'")
    for h, cnt in sorted(contadores.items()):
        lim = limites_hornos.get(h, '∞')
        print(f"      {h}: {cnt}/{lim} cargues asignados hoy")


def score_candidato(pieza: "Pieza", horno: str, cargue: "InstanciaCargue") -> float:
    TOC_PESO = {"Negro": 100, "Rojo": 80, "X5": 80, "Amarillo": 40, "Verde": 20, "Cian": 10}
    score = float(TOC_PESO.get(str(pieza.color_toc).strip(), 5))

    if cargue.piezas_asignadas:
        toc_ancla = str(cargue.piezas_asignadas[0].color_toc).strip()
        if str(pieza.color_toc).strip() == toc_ancla:
            score += 25

    score += pieza.set_area * 30
    
    # Desempate por HorasQuietas (Máximo ~100 puntos extra para no desfasar colores muy disparados, pero suficiente para desempatar Area)
    score += min(pieza.horas_quietas, 1000) * 0.1
    
    return score


def _armar_cargues_pass(piezas: list, definiciones_ordenadas: list, inventario_moldes_global: dict, piezas_asignadas_ids: set, ignorar_moldes: bool, start_id: int, respetar_limites: bool = False, limites_hornos: dict = None, contadores_hornos: dict = None) -> list:
    cargues_pass = []

    TOC_ORDEN = {"Negro": 0, "Rojo": 1, "X5": 1, "Amarillo": 2, "Verde": 3, "Cian": 4}
    piezas = sorted(
        piezas,
        key=lambda p: (
            TOC_ORDEN.get(str(p.color_toc).strip() if p.color_toc else "", 5),
            -(p.prioridad or 999),
            -p.set_area,
        )
    )
    
    for i, p_main in enumerate(piezas):
        if p_main.id_pieza in piezas_asignadas_ids:
            continue

        cargue_armado = False
        intentos_horno = 0
        intentos_definicion = 0

        nivel_main = p_main.nivel_agp
        if nivel_main in {5, 6, 7}:
            niveles_compatibles = {nivel_main}
        elif nivel_main in {2, 3, 4}:
            niveles_compatibles = {2, 3, 4}
        else:
            niveles_compatibles = {nivel_main}

        # ── Restricciones de definición de cargue para piezas complejas ────────
        # Se computan una sola vez por pieza (no por opción de horno)
        n_posiciones_requeridas = None   # exactamente N posiciones (Solo)
        n_posiciones_max        = None   # máximo N posiciones (Molde Lleno)
        if getattr(p_main, "es_compleja", False):
            tipo_cargue_c = getattr(p_main, "cargue_tipo_compleja", "Normal") or "Normal"
            if tipo_cargue_c == "Solo":
                n_posiciones_requeridas = 1
            elif tipo_cargue_c == "Molde Lleno / Compañera":
                n_posiciones_max = 3   # cargues de 1, 2 o 3 posiciones (la 2ª debe ser molde lleno)
            # "Normal": sin restricción de número de posiciones

        for opcion in p_main.opciones_horno:
            horno_cand = opcion["codigo_corto"]

            if respetar_limites and limites_hornos is not None and contadores_hornos is not None:
                if contadores_hornos.get(horno_cand, 0) >= limites_hornos.get(horno_cand, 99999):
                    continue

            if VALIDADOR_RESTRICCIONES:
                if not VALIDADOR_RESTRICCIONES.validar_reglas_hornos(p_main, horno_cand):
                    continue

            if not p_main.horno_permitido_segun_composicion(horno_cand):
                continue

            intentos_horno += 1

            for definicion in definiciones_ordenadas:
                if (definicion.hornos_compatibles and horno_cand not in definicion.hornos_compatibles):
                    continue

                # ── Filtro de tamaño de cargue para piezas complejas ──────────
                if n_posiciones_requeridas is not None:
                    if len(definicion.posiciones_config) != n_posiciones_requeridas:
                        continue
                if n_posiciones_max is not None:
                    if len(definicion.posiciones_config) > n_posiciones_max:
                        continue

                intentos_definicion += 1

                cargue_temp = InstanciaCargue(0, definicion, horno_cand, inventario_moldes_global, ignorar_moldes)
                if not cargue_temp.asignar_pieza(p_main):
                    continue

                piezas_candidatas = [p_main]

                if cargue_temp.esta_completo:
                    cargue_armado = True
                else:
                    # Recolectar todas las candidatas válidas y ordenarlas por score
                    candidatas_validas = []
                    for j in range(i + 1, len(piezas)):
                        p_cand = piezas[j]
                        if p_cand.id_pieza in piezas_asignadas_ids:
                            continue
                        if p_cand.nivel_agp not in niveles_compatibles:
                            continue
                        if not any(op["codigo_corto"] == horno_cand for op in p_cand.opciones_horno):
                            continue
                        if not p_cand.horno_permitido_segun_composicion(horno_cand):
                            continue

                        # ── Validación especial para cargue "Molde Lleno / Compañera" ──
                        # La 2ª pieza (y siguientes) debe ser un molde lleno (^R\d+)
                        # O la compañera natural de p_main (par L/R del mismo Cod_Veh).
                        if (getattr(p_main, "es_compleja", False) and
                                getattr(p_main, "cargue_tipo_compleja", "") == "Molde Lleno / Compañera"):
                            if not (es_molde_lleno(getattr(p_cand, "molde_curvado", None)) or
                                    es_companera(p_main, p_cand, _DF_PIEZAS_COMPLEJAS)):
                                continue

                        sc = score_candidato(p_cand, horno_cand, cargue_temp)
                        candidatas_validas.append((sc, j, p_cand))

                    # Ordenar: score desc, j asc como desempate estable
                    candidatas_validas.sort(key=lambda t: (-t[0], t[1]))

                    for _, _j, p_cand in candidatas_validas:
                        if p_cand.id_pieza in piezas_asignadas_ids:
                            continue
                        if cargue_temp.asignar_pieza(p_cand):
                            piezas_candidatas.append(p_cand)
                            if cargue_temp.esta_completo:
                                cargue_armado = True
                                break

                if cargue_armado:
                    cargue_temp.comprometer_moldes_global()
                    
                    cargue_temp.carro_id = start_id + len(cargues_pass)
                    cargues_pass.append(cargue_temp)

                    if respetar_limites and contadores_hornos is not None:
                        contadores_hornos[horno_cand] = contadores_hornos.get(horno_cand, 0) + 1

                    for p in piezas_candidatas:
                        piezas_asignadas_ids.add(p.id_pieza)
                        p.horno_asignado = horno_cand

                    break

            if cargue_armado:
                break

        if not cargue_armado and not ignorar_moldes:
            if intentos_horno == 0:
                p_main.motivo_no_asignado = "Restricción de composición o modelo de horno"
            elif intentos_definicion == 0:
                p_main.motivo_no_asignado = "Sin forma de cargue compatible disponible"
            else:
                p_main.motivo_no_asignado = "Piezas insuficientes para completar un cargue"
                
    return cargues_pass


def armar_cargues(piezas: list, definiciones: list, df_empalme=None) -> tuple:

    """
    Arma cargues completos respetando restricciones y capacidad diaria.

    Args:
        piezas       : Lista de objetos Pieza listos para armar.
        definiciones : Lista de DefinicionCargue disponibles.
        df_empalme   : DataFrame original con las piezas 05EMPAL (para recalcular
                       disponibilidad real de herramental). Opcional; si no se
                       proporciona se usa el fallback desde molde_disponible de cada Pieza.

    Returns:
        Tuple (cargues_generados, piezas_no_asignadas)
    """
    cargues_generados    = []
    piezas_asignadas_ids = set()
    piezas_pendientes    = []

    limites_hornos    = calcular_limites_capacidad()

    # ── Inventario de herramental: total vs disponible ────────────────────────
    # inventario_herramental_total : stock bruto (CantHerramental), solo referencia.
    # inventario_moldes_global     : disponibles reales = total − en_horno_ahora.
    #                                Es el único que entra a la lógica de cargues.
    # Si algo falla, el fallback usa el molde_disponible pre-calculado de cada Pieza.
    inventario_herramental_total = {}   # {MoldeCurvado: CantHerramental}
    inventario_moldes_global     = {}   # {MoldeCurvado: disponible = total − en_horno}
    try:
        if df_empalme is not None and not df_empalme.empty:
            # 1. Construir total bruto (CantHerramental) — máximo valor visto por molde
            for _, row in df_empalme.iterrows():
                molde = row.get("MoldeCurvado")
                cant  = row.get("CantHerramental", 0)
                if pd.notna(molde) and str(molde).strip():
                    molde_key = str(molde).strip()
                    cant_int  = int(cant) if pd.notna(cant) else 0
                    # CantHerramental es la misma para todas las filas del mismo molde
                    if molde_key not in inventario_herramental_total:
                        inventario_herramental_total[molde_key] = cant_int

            # 2. Consultar qué piezas están físicamente en horno ahora
            print("\n   - Consultando herramentales ocupados en horno (06CURVAD/ENTH+CURV)...")
            df_en_horno = obtener_piezas_en_horno()

            # 3. Calcular disponibles = total − en_horno  (función ya existente)
            disponibilidades = calcular_disponibilidad_molde(df_empalme, df_en_horno)

            # Convertir lista a dict; si un molde aparece varias veces tomamos el mínimo
            for idx, (_, row) in enumerate(df_empalme.iterrows()):
                molde = row.get("MoldeCurvado")
                if pd.notna(molde) and str(molde).strip():
                    molde_key = str(molde).strip()
                    disp = disponibilidades[idx]
                    if molde_key not in inventario_moldes_global:
                        inventario_moldes_global[molde_key] = disp
                    else:
                        inventario_moldes_global[molde_key] = min(inventario_moldes_global[molde_key], disp)

            print(f"   OK - Herramental total   : {len(inventario_herramental_total)} moldes distintos")
            print(f"   OK - Herramental disponible (total − en horno): {len(inventario_moldes_global)} moldes")
            # Mostrar detalle de los que tienen restricción real
            restringidos = {m: (inventario_herramental_total.get(m, '?'), d)
                            for m, d in inventario_moldes_global.items()
                            if d < inventario_herramental_total.get(m, d + 1)}
            if restringidos:
                print(f"   INFO - Moldes con herramentales ocupados en horno ahora:")
                for m, (total, disp) in sorted(restringidos.items()):
                    print(f"      {m}: total={total}  disponibles={disp}  en_horno={total - disp}")
        else:
            raise ValueError("df_empalme no disponible — usando fallback")

    except Exception as e_inv:
        print(f"   WARNING - Fallback inventario moldes: {e_inv}")
        inventario_herramental_total = {}
        inventario_moldes_global     = {}
        for p in piezas:
            if p.molde_curvado and p.molde_curvado not in inventario_moldes_global:
                cant = getattr(p, "molde_disponible", 9999)  # molde_disponible ya es el disponible en fallback
                inventario_herramental_total[p.molde_curvado] = cant
                inventario_moldes_global[p.molde_curvado]     = cant

    print(f"\nIniciando armado de cargues...")
    print(f"Total piezas a procesar       : {len(piezas)}")
    print(f"Moldes distintos en inventario: {len(inventario_moldes_global)}")

    # Snapshot del disponible ANTES de que el armado consuma herramentales.
    # Este valor es el que se muestra en UI (CantHerramental − en_horno_ahora),
    # sin descontar lo que los cargues generados van a usar.
    inventario_disponible_display = dict(inventario_moldes_global)

    definiciones_ordenadas = sorted(
        definiciones, key=lambda d: len(d.posiciones_config), reverse=True
    )

    cargues_generados = []
    piezas_asignadas_ids = set()
    contadores_hoy = defaultdict(int)

    # PASADA 1: Respetando Moldes y Respetando Límites Diarios (Cargues para HOY, forzando balanceo natural)
    cargues_p1 = _armar_cargues_pass(
        piezas, definiciones_ordenadas, inventario_moldes_global, piezas_asignadas_ids,
        ignorar_moldes=False, start_id=1,
        respetar_limites=True, limites_hornos=limites_hornos, contadores_hornos=contadores_hoy
    )
    cargues_generados.extend(cargues_p1)
    
    # PASADA 2: Respetando Moldes pero Ignorando Límites (Cargues para MAÑANA / PENDIENTE)
    cargues_p2 = _armar_cargues_pass(
        piezas, definiciones_ordenadas, inventario_moldes_global, piezas_asignadas_ids,
        ignorar_moldes=False, start_id=1 + len(cargues_generados)
    )
    for c in cargues_p2:
        cargues_generados.append(c)

    # PASADA 3: Ignorando Moldes (Tratando de armar cargues "Falta Molde" con sobras de fases anteriores)
    cargues_p3 = _armar_cargues_pass(
        piezas, definiciones_ordenadas, inventario_moldes_global, piezas_asignadas_ids,
        ignorar_moldes=True, start_id=1 + len(cargues_generados)
    )
    for c in cargues_p3:
        c.estado = "Falta Molde"
        cargues_generados.append(c)

    # Post-proceso: etiquetar cargues según capacidad diaria (ignora a los 'Falta Molde')
    # Esto sigue siendo útil para marcar `cargues_p1` como "Programado hoy" y `cargues_p2` como "Pendiente".
    etiquetar_cargues(cargues_generados, limites_hornos)

    # Armar lista de piezas no asignadas
    piezas_no_asignadas = [p for p in piezas if p.id_pieza not in piezas_asignadas_ids]


    # Resumen por horno
    from collections import Counter
    dist_hornos = Counter(c.horno for c in cargues_generados)
    print(f"\n{'=' * 60}")
    print(f"RESUMEN: {len(cargues_generados)} cargues generados")
    print(f"   Piezas asignadas  : {len(piezas_asignadas_ids)}/{len(piezas)}")
    print(f"   Piezas pendientes : {len(piezas_no_asignadas)}")
    setarea_total = sum(c.total_set_area for c in cargues_generados)
    print(f"   SetArea total día : {setarea_total:.3f} m²")
    if dist_hornos:
        print(f"   Distribución por horno:")
        for h, count in sorted(dist_hornos.items()):
            limite = limites_hornos.get(h, '?')
            print(f"      {h:>4}: {count:>3} cargues   (límite: {limite})")
    print(f"{'=' * 60}")

    return cargues_generados, piezas_no_asignadas, inventario_herramental_total, inventario_disponible_display


# ============================================================================
# FUNCIÓN PÚBLICA PARA LA WEB
# ============================================================================

def ejecutar_armado(excluded_ordenes: set = None) -> dict:
    """
    Punto de entrada público para el servicio web.

    Args:
        excluded_ordenes: Conjunto de órdenes (str) a excluir del armado.
                          Se usa para implementar rechazos manuales de cargue.

    Ejecuta el flujo completo:
        1. Inicializa el sistema de configuración Excel
        2. Carga datos SQL + Excel
        3. Filtra piezas excluidas (si aplica)
        4. Arma los cargues
        5. Devuelve resultados como dict JSON-serializable

    Returns:
        Dict con:
            - cargues: lista de cargues generados
            - piezas_pendientes: piezas que no cabieron por capacidad
            - piezas_no_asignadas: piezas que no formaron cargue completo
            - resumen: estadísticas del resultado
            - modo_validacion: 'HIBRIDO' o 'SOLO_HARDCODED'
            - timestamp: fecha/hora de ejecución
    Raises:
        RuntimeError si hay errores fatales de datos.
    """
    excluded_ordenes = set(str(o) for o in excluded_ordenes) if excluded_ordenes else set()
    global CONFIG_RESTRICCIONES, VALIDADOR_RESTRICCIONES, _DF_PIEZAS_COMPLEJAS

    timestamp = datetime.now().isoformat()
    modo_validacion = "SOLO_HARDCODED"

    # ── Cargar Excel de piezas complejas (una vez por ejecución) ─────────────
    print("\nCargando Excel de piezas complejas...")
    _DF_PIEZAS_COMPLEJAS = cargar_piezas_complejas()
    if _DF_PIEZAS_COMPLEJAS.empty:
        print("   ⚠️  Sin datos de piezas complejas → todas las piezas seguirán flujo normal")
    else:
        print(f"   ✅ Piezas complejas disponibles: {len(_DF_PIEZAS_COMPLEJAS)} registros")

    # Inicializar sistema de configuración Excel
    if USAR_SISTEMA_CONFIG:
        try:
            CONFIG_RESTRICCIONES = ConfiguracionRestricciones(
                RESTRICCIONES_PATH, debug_mode=False
            )
            if CONFIG_RESTRICCIONES.cargar():
                VALIDADOR_RESTRICCIONES = ValidadorRestricciones(
                    CONFIG_RESTRICCIONES, debug_mode=False
                )
                modo_validacion = "HIBRIDO"
                print("✅ Sistema de configuración Excel: ACTIVO (modo híbrido)")
            else:
                print("⚠️  Error al cargar Excel de configuración → usando solo hardcoded")
                CONFIG_RESTRICCIONES    = None
                VALIDADOR_RESTRICCIONES = None
        except Exception as e:
            print(f"⚠️  Error init config: {e} → usando solo hardcoded")
            CONFIG_RESTRICCIONES    = None
            VALIDADOR_RESTRICCIONES = None
    else:
        print("ℹ️  Sistema de configuración Excel no disponible → usando solo hardcoded")

    # Cargar datos
    piezas, definiciones, df_empalme, df_proyeccion = cargar_datos_reales()

    # Filtrar piezas excluidas (rechazos manuales)
    if excluded_ordenes:
        n_antes = len(piezas)
        piezas = [p for p in piezas if str(p.id_pieza) not in excluded_ordenes]
        print(f"ℹ️  Exclusiones aplicadas: {n_antes - len(piezas)} piezas excluidas ({len(excluded_ordenes)} órdenes en lista)")

    # Armar cargues
    cargues_generados, piezas_no_asignadas, inv_total, inv_disp = armar_cargues(
        piezas, definiciones, df_empalme=df_empalme
    )

    # Serializar resultados: "Programado hoy" primero, luego "Pendiente"
    cargues_json = sorted(
        [c.to_dict() for c in cargues_generados],
        key=lambda c: (0 if c["estado"] == "Programado hoy" else 1, c["carro_id"])
    )

    no_asignadas_json = [
        {
            "orden":    str(p.id_pieza),
            "tipo":     p.tipo_pieza_completo or "N/A",
            "nivel":    p.nivel_agp,
            "set_area": round(p.set_area, 4),
            "color_toc": str(p.color_toc) if p.color_toc else "N/A",
            "vehiculo":  str(p.vehiculo) if p.vehiculo else "N/A",
            "molde_curvado": p.molde_curvado or "N/A",
            "composicion": p.obtener_tipo_composicion() or "N/A",
            "motivo":   getattr(p, "motivo_no_asignado", "Piezas insuficientes para completar un cargue"),
            "hornos_validos": [
                op["codigo_corto"]
                for op in p.opciones_horno
                if op["espacio"] == "Espacio suficiente"
            ],
        }
        for p in piezas_no_asignadas
    ]

    n_cargues_hoy = sum(1 for c in cargues_json if c["estado"] == "Programado hoy")
    n_futuros     = sum(1 for c in cargues_json if c["estado"] == "Pendiente")
    resumen = {
        "total_piezas":            len(piezas),
        "piezas_asignadas":        len(piezas) - len(piezas_no_asignadas),
        "cargues_generados":       len(cargues_generados),
        "cargues_hoy":             n_cargues_hoy,
        "cargues_futuros":         n_futuros,
        "piezas_sin_asignar":      len(piezas_no_asignadas),
        "set_area_total":          round(sum(c["total_set_area"] for c in cargues_json), 4),
        "hornos_usados":           list({c["horno"] for c in cargues_json}),
    }

    return {
        "timestamp":          timestamp,
        "modo_validacion":    modo_validacion,
        "resumen":            resumen,
        "cargues":            cargues_json,
        "piezas_no_asignadas": no_asignadas_json,
        "inventario_moldes": {
            molde: {"total": inv_total.get(molde, disp), "disponible": disp}
            for molde, disp in inv_disp.items()
        },
    }
