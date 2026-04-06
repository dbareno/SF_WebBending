# -*- coding: utf-8 -*-
"""
piezas_complejas.py
===================
Módulo auxiliar para el sistema de armado de cargues.
Gestiona la lógica especial de las piezas que requieren tratamiento diferenciado
según el archivo Piezas_complejas.xlsx.

Columnas del Excel fuente:
    Tipo de complejidad | Cod_Veh | Vehiculo | Pieza | Herramentales en planta |
    Observación | Cargue | Op_1 | Op_2 | Receta | Temperatura de curvado |
    Especificaciones del molde

La columna 'Cargue' puede tener tres valores:
    - "Solo"                     : solo cargues de 1 posición
    - "Normal"                   : flujo estándar (hornos restringidos a Op_1/Op_2)
    - "Molde Lleno / Compañera"  : cargue de 2 posiciones con regla de 2ª pieza
"""

import os
import re
import pandas as pd

# ─── Ruta al Excel ────────────────────────────────────────────────────────────
_MODULE_DIR           = os.path.dirname(os.path.abspath(__file__))
PIEZAS_COMPLEJAS_PATH = os.path.join(_MODULE_DIR, "xlsx_db", "Piezas_complejas.xlsx")

# ─── Pares válidos de compañeras (número impar ↔ par) ────────────────────────
# Aplica a: Laterales, Cabinas, Ventiletes
# Clave = número impar (izquierda) → Valor = número par (derecha)
_PARES_COMPANERAS = {
    1:  2,   # Delanteras
    3:  4,   # Traseras
    11: 12,  # Traseras extendidas
    5:  6,   # Ventiletes
    7:  8,   # Cabinas
}
# Inverso: par → impar
_PARES_COMPANERAS_INV = {v: k for k, v in _PARES_COMPANERAS.items()}

# Regex para detectar molde lleno tipo R<número>
_PATRON_MOLDE_LLENO = re.compile(r"^R\d+", re.IGNORECASE)

# Regex para extraer el número al final del nombre de la pieza
# Ej: "Lateral 5" → 5, "Ventilete5" → 5, "Cabina 7B" → no match
_PATRON_NUMERO_PIEZA = re.compile(r"(\d+)\s*$")


# =============================================================================
# CARGA DEL EXCEL
# =============================================================================

def cargar_piezas_complejas() -> pd.DataFrame:
    """
    Lee Piezas_complejas.xlsx y devuelve un DataFrame normalizado.

    Columnas garantizadas en el resultado:
        Cod_Veh (str), Pieza (str), Op_1 (str|None), Op_2 (str|None),
        Cargue (str), Tipo de complejidad (str)

    Returns:
        DataFrame con las filas válidas, o DataFrame vacío si hay error.
    """
    try:
        df = pd.read_excel(PIEZAS_COMPLEJAS_PATH)

        # ── Normalización de strings ──────────────────────────────────────────
        str_cols = ["Cod_Veh", "Pieza", "Op_1", "Op_2", "Cargue", "Tipo de complejidad",
                    "Vehiculo", "Observación", "Receta", "Especificaciones del molde"]
        for col in str_cols:
            if col in df.columns:
                df[col] = df[col].where(df[col].isna(), df[col].astype(str).str.strip())

        # Cod_Veh siempre como string sin ".0" al final
        if "Cod_Veh" in df.columns:
            df["Cod_Veh"] = df["Cod_Veh"].apply(_limpiar_cod_veh)

        # Eliminar filas sin Cod_Veh ni Pieza
        df = df[df["Cod_Veh"].notna() & df["Pieza"].notna()].copy()
        df = df[df["Cod_Veh"].astype(str).str.len() > 0]
        df = df[df["Pieza"].astype(str).str.len() > 0]
        df = df.reset_index(drop=True)

        print(f"   [OK] Piezas_complejas.xlsx: {len(df)} filas cargadas")
        return df

    except FileNotFoundError:
        print(f"   [!]  Piezas_complejas.xlsx no encontrado en: {PIEZAS_COMPLEJAS_PATH}")
        return pd.DataFrame()
    except Exception as e:
        print(f"   [!]  Error al cargar Piezas_complejas.xlsx: {e}")
        return pd.DataFrame()


def _limpiar_cod_veh(val) -> str | None:
    """Convierte '12.0' → '12', None → None, etc."""
    if pd.isna(val):
        return None
    try:
        f = float(val)
        if f == int(f):
            return str(int(f))
        return str(f)
    except (ValueError, TypeError):
        return str(val).strip()


# =============================================================================
# LOOKUP: ¿Es una pieza compleja?
# =============================================================================

def obtener_info_compleja(cod_veh: str, pieza_nombre: str,
                          df_complejas: pd.DataFrame) -> dict | None:
    """
    Busca si la pieza (identificada por Cod_Veh + Pieza) está en el Excel.

    Returns:
        dict con claves {op_1, op_2, cargue, tipo_complejidad, cod_veh, pieza}
        o None si no está en el Excel.
    """
    if df_complejas is None or df_complejas.empty:
        return None

    cod_veh_str   = str(cod_veh).strip()   if cod_veh   else ""
    pieza_str     = str(pieza_nombre).strip() if pieza_nombre else ""

    if not cod_veh_str or not pieza_str:
        return None

    mask = (
        df_complejas["Cod_Veh"].notna() &
        (df_complejas["Cod_Veh"].astype(str).str.strip() == cod_veh_str) &
        df_complejas["Pieza"].notna() &
        (df_complejas["Pieza"].astype(str).str.strip() == pieza_str)
    )
    resultado = df_complejas[mask]

    if resultado.empty:
        return None

    fila = resultado.iloc[0]

    op_1 = _leer_opcion(fila, "Op_1")
    op_2 = _leer_opcion(fila, "Op_2")

    return {
        "op_1":             op_1,
        "op_2":             op_2,
        "cargue":           str(fila.get("Cargue", "")).strip(),
        "tipo_complejidad": str(fila.get("Tipo de complejidad", "")).strip(),
        "cod_veh":          cod_veh_str,
        "pieza":            pieza_str,
    }


def _leer_opcion(fila: pd.Series, col: str) -> str | None:
    """Lee una columna Op_X y retorna str limpio o None si vacío/nulo."""
    val = fila.get(col)
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return None
    val_str = str(val).strip()
    if val_str.lower() in ("", "nan", "none", "n/a"):
        return None
    return val_str


# =============================================================================
# VALIDACIONES
# =============================================================================

def es_molde_lleno(nombre_molde: str) -> bool:
    """
    Verifica si el nombre del molde corresponde a un molde lleno especial.

    Un molde lleno es aquel cuyo nombre empieza con R + número(s), ej: R1, R25, R300.
    Patrón: ^R\\d+

    Args:
        nombre_molde: Valor de pieza.molde_curvado

    Returns:
        True si es molde lleno, False en caso contrario.
    """
    if not nombre_molde:
        return False
    return bool(_PATRON_MOLDE_LLENO.match(str(nombre_molde).strip()))


def extraer_numero_pieza(nombre_pieza: str) -> int | None:
    """
    Extrae el número final del nombre de la pieza.

    Ejemplos:
        "Lateral 5"    → 5
        "Ventilete 6"  → 6
        "Cabina 7"     → 7
        "Pieza"        → None

    Returns:
        Entero o None si no hay número al final.
    """
    if not nombre_pieza:
        return None
    match = _PATRON_NUMERO_PIEZA.search(str(nombre_pieza).strip())
    if match:
        return int(match.group(1))
    return None


def es_companera(pieza_a, pieza_b, df_complejas: pd.DataFrame) -> bool:
    """
    Determina si pieza_b es la compañera natural de pieza_a.

    Reglas:
        1. Ambas deben estar en el Excel de piezas complejas con el mismo Cod_Veh.
        2. Deben tener el mismo nombre base de Pieza (sin el número final).
        3. Los números finales deben formar un par válido de la tabla:
               Delanteras     1–2
               Traseras       3–4
               Traseras ext. 11–12
               Ventiletes     5–6
               Cabinas        7–8

    Args:
        pieza_a    : Objeto Pieza (requiere atributos cod_veh_compleja, pieza_nombre_compleja)
        pieza_b    : Objeto Pieza candidata
        df_complejas: DataFrame cargado por cargar_piezas_complejas()

    Returns:
        True si pieza_b es compañera válida de pieza_a.
    """
    # Pieza A debe ser compleja
    if not getattr(pieza_a, "es_compleja", False):
        return False

    # Obtener info de pieza_b en el Excel
    info_b = obtener_info_compleja(
        getattr(pieza_b, "cod_veh_compleja", None) or str(pieza_b.vehiculo or ""),
        getattr(pieza_b, "pieza_nombre_compleja", None) or str(pieza_b.tipo_pieza_nombre or ""),
        df_complejas,
    )
    if info_b is None:
        return False

    # 1. Mismo Cod_Veh
    cod_veh_a = str(getattr(pieza_a, "cod_veh_compleja", "") or "").strip()
    cod_veh_b = str(info_b["cod_veh"]).strip()
    if cod_veh_a != cod_veh_b:
        return False

    # 2. Mismo nombre base (sin número final)
    nombre_a  = str(getattr(pieza_a, "pieza_nombre_compleja", "") or "").strip()
    nombre_b  = str(info_b["pieza"]).strip()
    base_a    = _PATRON_NUMERO_PIEZA.sub("", nombre_a).strip()
    base_b    = _PATRON_NUMERO_PIEZA.sub("", nombre_b).strip()
    if base_a.lower() != base_b.lower():
        return False

    # 3. Números forman un par válido
    num_a = extraer_numero_pieza(nombre_a)
    num_b = extraer_numero_pieza(nombre_b)
    if num_a is None or num_b is None:
        return False

    # Verificar par (en cualquier orden)
    par_de_a = _PARES_COMPANERAS.get(num_a) or _PARES_COMPANERAS_INV.get(num_a)
    return par_de_a == num_b


# =============================================================================
# CONSTRUCCIÓN DE opciones_horno PARA PIEZA COMPLEJA
# =============================================================================

def construir_opciones_horno_compleja(info: dict) -> list:
    """
    Construye la lista opciones_horno en el formato esperado por InstanciaCargue
    a partir de la info del Excel de piezas complejas.

    El espacio no se valida aquí (se asume que el Excel ya contempla que la pieza
    cabe en esos hornos). Se pone un valor genérico de espacio para que el sistema
    no lo filtre.

    Returns:
        Lista de dicts [{codigo_corto, espacio}], con 1 o 2 elementos.
    """
    opciones = []
    if info.get("op_1"):
        opciones.append({"codigo_corto": info["op_1"], "espacio": "Espacio suficiente"})
    if info.get("op_2"):
        opciones.append({"codigo_corto": info["op_2"], "espacio": "Espacio suficiente"})
    return opciones
