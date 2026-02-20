# -*- coding: utf-8 -*-
"""
Prioridad de Piezas - Módulo de Datos y Priorización
=====================================================
Responsable de:
    - Conectar con SQL Server (Calendario AGP y SAP) para obtener piezas
    - Cargar tablas de referencia Excel (hornos, ZFERs complejos, tamaños)
    - Calcular prioridades de piezas (ColorTOC + HorasQuietas + SetArea)
    - Determinar opciones de horno para cada pieza
    - Validar espacio de piezas en hornos

Conexiones (via DatabaseService de la web):
    - db_configs.calendario  : CalendarioAGP (TCAL_CALENDARIO_COLOMBIA_DIRECT)
    - db_configs.zfer        : DB_COL_SAP    (ODATA_ZFER_BOM via Consulta_Formula.sql)

Recursos Excel (en xlsx_db/ junto a este módulo):
    - TablasVista_PrioridadHornos.xlsx
        · XLS_PZHORNOS      : Reglas de asignación de horno por tipo/nivel/molde
        · XLS_ZFERCOMPLEJOS : ZFERs con asignación especial de horno
        · XLS_TAMANO_HORNOS : Dimensiones máximas por horno
"""

import os
from datetime import datetime

import numpy as np
import pandas as pd

# ── Web-app DB layer ──────────────────────────────────────────────────────────
from backend.config import db_configs
from backend.services.database_service import get_database_service


# ============================================================================
# HELPER: SQL execution via web DatabaseService
# ============================================================================

def _exec_sql(query: str, db_config) -> pd.DataFrame:
    """Ejecuta query SQL usando DatabaseService de la web."""
    svc = get_database_service()
    return svc.execute_query(query, db_config)


# ============================================================================
# CONSULTAS SQL
# ============================================================================

def obtener_datos_sql() -> pd.DataFrame:
    """
    Obtiene piezas aprobadas del calendario AGP.

    Filtra por:
        - Puestodetrabajo: incluye 05EMPAL y puestos anteriores (para proyección)
        - LlegoAlmacen = '0'  (no entregadas)
        - PlanCurve = 'CURVE'
        - TIPO_NOTIFI = 'APROBADO'

    Returns:
        DataFrame con columnas del calendario, o None si hay error de conexión.
    """
    query = """
        SELECT
            [Orden], [ZFER], [ColorTOC], [HorasQuietas],
            [CodTipoPieza], [Vehiculo], [Cliente], [NivelAGP],
            [SteelPlus], [Mercado], [MoldeCurvado], [CantHerramental],
            [Familia], [TipoPieza], [Puestodetrabajo], [TIPO_NOTIFI], [KeyModel],
            [Alto], [Largo], [Area], [LlegoAlmacen],
            [FechaCompromisoGenesis], [PlanCurve]
        FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
        WHERE [Puestodetrabajo] = '05EMPAL'
          AND [LlegoAlmacen] = '0'
          AND [PlanCurve] = 'CURVE'
          AND [TIPO_NOTIFI] = 'APROBADO'
    """
    try:
        df = _exec_sql(query, db_configs.calendario)
        return df
    except Exception as e:
        print(f"Error al conectar con SQL Server (Calendario): {e}")
        return None


def obtener_formulas_sql() -> pd.DataFrame:
    """
    Obtiene la composición de vidrio por ZFER desde SAP (DB_COL_SAP).

    Lee la query desde Consulta_Formula.sql (mismo directorio que este módulo).

    Returns:
        DataFrame con columnas [MATERIAL, ESPESORES_CONCAT, TIPOS_CONCAT, POSICIONES_CONCAT],
        o None si hay error.
    """
    try:
        script_dir    = os.path.dirname(os.path.abspath(__file__))
        consulta_path = os.path.join(script_dir, "Consulta_Formula.sql")
        with open(consulta_path, "r") as f:
            query = f.read()

        print("   Conectando a SAP...")
        df = _exec_sql(query, db_configs.zfer)
        print(f"   OK - Fórmulas obtenidas: {len(df)} registros")
        return df
    except Exception as e:
        print(f"Error al obtener fórmulas de SAP: {e}")
        return None


# ============================================================================
# CARGA DE ARCHIVOS EXCEL
# ============================================================================

def cargar_archivos_excel():
    """
    Carga las hojas de referencia desde TablasVista_PrioridadHornos.xlsx.

    Returns:
        Tuple (xls_pzhornos, xls_zfercomplejos, xls_tamano_hornos)
        Retorna (None, None, None) si hay error.
    """
    try:
        script_dir    = os.path.dirname(os.path.abspath(__file__))
        archivo_excel = os.path.join(script_dir, "xlsx_db", "TablasVista_PrioridadHornos.xlsx")

        xls_pzhornos      = pd.read_excel(archivo_excel, sheet_name="XLS_PZHORNOS")
        xls_zfercomplejos = pd.read_excel(archivo_excel, sheet_name="XLS_ZFERCOMPLEJOS")
        xls_tamano_hornos = pd.read_excel(archivo_excel, sheet_name="XLS_TAMANO_HORNOS")

        # ── Normalización de tipos (FIX: evita fallos de comparación int vs float) ──
        # XLS_PZHORNOS: Nivel debe ser int para coincidir con NivelAGP_Numerico
        if "Nivel" in xls_pzhornos.columns:
            xls_pzhornos["Nivel"] = (
                pd.to_numeric(xls_pzhornos["Nivel"], errors="coerce")
                .fillna(0).astype(int)
            )
        # XLS_PZHORNOS: columnas de opción — solo strip en valores no nulos (preservar NaN)
        opcion_cols = [c for c in xls_pzhornos.columns if str(c).startswith("Opcion_")]
        for col in opcion_cols:
            xls_pzhornos[col] = xls_pzhornos[col].where(
                xls_pzhornos[col].isna(), xls_pzhornos[col].astype(str).str.strip()
            )

        # XLS_ZFERCOMPLEJOS: Zfer debe ser string limpio para el merge con ZFER del calendario
        if "Zfer" in xls_zfercomplejos.columns:
            xls_zfercomplejos["Zfer"] = xls_zfercomplejos["Zfer"].astype(str).str.strip()
        opcion_cols_zfer = [c for c in xls_zfercomplejos.columns if str(c).startswith("Opcion_")]
        for col in opcion_cols_zfer:
            xls_zfercomplejos[col] = xls_zfercomplejos[col].where(
                xls_zfercomplejos[col].isna(), xls_zfercomplejos[col].astype(str).str.strip()
            )

        # XLS_TAMANO_HORNOS: normalizar nombres de columna y tipos
        if "Horno" in xls_tamano_hornos.columns:
            xls_tamano_hornos["Horno"] = xls_tamano_hornos["Horno"].astype(str).str.strip()
        # El Excel puede tener "Ancho (mm)" y "Largo (mm)" en vez de "Ancho" y "Largo"
        xls_tamano_hornos.rename(columns={
            "Ancho (mm)": "Ancho",
            "Largo (mm)": "Largo",
            "ancho (mm)": "Ancho",
            "largo (mm)": "Largo",
        }, inplace=True)
        # Asegurar tipos numéricos en las dimensiones
        for col in ["Ancho", "Largo"]:
            if col in xls_tamano_hornos.columns:
                xls_tamano_hornos[col] = pd.to_numeric(xls_tamano_hornos[col], errors="coerce").fillna(0)

        print(f"   OK - XLS_PZHORNOS      : {len(xls_pzhornos)} registros")
        print(f"   OK - XLS_ZFERCOMPLEJOS : {len(xls_zfercomplejos)} registros")
        print(f"   OK - XLS_TAMANO_HORNOS : {len(xls_tamano_hornos)} registros")
        niveles_disponibles = sorted(xls_pzhornos["Nivel"].unique().tolist()) if "Nivel" in xls_pzhornos.columns else []
        print(f"   INFO - Niveles en XLS_PZHORNOS: {niveles_disponibles}")
        return xls_pzhornos, xls_zfercomplejos, xls_tamano_hornos

    except Exception as e:
        print(f"Error al cargar TablasVista_PrioridadHornos.xlsx: {e}")
        return None, None, None


def cargar_cargues_posibles(archivo: str = "Cargues_Posibles.xlsx") -> list:
    """
    Carga cargues históricos desde un Excel simple (uso opcional/legacy).

    Formato esperado del Excel:
        | ID_Cargue | Horno (o Hornos_Compatibles) | Tipo_Pieza_1 | Cant_1 | ...

    Returns:
        Lista de dicts {id_cargue, horno, piezas: [{tipo_pieza, cantidad}]}
    """
    try:
        df = pd.read_excel(archivo)
        cargues = []

        for _, row in df.iterrows():
            if "Hornos_Compatibles" in df.columns:
                hornos = [h.strip() for h in str(row["Hornos_Compatibles"]).split(",") if h.strip()]
            elif "Horno" in df.columns:
                hornos = [row["Horno"]]
            else:
                print("ERROR: Excel debe tener columna 'Horno' o 'Hornos_Compatibles'")
                return []

            piezas = []
            i = 1
            while f"Tipo_Pieza_{i}" in df.columns:
                tipo_pieza = row.get(f"Tipo_Pieza_{i}")
                cantidad   = row.get(f"Cant_{i}")
                if pd.notna(tipo_pieza) and pd.notna(cantidad) and cantidad > 0:
                    piezas.append({"tipo_pieza": str(tipo_pieza).strip(), "cantidad": int(cantidad)})
                i += 1

            if piezas:
                for horno in hornos:
                    cargues.append({
                        "id_cargue": row["ID_Cargue"],
                        "horno":     horno,
                        "piezas":    piezas.copy(),
                    })

        print(f"   OK - Cargues posibles cargados: {len(cargues)}")
        return cargues

    except FileNotFoundError:
        print(f"WARNING: Archivo '{archivo}' no encontrado.")
        return []
    except Exception as e:
        print(f"Error al cargar cargues: {e}")
        return []


# ============================================================================
# CÁLCULOS DE MOLDE Y DISPONIBILIDAD
# ============================================================================

def determinar_molde(molde_curvado) -> str:
    """
    Determina el tipo de molde a partir del campo MoldeCurvado.

    Returns:
        'Anillo', 'Lleno', o None si no aplica.
    """
    if pd.isna(molde_curvado):
        return None
    molde_str = str(molde_curvado).upper()
    if "ANILLO" in molde_str:
        return "Anillo"
    if "LLENO" in molde_str:
        return "Lleno"
    return None


def calcular_disponibilidad_molde(df_calendario: pd.DataFrame) -> list:
    """
    Calcula la disponibilidad de molde para cada pieza.

    Disponibilidad = CantHerramental - (piezas en CURV o ENTH con mismo molde)

    Returns:
        Lista de valores de disponibilidad, en el mismo orden que df_calendario.
    """
    disponibilidad = []
    for _, row in df_calendario.iterrows():
        moldes_usados = df_calendario[
            df_calendario["KeyModel"].isin(["CURV", "ENTH"])
            & (df_calendario["MoldeCurvado"] == row["MoldeCurvado"])
        ].shape[0]
        disponibilidad.append(row["CantHerramental"] - moldes_usados)
    return disponibilidad


# ============================================================================
# ASIGNACIÓN DE HORNOS
# ============================================================================

def obtener_opcion_horno(row: pd.Series, xls_pzhornos: pd.DataFrame,
                         xls_zfercomplejos: pd.DataFrame, opcion_col: str):
    """
    Determina la opción de horno para una pieza según reglas de negocio.

    Reglas (en orden de precedencia):
        1. Cliente BENTELER → horno por tipo de pieza (WINDSHIELD o Lat)
        2. ZFER complejo    → horno específico desde XLS_ZFERCOMPLEJOS
        3. Cliente BOON EDAM → h10 (Op1) o h2 (Op2)
        4. Piezas pequeñas (≤300×300mm) → h10 (Op1) o h2 (Op2)
        5. WINDSHIELD → horno por nivel AGP
        6. BACKLITE   → horno por nivel AGP
        7. Lateral con molde ANILLO → horno por nivel y molde
        8. Lateral con molde LLENO  → horno por nivel y molde

    Args:
        row        : Fila del DataFrame de calendario
        xls_pzhornos      : Tabla de referencia XLS_PZHORNOS
        xls_zfercomplejos : Tabla de referencia XLS_ZFERCOMPLEJOS
        opcion_col : Columna de opción a calcular ('Opcion_1' … 'Opcion_6')

    Returns:
        Código corto del horno (ej: 'h1', 's2') o None.
    """
    cliente     = str(row["Cliente"]).upper()     if pd.notna(row["Cliente"])     else ""
    tipo_pieza  = str(row["TipoPieza"]).upper()   if pd.notna(row["TipoPieza"])   else ""
    zfer        = row["ZFER"]
    nivel_agp   = row["NivelAGP_Numerico"]
    alto        = row["Alto"]
    largo       = row["Largo"]
    molde       = row["Molde"]

    # Debug: imprimir una sola vez para verificar valores
    if not hasattr(obtener_opcion_horno, "_debug_printed"):
        print(f"\n   DEBUG - Ejemplo de valores:")
        print(f"      Cliente: '{cliente}' | TipoPieza: '{tipo_pieza}' | ZFER: '{zfer}'")
        print(f"      NivelAGP: {nivel_agp} | Molde: '{molde}' | Alto: {alto}, Largo: {largo}")
        print(f"      Niveles en XLS_PZHORNOS: {sorted(xls_pzhornos['Nivel'].dropna().unique().tolist())}")
        obtener_opcion_horno._debug_printed = True

    # Regla 1: BENTELER
    if "BENTELER" in cliente:
        tipo_busqueda = "WINDSHIELD" if "WINDSHIELD" in tipo_pieza else "Lat"
        resultado = xls_pzhornos[
            (xls_pzhornos["Tipo"] == "benteler")
            & (xls_pzhornos["Tipo_pieza"] == tipo_busqueda)
        ]
        if not resultado.empty:
            if opcion_col not in resultado.columns:
                return None
            return resultado.iloc[0][opcion_col] or None

    # Regla 2: ZFER complejo
    resultado_zfer = xls_zfercomplejos[xls_zfercomplejos["Zfer"] == zfer]
    if not resultado_zfer.empty:
        if opcion_col not in resultado_zfer.columns:
            return None
        return resultado_zfer.iloc[0][opcion_col] or None

    # Regla 3: BOON EDAM (solo Op1 y Op2)
    if "BOON EDAM" in cliente:
        if opcion_col == "Opcion_1":
            return "h10"
        if opcion_col == "Opcion_2":
            return "h2"

    # Regla 4: Piezas pequeñas (solo Op1 y Op2)
    if pd.notna(alto) and pd.notna(largo) and alto <= 300 and largo <= 300:
        if opcion_col == "Opcion_1":
            return "h10"
        if opcion_col == "Opcion_2":
            return "h2"

    # Regla 5: WINDSHIELD
    if "WINDSHIELD" in tipo_pieza:
        resultado = xls_pzhornos[
            (xls_pzhornos["Nivel"] == nivel_agp)
            & (xls_pzhornos["Tipo_pieza"] == "WINDSHIELD")
        ]
        if not resultado.empty:
            if opcion_col not in resultado.columns:
                return None
            return resultado.iloc[0][opcion_col] or None

    # Regla 6: BACKLITE
    if "BACKLITE" in tipo_pieza:
        resultado = xls_pzhornos[
            (xls_pzhornos["Nivel"] == nivel_agp)
            & (xls_pzhornos["Tipo_pieza"] == "BACKLITE")
        ]
        if not resultado.empty:
            if opcion_col not in resultado.columns:
                return None
            return resultado.iloc[0][opcion_col] or None

    # Regla 7: Lateral con molde ANILLO
    if molde == "Anillo" and "BACKLITE" not in tipo_pieza and "WINDSHIELD" not in tipo_pieza:
        resultado = xls_pzhornos[
            (xls_pzhornos["Nivel"] == nivel_agp)
            & (xls_pzhornos["Tipo_pieza"] == "Lat")
            & (xls_pzhornos["Molde"] == "Anillo")
        ]
        if not resultado.empty:
            if opcion_col not in resultado.columns:
                return None
            return resultado.iloc[0][opcion_col] or None

    # Regla 8: Lateral con molde LLENO
    if molde == "Lleno" and "BACKLITE" not in tipo_pieza and "WINDSHIELD" not in tipo_pieza:
        resultado = xls_pzhornos[
            (xls_pzhornos["Nivel"] == nivel_agp)
            & (xls_pzhornos["Tipo_pieza"] == "Lat")
            & (xls_pzhornos["Molde"] == "Lleno")
        ]
        if not resultado.empty:
            if opcion_col not in resultado.columns:
                return None
            return resultado.iloc[0][opcion_col] or None

    return None


def validar_espacio_horno(alto: float, largo: float,
                          opcion_horno: str, xls_tamano_hornos: pd.DataFrame):
    """
    Valida si una pieza cabe en el horno especificado.

    Considera orientación normal y rotada 90°.

    Returns:
        'Espacio suficiente', 'Espacio insuficiente', o None si faltan datos.
    """
    if pd.isna(opcion_horno) or pd.isna(alto) or pd.isna(largo):
        return None

    horno_info = xls_tamano_hornos[xls_tamano_hornos["Horno"] == opcion_horno]
    if horno_info.empty:
        return None

    horno_largo = horno_info.iloc[0]["Largo"]
    horno_ancho = horno_info.iloc[0]["Ancho"]

    cabe_normal  = (alto <= horno_largo and largo <= horno_ancho)
    cabe_rotado  = (largo <= horno_largo and alto <= horno_ancho)

    return "Espacio suficiente" if (cabe_normal or cabe_rotado) else "Espacio insuficiente"


# ============================================================================
# CÁLCULO DE PRIORIDADES
# ============================================================================

def calcular_prioridades(df: pd.DataFrame) -> pd.DataFrame:
    """
    Ordena las piezas por prioridad de procesamiento.

    Lógica:
        - Grupo 1 (Críticos): ColorTOC Negro y Rojo → ordenados por HorasQuietas DESC
        - Grupo 2 (Relleno) : Resto → ordenados por SetArea DESC para maximizar ocupación

    Args:
        df: DataFrame con columnas ColorTOC, HorasQuietas, SetArea.

    Returns:
        DataFrame ordenado con columna 'Prioridad' (1 = más urgente).
    """
    if df is None or df.empty:
        return df

    # -------------------------------------------------------------------------
    # REGLA DE NEGOCIO: ASIGNACIÓN DE COLOR TOC PARA BMW X5 / BENTELER
    # Si Familia dice "X5", ColorTOC = 'X5'
    # (Manteniendo compatibilidad con la regla anterior por si acaso)
    # -------------------------------------------------------------------------
    
    # 1. Por columna Familia (Prioridad 1)
    if "Familia" in df.columns:
        mask_familia_x5 = df["Familia"].fillna("").str.upper().str.contains("X5")
        if mask_familia_x5.any():
            df.loc[mask_familia_x5, "ColorTOC"] = "X5"
            print(f"ℹ️  [Familia=X5] {mask_familia_x5.sum()} piezas marcadas como TOC 'X5'")

    # 2. Por Vehículo+Cliente+Mercado (Fallback/Complementario)
    mask_x5_legacy = (
        (df["Vehiculo"].fillna("").str.upper().str.contains("BMW X5")) &
        (df["Cliente"].fillna("").str.upper().str.contains("BENTELER")) &
        (df["Mercado"].fillna("").str.upper().str.contains("BENTELER"))
    )
    
    # Solo aplicar donde no sea ya X5 (o simplemente sobrescribir/reafirmar)
    # Si la familia ya lo cubrió, esto no hará daño.
    if mask_x5_legacy.any():
        df.loc[mask_x5_legacy, "ColorTOC"] = "X5"

    # -------------------------------------------------------------------------
    # Mapeo de prioridades
    # -------------------------------------------------------------------------
    # X5 se trata con prioridad propia (ej. entre Verde y Cian, o similar a uno existente?)
    # El usuario pidió color morado claro para X5. 
    # En prioridad numérica: Negro(1) > Rojo(2) > Amarillo(3) > Verde(4) > Cian(5)
    # Asumiremos X5 como prioridad alta o media? 
    # Si es "TOC", usualmente es crítico. Lo pondremos con prioridad especial 2.5 (entre Rojo y Amarillo)
    # o simplemente mapearlo.
    # ACTUALIZACIÓN: El usuario solo pidió visualización color morado.
    # Para ordenamiento, el diccionario necesita 'X5'.
    
    color_orden = {
        "Negro": 1, 
        "Rojo": 2, 
        "X5": 2,       # X5 se considera crítico al nivel de Rojo/Negro? O intermedio? Asumimos crítico (2)
        "Amarillo": 3, 
        "Verde": 4, 
        "Cian": 5
    }
    
    # Mapear ColorTOC a numérico. 
    # Nota: Si ColorTOC es 'X5', usará el valor 2. 
    # Si hay valores no mapeados (ej. N/A), fillna(6).
    df["ColorOrden"] = df["ColorTOC"].map(color_orden).fillna(6)

    df_criticos = df[df["ColorOrden"] <= 2].copy()
    df_relleno  = df[df["ColorOrden"] >  2].copy()

    df_criticos = df_criticos.sort_values(
        by=["ColorOrden", "HorasQuietas"], ascending=[True, False]
    )
    df_relleno = df_relleno.sort_values(
        by=["SetArea", "ColorOrden", "HorasQuietas"], ascending=[False, True, False]
    )

    df_ordenado = pd.concat([df_criticos, df_relleno]).reset_index(drop=True)
    df_ordenado["Prioridad"] = range(1, len(df_ordenado) + 1)
    df_ordenado.drop("ColorOrden", axis=1, inplace=True)

    return df_ordenado
