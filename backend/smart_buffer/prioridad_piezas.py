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
        - Puestodetrabajo = '05EMPAL'
        - LlegoAlmacen = 0
        - TIPO_NOTIFI = 'APROBADO'

    CodVehiculo no está en VW_PRIORIDAD_HORNOS, por lo que se obtiene
    directamente de TCAL_CALENDARIO_COLOMBIA_DIRECT y se mergea por Orden.

    Returns:
        DataFrame con columnas del calendario + CodVehiculo, o None si hay error.
    """
    query_principal = """
        SELECT
            [Orden], [ZFER], [ColorTOC], [HorasQuietas],
            [CodTipoPieza], [Vehiculo], [Cliente], [NivelAGP],
            [SteelPlus], [Mercado], [MoldeCurvado], [CantHerramental],
            [Disponibilidad_Molde],
            [TipoPieza], [Puestodetrabajo], [TIPO_NOTIFI], [KeyModel],
            [Alto], [Largo], [Area], [LlegoAlmacen],
            [FechaCompromisoGenesis]
        FROM [dbo].[VW_PRIORIDAD_HORNOS]
        WHERE [Puestodetrabajo] = '05EMPAL'
          AND [LlegoAlmacen] = 0
          AND [TIPO_NOTIFI] = 'APROBADO'
    """
    query_cod_vehiculo = """
        SELECT [Orden], MAX([CodVehiculo]) as CodVehiculo, MAX([FechaRegistro]) as FechaRegistro
        FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
        GROUP BY [Orden]
    """
    try:
        df = _exec_sql(query_principal, db_configs.calendario)
    except Exception as e:
        print(f"Error al conectar con SQL Server (Calendario): {e}")
        return None

    # Complementar con CodVehiculo y FechaRegistro desde la tabla base del calendario
    try:
        df_cod = _exec_sql(query_cod_vehiculo, db_configs.calendario)
        if df_cod is not None and not df_cod.empty:
            df_cod["Orden"] = df_cod["Orden"].astype(str).str.strip()
            df["Orden"]     = df["Orden"].astype(str).str.strip()
            df = df.merge(df_cod[["Orden", "CodVehiculo", "FechaRegistro"]], on="Orden", how="left")
            n_ok = df["CodVehiculo"].notna().sum()
            print(f"   ✅ CodVehiculo enriquecido desde tabla base: {n_ok}/{len(df)} filas")
        else:
            df["CodVehiculo"] = None
            print("   ⚠️  Sin datos de CodVehiculo en tabla base")
    except Exception as e_cod:
        df["CodVehiculo"] = None
        print(f"   ⚠️  No se pudo obtener CodVehiculo: {e_cod}")

    return df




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


def obtener_piezas_en_horno() -> pd.DataFrame:
    """
    Devuelve las piezas que están físicamente dentro de un horno ahora mismo.

    Filtro: Puestodetrabajo = '06CURVAD'  AND  KeyModel IN ('ENTH', 'CURV')
    en la tabla dbo.TCAL_CALENDARIO_COLOMBIA_DIRECT.

    Returns:
        DataFrame con al menos las columnas [MoldeCurvado, Orden].
        Si la consulta falla, devuelve un DataFrame vacío (sin lanzar excepción).
    """
    query = """
        SELECT [Orden], [MoldeCurvado]
        FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
        WHERE [Puestodetrabajo] = '06CURVAD'
          AND [KeyModel] IN ('ENTH', 'CURV')
    """
    try:
        df = _exec_sql(query, db_configs.calendario)
        if df is None:
            df = pd.DataFrame(columns=["Orden", "MoldeCurvado"])
        else:
            df = df[df["MoldeCurvado"].notna()].copy()
            df["MoldeCurvado"] = df["MoldeCurvado"].astype(str).str.strip()
        print(f"   OK - Piezas en horno ahora (06CURVAD/ENTH+CURV): {len(df)} registros")
        return df
    except Exception as e:
        print(f"   WARNING - No se pudo obtener piezas en horno: {e}")
        return pd.DataFrame(columns=["Orden", "MoldeCurvado"])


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


def calcular_disponibilidad_molde(df_empalme: pd.DataFrame,
                                   df_curvando: pd.DataFrame) -> list:
    """
    Calcula la disponibilidad real de molde para cada pieza en empalme.

    Fórmula:
        Disponibilidad(molde) = CantHerramental - piezas_en_curvado_con_mismo_molde

    Para contar los moldes en uso se usa `df_curvando`, que contiene piezas
    reales en 06CURVAD con KeyModel en ('CURV', 'ENTH'). NO se usa el propio
    df_empalme, ya que esas piezas aún no están en el horno.

    Args:
        df_empalme  : DataFrame principal con piezas en 05EMPAL (las que se van a armar).
        df_curvando : DataFrame con piezas en 06CURVAD/CURV+ENTH (moldes actualmente ocupados).

    Returns:
        Lista de valores de disponibilidad, en el mismo orden que df_empalme.
    """
    # Pre-calcular: cuántos herramentales están ocupados por cada MoldeCurvado
    moldes_en_uso: dict = {}
    if df_curvando is not None and not df_curvando.empty:
        moldes_en_uso = (
            df_curvando.groupby("MoldeCurvado")["Orden"]
            .count()
            .to_dict()
        )

    disponibilidad = []
    for _, row in df_empalme.iterrows():
        molde = row.get("MoldeCurvado")
        cant  = row.get("CantHerramental", 0)
        if pd.isna(cant):
            cant = 0
        cant = int(cant)

        if pd.isna(molde) or not molde:
            # Sin molde definido: disponibilidad = CantHerramental (sin restricción)
            disponibilidad.append(cant)
        else:
            usados = moldes_en_uso.get(str(molde).strip(), 0)
            disponibilidad.append(cant - usados)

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
# OVERRIDE DE HORNOS POR ZFER (dbo.CAL_App_HornosPorZFER)
# ============================================================================

def obtener_hornos_por_zfer() -> dict:
    """
    Lee la tabla dbo.CAL_App_HornosPorZFER del calendario y devuelve un dict
    con la asignación de hornos manual por ZFER.

    Hace auto-descubrimiento de nombres de columna (no asume nombres exactos).
    Si un ZFER aparece varias veces, se toma el registro con UltimoCambio más reciente.

    Returns:
        dict { zfer_str → {"primer": str|None, "segundo": str|None} }
        o dict vacío si la tabla no existe / error de conexión.
    """
    try:
        # Leer toda la tabla sin asumir nombres de columna
        df = _exec_sql(
            "SELECT * FROM [dbo].[CAL_App_HornosPorZFER]",
            db_configs.calendario
        )
        if df is None or df.empty:
            print("   INFO - CAL_App_HornosPorZFER: tabla vacía o sin registros.")
            return {}

        # ── Auto-descubrimiento de columnas ───────────────────────────────────
        cols = {c.upper(): c for c in df.columns}   # upper→real_name
        print(f"   INFO - CAL_App_HornosPorZFER columnas detectadas: {list(df.columns)}")

        def _find_col(*keywords) -> str | None:
            """Devuelve el nombre real de la primera columna que contiene alguna keyword."""
            for kw in keywords:
                for up, real in cols.items():
                    if kw.upper() in up:
                        return real
            return None

        col_zfer    = _find_col("ZFER")
        col_primer  = _find_col("PRIMER", "PRIMERA", "OPCION1", "OPCION_1", "OPC1")
        col_segundo = _find_col("SEGUND", "SEGUNDA", "OPCION2", "OPCION_2", "OPC2")
        col_fecha   = _find_col("ULTIMO", "FECHA", "CAMBIO", "MODIFIED", "UPDATE")

        print(
            f"   INFO - Mapeo de columnas → "
            f"ZFER='{col_zfer}'  Primer='{col_primer}'  "
            f"Segundo='{col_segundo}'  Fecha='{col_fecha}'"
        )

        if not col_zfer or not col_primer:
            print("   WARNING - No se encontraron columnas ZFER y/o PrimerOpcion en CAL_App_HornosPorZFER.")
            return {}

        # ── Normalizar y deduplicar ───────────────────────────────────────────
        df[col_zfer] = df[col_zfer].astype(str).str.strip()
        df = df[df[col_zfer].str.len() > 0]   # descartar ZFERs vacíos

        if col_fecha:
            df[col_fecha] = pd.to_datetime(df[col_fecha], errors="coerce")
            df = df.sort_values(col_fecha, ascending=False)

        df = df.drop_duplicates(subset=[col_zfer], keep="first")

        # ── Construir override_map ────────────────────────────────────────────
        override_map = {}
        for _, row in df.iterrows():
            primer  = str(row[col_primer]).strip()  if pd.notna(row[col_primer])  and str(row[col_primer]).strip()  not in ("", "nan", "None") else None
            segundo = (
                str(row[col_segundo]).strip()
                if col_segundo and pd.notna(row[col_segundo]) and str(row[col_segundo]).strip() not in ("", "nan", "None")
                else None
            )
            if primer or segundo:
                override_map[row[col_zfer]] = {"primer": primer, "segundo": segundo}

        print(f"   OK - CAL_App_HornosPorZFER: {len(override_map)} ZFERs con asignación manual cargados")
        return override_map

    except Exception as e:
        print(f"   WARNING - No se pudo leer CAL_App_HornosPorZFER: {e}")
        return {}


def aplicar_override_hornos_db(df: pd.DataFrame, override_map: dict) -> pd.DataFrame:
    """
    Aplica el override de opciones de horno para los ZFERs que aparecen en override_map.

    Lógica por fila:
        1. Si el ZFER NO está en override_map → sin cambio.
        2. Si está → construir lista deduplicada:
               a. Empezar con [PrimerOpcion, SegundaOpcion] de la DB (omitir None)
               b. Recorrer Opcion_1..6 anteriores en orden;
                  agregar solo las que NO están ya en la lista
        3. Escribir la lista resultante en Opcion_1..6 (rellenar con None si sobran posiciones)

    Args:
        df          : DataFrame de calendario con columnas Opcion_1..6 ya calculadas.
        override_map: Resultado de obtener_hornos_por_zfer().

    Returns:
        DataFrame modificado in-place (también devuelto por comodidad).
    """
    if not override_map:
        return df

    cambios_totales = 0

    for idx, row in df.iterrows():
        zfer = str(row.get("ZFER", "")).strip()
        if zfer not in override_map:
            continue

        db_entry = override_map[zfer]
        primer   = db_entry["primer"]
        segundo  = db_entry["segundo"]

        # Opciones anteriores (Opcion_1..6), en orden, sin NaN/None
        anteriores = []
        for i in range(1, 7):
            val = row.get(f"Opcion_{i}")
            if pd.notna(val) and str(val).strip() not in ("", "nan", "None"):
                anteriores.append(str(val).strip())

        # Construir lista deduplicada: DB primero, luego anteriores no repetidas
        nueva_lista: list[str | None] = []
        seen = set()

        for horno in ([primer, segundo] if segundo else [primer]):
            if horno and horno not in seen:
                nueva_lista.append(horno)
                seen.add(horno)

        for horno in anteriores:
            if horno not in seen:
                nueva_lista.append(horno)
                seen.add(horno)

        # Pad hasta 6 con None
        while len(nueva_lista) < 6:
            nueva_lista.append(None)

        # ¿Hubo cambio efectivo?
        anterior_repr = anteriores[:2]
        nueva_repr    = [h for h in nueva_lista[:2] if h]
        if anterior_repr != nueva_repr:
            print(
                f"   [OVERRIDE ZFER {zfer}] "
                f"Op1={nueva_lista[0]} Op2={nueva_lista[1]} "
                f"(antes: Op1={anteriores[0] if anteriores else 'N/A'} "
                f"Op2={anteriores[1] if len(anteriores) > 1 else 'N/A'})"
            )
            cambios_totales += 1

        # Escribir al DataFrame
        for i, val in enumerate(nueva_lista, start=1):
            df.at[idx, f"Opcion_{i}"] = val

    if cambios_totales > 0:
        print(f"   OK - Override aplicado a {cambios_totales} piezas desde CAL_App_HornosPorZFER")
    else:
        print("   INFO - Override ZFER: ningún cambio efectivo (ZFERs presentes coinciden con reglas actuales)")

    return df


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
    # (Manteniendo compatibilidad con la regla anterior por si acaso)
    # -------------------------------------------------------------------------
    
    # 1. Por Vehículo+Cliente+Mercado (Única regla válida según definición estricta)
    mask_x5_legacy = (
        (df["Vehiculo"].fillna("").str.upper().str.contains("BMW X5")) &
        (df["Cliente"].fillna("").str.upper().str.contains("BENTELER DE MEXICO SA DE CV")) &
        (df["Mercado"].fillna("").str.upper().str.contains("BENTELER"))
    )
    
    if mask_x5_legacy.any():
        df.loc[mask_x5_legacy, "ColorTOC"] = "X5"
        print(f"ℹ️  [X5 Estricto] {mask_x5_legacy.sum()} piezas marcadas como TOC 'X5'")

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

    # Separar en dos grupos:
    # 1. Críticos (Negro, Rojo, X5, Amarillo) -> ColorOrden <= 3
    # 2. Relleno  (Verde, Cian, etc.)         -> ColorOrden > 3
    df_criticos = df[df["ColorOrden"] <= 3].copy()
    df_relleno  = df[df["ColorOrden"] >  3].copy()

    # Ordenar críticos estrictamente por Color y HorasQuietas
    df_criticos = df_criticos.sort_values(
        by=["ColorOrden", "HorasQuietas"], ascending=[True, False]
    )
    
    # Ordenar relleno priorizando área (ocupa espacio), luego Color y HorasQuietas
    if "SetArea" in df.columns:
        df_relleno = df_relleno.sort_values(
            by=["SetArea", "ColorOrden", "HorasQuietas"], ascending=[False, True, False]
        )
    else:
        df_relleno = df_relleno.sort_values(
            by=["Area", "ColorOrden", "HorasQuietas"], ascending=[False, True, False]
        )

    # Unir ambos grupos
    df_ordenado = pd.concat([df_criticos, df_relleno]).reset_index(drop=True)

    df_ordenado["Prioridad"] = range(1, len(df_ordenado) + 1)
    df_ordenado.drop("ColorOrden", axis=1, inplace=True)

    return df_ordenado
