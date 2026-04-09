# -*- coding: utf-8 -*-
"""
validador_cargues.py
====================
Módulo independiente de auditoría y gate-keeping de cargues.

PROPÓSITO:
    Recibe un cargue definido por los campos que registra la Power App en
    dbo.SF_Cargue_SAP_Hornos y verifica si cumple con TODAS las restricciones
    técnicas y de negocio — las mismas que aplica armador_cargues.py al armar.
    Retorna un reporte detallado indicando si el cargue es apto y, en caso
    contrario, qué restricción específica está incumpliendo.

MODO DE USO (standalone):
    from backend.smart_buffer.validador_cargues import validar_cargue

    filas = [
        {
            "Orden":        "12345678",
            "Horno":        "01-HCV002",   # formato largo O corto ("h2")
            "Tipo_Cargue":  "Cargue 3",
            "Posicion":     "A",
            "Cargue_Unico": "COD-20260331...",
            "Molde":        "M1234 001 001",
            "Repeticion":   1,
        },
        ...
    ]

    resultado = validar_cargue(filas)

    print(resultado["es_apto"])        # True / False
    print(resultado["resumen"])        # Texto descriptivo del resultado
    print(resultado["alertas"])        # Restricciones que bloquean el cargue
    print(resultado["advertencias"])   # Avisos que no bloquean pero deben revisarse
    print(resultado["info"])           # Información adicional (herramentales OK, etc.)

INPUT:
    Lista de dicts, uno por pieza/posición del cargue.
    Campos mínimos requeridos: Orden, Horno, Tipo_Cargue, Posicion, Molde, Repeticion.

OUTPUT:
    {
      "es_apto":      bool,
      "resumen":      str,
      "frentes": {
          "horno":          {"ok": bool, "fallos": [...], "advertencias": [...], "info": [...]},
          "compatibilidad": {...},
          "inter_piezas":   {...},
          "complejidad":    {...},
          "herramental":    {...},
      },
      "alertas":      [str],   # Restricciones incumplidas (bloquean el cargue)
      "advertencias": [str],   # Avisos (no bloquean)
      "info":         [str],   # Informativo
    }

RESTRICCIONES CUBIERTAS:
    R01 — Tipo de pieza válido para la posición (Cargues_BD.xlsx)
    R02 — Boon Edam exclusivo (tipos 41,42,43 en cargues 11,12,32,33,34)
    R03 — Compatibilidad de composición SL vs BORO
    R04 — Compatibilidad de Nivel AGP (5/6/7 exclusivos; 2/3/4 mixtos)
    R05 — Benteler exclusivo (mismo cliente y mismo vehículo)
    R06 — BMW X5 Benteler PBS: solo Cargue 3, solo h2/s1
    R07 — BMW X5 Benteler Lateral: solo Cargue 7/8, solo h2
    R08 — H9 exclusivo: solo Nivel 3 + WINDSHIELD/BACKLITE
    R09 — H2 + PBS con cristal 12mm: rechazado
    R10 — H2 + PBS con 2x cristal 10mm: solo cargue de 1 posición
    R11 — Herramental en estado ALERTA o repetición inválida
    R12 — Horno compatible con el Tipo de Cargue (Cargues_BD.xlsx)
    R13 — Override ZFER tiene mayor prioridad (CAL_App_HornosPorZFER)
    R14 — Pieza compleja "Solo": exactamente 1 posición en el cargue
    R15 — Pieza compleja "Molde Lleno/Compañera": 2ª pieza válida
    R16 — Tipo de Cargue INACTIVO no puede usarse
"""

import os
import re
import json
import pandas as pd
from typing import Optional

# ── Ruta del módulo ────────────────────────────────────────────────────────────
_MODULE_DIR       = os.path.dirname(os.path.abspath(__file__))
_MOLDS_CACHE_PATH = os.path.join(_MODULE_DIR, "xlsx_db", "molds_cache.json")

# ── Importaciones del ecosistema smart_buffer ─────────────────────────────────
from backend.smart_buffer.armador_cargues import MAPEO_HORNOS, cargar_definiciones_bd
from backend.smart_buffer.prioridad_piezas import (
    _exec_sql,
    cargar_archivos_excel,
    obtener_hornos_por_zfer,
    obtener_formulas_sql,
)
from backend.smart_buffer.piezas_complejas import (
    cargar_piezas_complejas,
    obtener_info_compleja,
    es_molde_lleno,
)
from backend.config import db_configs

# ── Logger de depuracion (solo fase de pruebas) ───────────────────────────────
try:
    from backend.smart_buffer.validacion_logger import trace_regla as _tr, limpiar_traza as _limpiar
except ImportError:
    def _tr(*a, **k): pass     # no-op si el modulo no existe
    def _limpiar(): pass


# ============================================================================
# CONSTANTES
# ============================================================================

# MAPEO_HORNOS (de armador_cargues) tiene formato: {nombre_BD -> codigo_corto}
# Ej: {"01-HCV001": "h1", "01-HCV002": "h2", ...}
# Lo usamos directamente para convertir el valor del Excel al codigo corto.
# El inverso (codigo_corto -> nombre_BD) queda disponible para mensajes de error.
_CODIGOS_HORNOS_VALIDOS: set  = set(MAPEO_HORNOS.values())  # {"h1","h2","s1",...}
_NOMBRES_BD_HORNOS: set       = set(MAPEO_HORNOS.keys())    # {"01-HCV001",...}


def _normalizar_horno(horno_raw: str) -> str:
    """
    Convierte el nombre de horno al codigo corto que usa el validador.
    Admite ambas formas:
      - Nombre BD largo : '01-HCV002'  -> 'h2'
      - Codigo corto    : 'h2'         -> 'h2'  (ya normalizado)
    """
    h = horno_raw.strip()
    if h in MAPEO_HORNOS:
        return MAPEO_HORNOS[h]          # nombre BD -> codigo corto
    if h in _CODIGOS_HORNOS_VALIDOS:
        return h                         # ya es codigo corto
    return h                             # desconocido, lo devuelve tal cual

# IDs de cargues exclusivos de Boon Edam
_CARGUES_BOON_EDAM: set = {11, 12, 32, 33, 34}

# CodTipoPieza exclusivos de Boon Edam
_TIPOS_BOON_EDAM: set = {"41", "42", "43"}

# Niveles AGP que son exclusivos (solo pueden ir con el mismo nivel)
_NIVELES_EXCLUSIVOS: set = {5, 6, 7}

# Niveles AGP mixtos (pueden convivir entre sí, pero no con exclusivos)
_NIVELES_MIXTOS: set = {2, 3, 4}

# Hornos habilitados para vidrios con BORO
_HORNOS_BORO: set = {"s1", "s2", "s3", "h10"}

# Pares válidos de piezas compañeras (impar ↔ par)
_PARES_COMPANERAS: dict = {1: 2, 3: 4, 11: 12, 5: 6, 7: 8}
_PARES_COMPANERAS_INV: dict = {v: k for k, v in _PARES_COMPANERAS.items()}


# ============================================================================
# CACHE DE REFERENCIAS ESTÁTICAS (cargadas una sola vez por proceso)
# ============================================================================

_REF_CACHE: dict = {}


def _cargar_molds_cache() -> dict:
    """
    Carga molds_cache.json FRESCO en cada llamada (no usa _REF_CACHE).
    El archivo se actualiza cada vez que se registra un cargue, por lo que
    no debe cachearse entre validaciones.
    """
    try:
        with open(_MOLDS_CACHE_PATH, "r", encoding="utf-8") as f:
            molds_list = json.load(f)
        molds_cache = {item["clave"]: item for item in molds_list}
        print(f"   [Validador] molds_cache.json: {len(molds_cache)} herramentales cargados")
        return molds_cache
    except Exception as e:
        print(f"   [Validador] [!]  molds_cache.json no disponible: {e}")
        return {}


def _cargar_referencias_estaticas() -> dict:
    """
    Carga (lazy, una vez por proceso) los archivos de referencia estáticos:
      - Cargues_BD.xlsx   -> definiciones de cargue, posiciones, hornos
      - TablasVista_PrioridadHornos.xlsx -> XLS_PZHORNOS, ZFERCOMPLEJOS, TAMANO
      - Piezas_complejas.xlsx
    Note: molds_cache.json se carga en cada llamada via _cargar_molds_cache().
    """
    global _REF_CACHE
    if _REF_CACHE:
        return _REF_CACHE

    print("   [Validador] Cargando referencias estaticas...")

    try:
        definiciones  = cargar_definiciones_bd()
        def_por_id    = {d.id_cargue: d for d in definiciones}
    except Exception as e:
        print(f"   [Validador] [!]  Cargues_BD.xlsx no disponible: {e}")
        def_por_id    = {}

    # 2. Tablas de prioridad de hornos
    try:
        xls_pzhornos, xls_zfercomplejos, xls_tamano = cargar_archivos_excel()
    except Exception as e:
        print(f"   [Validador] [!]  TablasVista_PrioridadHornos.xlsx no disponible: {e}")
        xls_pzhornos, xls_zfercomplejos, xls_tamano = None, None, None

    # 3. Piezas complejas
    df_piezas_complejas = cargar_piezas_complejas()

    # 4. El molds_cache.json se carga dinámicamente (ver _cargar_molds_cache)
    #    NO se incluye aquí porque se actualiza en cada cargue y debe leerse fresco

    _REF_CACHE = {
        "def_por_id":          def_por_id,
        "xls_pzhornos":        xls_pzhornos,
        "xls_zfercomplejos":   xls_zfercomplejos,
        "xls_tamano":          xls_tamano,
        "df_piezas_complejas": df_piezas_complejas,
        "molds_cache":         {},  # se inyecta en cada llamada via _cargar_molds_cache
    }
    return _REF_CACHE


# ============================================================================
# ENRIQUECIMIENTO VÍA SQL
# ============================================================================

def _enriquecer_piezas(ordenes: list) -> dict:
    """
    Para cada Orden, recupera desde SQL los atributos necesarios para validar:
      VW_PRIORIDAD_HORNOS → NivelAGP, CodTipoPieza, ZFER, Cliente, Vehiculo,
                             TipoPieza, Alto, Largo, MoldeCurvado
      TCAL_CALENDARIO     → CodVehiculo
      Consulta_Formula    → TIPOS_CONCAT, ESPESORES_CONCAT (composición BORO/SL)

    Returns:
        dict { orden_str → dict_atributos }
    """
    if not ordenes:
        return {}

    ordenes_str = "', '".join(str(o) for o in ordenes)
    resultado   = {str(o): _atributos_vacios() for o in ordenes}

    # ── 1. VW_PRIORIDAD_HORNOS ───────────────────────────────────────────────
    query_principal = f"""
        SELECT
            CAST([Orden] AS VARCHAR(50)) AS Orden,
            [ZFER], [TipoPieza], [CodTipoPieza], [NivelAGP],
            [Cliente], [Vehiculo], [Alto], [Largo], [MoldeCurvado]
        FROM [dbo].[VW_PRIORIDAD_HORNOS]
        WHERE CAST([Orden] AS VARCHAR(50)) IN ('{ordenes_str}')
    """
    try:
        df = _exec_sql(query_principal, db_configs.calendario)
        if df is not None and not df.empty:
            df["Orden"] = df["Orden"].astype(str).str.strip()
            for _, row in df.iterrows():
                orden = row["Orden"]
                if orden in resultado:
                    resultado[orden].update({
                        "ZFER":         str(row.get("ZFER", "") or "").strip(),
                        "TipoPieza":    str(row.get("TipoPieza", "") or "").upper().strip(),
                        "CodTipoPieza": _normalizar_cod_tipo(row.get("CodTipoPieza")),
                        "NivelAGP":     _to_int(row.get("NivelAGP")),
                        "Cliente":      str(row.get("Cliente", "") or "").upper().strip(),
                        "Vehiculo":     str(row.get("Vehiculo", "") or "").upper().strip(),
                        "Alto":         _to_float(row.get("Alto")),
                        "Largo":        _to_float(row.get("Largo")),
                        "MoldeCurvado": str(row.get("MoldeCurvado", "") or "").strip(),
                    })
    except Exception as e:
        print(f"   [Validador] [!]  VW_PRIORIDAD_HORNOS: {e}")

    # ── 1b. Fallback TCAL para registros historicos ───────────────────────────
    # Dado que VW_PRIORIDAD_HORNOS es una vista que ya trae unicamente el inventario
    # vivo de empalme, los registros pasados/historicos no se encontraran alli.
    # Por eso se hace este primer fallback a la tabla cruda TCAL.
    ordenes_sin_datos = [o for o, d in resultado.items() if not d.get("TipoPieza")]
    if ordenes_sin_datos:
        ords_fb = "', '".join(ordenes_sin_datos)
        query_tcal_fb = f"""
            SELECT
                CAST([Orden] AS VARCHAR(50)) AS Orden,
                MAX([ZFER])          AS ZFER,
                MAX([TipoPieza])     AS TipoPieza,
                MAX([CodTipoPieza])  AS CodTipoPieza,
                MAX([NivelAGP])      AS NivelAGP,
                MAX([Cliente])       AS Cliente,
                MAX([Vehiculo])      AS Vehiculo,
                MAX([Alto])          AS Alto,
                MAX([Largo])         AS Largo,
                MAX([MoldeCurvado])  AS MoldeCurvado,
                MAX([CodVehiculo])   AS CodVehiculo
            FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
            WHERE CAST([Orden] AS VARCHAR(50)) IN ('{ords_fb}')
            GROUP BY [Orden]
        """
        try:
            df_fb = _exec_sql(query_tcal_fb, db_configs.calendario)
            if df_fb is not None and not df_fb.empty:
                df_fb["Orden"] = df_fb["Orden"].astype(str).str.strip()
                for _, row in df_fb.iterrows():
                    orden = row["Orden"]
                    if orden in resultado:
                        resultado[orden].update({
                            "ZFER":         str(row.get("ZFER", "") or "").strip(),
                            "TipoPieza":    str(row.get("TipoPieza", "") or "").upper().strip(),
                            "CodTipoPieza": _normalizar_cod_tipo(row.get("CodTipoPieza")),
                            "NivelAGP":     _to_int(row.get("NivelAGP")),
                            "Cliente":      str(row.get("Cliente", "") or "").upper().strip(),
                            "Vehiculo":     str(row.get("Vehiculo", "") or "").upper().strip(),
                            "Alto":         _to_float(row.get("Alto")),
                            "Largo":        _to_float(row.get("Largo")),
                            "MoldeCurvado": str(row.get("MoldeCurvado", "") or "").strip(),
                            "CodVehiculo":  _limpiar_cod_veh(row.get("CodVehiculo")),
                        })
                print(f"   [Validador] Fallback TCAL: {len(df_fb)} orden(es) enriquecida(s).")
        except Exception as e:
            print(f"   [Validador] [!]  Fallback TCAL_CALENDARIO: {e}")

    # ── 1c. Fallback VW_CAMBIOESTADO (registros muy antiguos) ────────────────
    ordenes_sin_datos = [o for o, d in resultado.items() if not d.get("TipoPieza")]
    if ordenes_sin_datos:
        ords_fb2 = "', '".join(ordenes_sin_datos)
        query_ce = f"""
            SELECT
                CAST([ORDEN] AS VARCHAR(50)) AS Orden,
                MAX([ZFER]) AS ZFER,
                MAX(CAST([PartName] AS VARCHAR(255))) AS TipoPieza,
                MAX(CAST([PartCod] AS VARCHAR(255))) AS CodTipoPieza,
                MAX([AGPLevel]) AS NivelAGP,
                MAX([DESC_CLIENTE]) AS Cliente,
                MAX([VehModel]) AS Vehiculo,
                MAX([LONGITUD]) AS Largo,
                MAX([ALTURA]) AS Alto
            FROM [dbo].[VW_CAMBIOESTADO] WITH (NOLOCK)
            WHERE CAST([ORDEN] AS VARCHAR(50)) IN ('{ords_fb2}')
              AND [TIPO_NOTIF] = 'APROBADO'
            GROUP BY [ORDEN]
        """
        try:
            df_ce = _exec_sql(query_ce, db_configs.comercial)
            if df_ce is not None and not df_ce.empty:
                df_ce["Orden"] = df_ce["Orden"].astype(str).str.strip()
                count = 0
                for _, row in df_ce.iterrows():
                    orden = row["Orden"]
                    if orden in resultado:
                        tipo_p = str(row.get("TipoPieza", "") or "").upper().strip()
                        cod_tipo = _normalizar_cod_tipo(row.get("CodTipoPieza"))
                        resultado[orden].update({
                            "ZFER":         str(row.get("ZFER", "") or "").strip(),
                            "TipoPieza":    tipo_p,
                            "CodTipoPieza": cod_tipo,
                            "NivelAGP":     _to_int(row.get("NivelAGP")),
                            "Cliente":      str(row.get("Cliente", "") or "").upper().strip(),
                            "Vehiculo":     str(row.get("Vehiculo", "") or "").upper().strip(),
                            "Alto":         _to_float(row.get("Alto")),
                            "Largo":        _to_float(row.get("Largo")),
                        })
                        count += 1
                if count > 0:
                    print(f"   [Validador] Fallback VW_CAMBIOESTADO: {count} orden(es) enriquecida(s).")
        except Exception as e:
            print(f"   [Validador] [!]  Fallback VW_CAMBIOESTADO: {e}")

    # ── 2. TCAL_CALENDARIO -> CodVehiculo (para los que ya se enriquecieron) ──
    query_cod_veh = f"""
        SELECT CAST([Orden] AS VARCHAR(50)) AS Orden,
               MAX([CodVehiculo]) AS CodVehiculo
        FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
        WHERE CAST([Orden] AS VARCHAR(50)) IN ('{ordenes_str}')
        GROUP BY [Orden]
    """
    try:
        df_cv = _exec_sql(query_cod_veh, db_configs.calendario)
        if df_cv is not None and not df_cv.empty:
            df_cv["Orden"] = df_cv["Orden"].astype(str).str.strip()
            for _, row in df_cv.iterrows():
                orden = row["Orden"]
                if orden in resultado:
                    resultado[orden]["CodVehiculo"] = _limpiar_cod_veh(row.get("CodVehiculo"))
    except Exception as e:
        print(f"   [Validador] [!]  TCAL CodVehiculo: {e}")

    # ── 3. Composición BORO/SL via SAP ───────────────────────────────────────
    zfers = list({d["ZFER"] for d in resultado.values() if d.get("ZFER")})
    if zfers:
        try:
            df_form = obtener_formulas_sql()
            if df_form is not None and not df_form.empty:
                df_form["MATERIAL"] = df_form["MATERIAL"].astype(str).str.strip()
                formula_map = {
                    row["MATERIAL"]: {
                        "TIPOS_CONCAT":      str(row.get("TIPOS_CONCAT", "") or ""),
                        "ESPESORES_CONCAT":  str(row.get("ESPESORES_CONCAT", "") or ""),
                        "POSICIONES_CONCAT": str(row.get("POSICIONES_CONCAT", "") or ""),
                    }
                    for _, row in df_form.iterrows()
                }
                for datos in resultado.values():
                    zfer = datos.get("ZFER", "")
                    if zfer in formula_map:
                        datos.update(formula_map[zfer])
        except Exception as e:
            print(f"   [Validador] [!]  Fórmulas SAP: {e}")

    return resultado


def _atributos_vacios() -> dict:
    return {
        "ZFER": "", "TipoPieza": "", "CodTipoPieza": "",
        "NivelAGP": 0, "Cliente": "", "Vehiculo": "",
        "CodVehiculo": "", "Alto": 0.0, "Largo": 0.0,
        "MoldeCurvado": "", "TIPOS_CONCAT": "",
        "ESPESORES_CONCAT": "", "POSICIONES_CONCAT": "",
    }


def _normalizar_cod_tipo(val) -> str:
    """'1.0' → '1', igual que en armador_cargues.validar_pieza()."""
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    try:
        return str(int(float(str(val).strip())))
    except (ValueError, TypeError):
        return str(val).strip()


def _to_int(val, default: int = 0) -> int:
    try:
        v = pd.to_numeric(val, errors="coerce")
        return int(v) if pd.notna(v) else default
    except Exception:
        return default


def _to_float(val, default: float = 0.0) -> float:
    try:
        v = pd.to_numeric(val, errors="coerce")
        return float(v) if pd.notna(v) else default
    except Exception:
        return default


def _limpiar_cod_veh(val) -> str:
    if val is None or (isinstance(val, float) and pd.isna(val)):
        return ""
    try:
        f = float(val)
        return str(int(f)) if f == int(f) else str(f)
    except (ValueError, TypeError):
        return str(val).strip()


def _obtener_composicion(tipos_concat: str) -> Optional[str]:
    """Misma lógica que Pieza.obtener_tipo_composicion()."""
    if not tipos_concat or tipos_concat.strip().lower() in ("", "nan", "none"):
        return None
    tipos = [t.strip().upper() for t in str(tipos_concat).split(",")]
    return "CON_BORO" if "BORO" in tipos else "SL_PURO"


def _extraer_espesores(espesores_concat: str) -> list:
    if not espesores_concat or espesores_concat.strip().lower() in ("", "nan", "none"):
        return []
    return [e.strip() for e in str(espesores_concat).split(",")]


def _extraer_id_cargue(tipo_cargue_str: str) -> Optional[int]:
    """'Cargue 3' → 3. Si ya es solo '3', también funciona."""
    if not tipo_cargue_str:
        return None
    m = re.search(r'\d+', str(tipo_cargue_str))
    return int(m.group()) if m else None




# ============================================================================
# HELPERS DE RESULTADO
# ============================================================================

def _frente_vacio() -> dict:
    return {
        "ok":              True,
        "fallos":          [],
        "fallos_por_orden": {},  # {orden: [razones]}
        "fallos_grupo":    [],   # razones que bloquean TODO el cargue (R12, R16)
        "advertencias":    [],
        "info":            [],
    }


# ── Helpers de fallo con granularidad ────────────────────────────────────────

def _falla_pieza(frente: dict, orden: str, msg: str) -> None:
    """Fallo atribuible a UNA pieza específica (R01, R08, R09, R10, R11, R13, R14...)."""
    frente["ok"] = False
    frente["fallos"].append(msg)
    frente["fallos_por_orden"].setdefault(str(orden), []).append(msg)


def _falla_grupo(frente: dict, ordenes: list, msg: str) -> None:
    """Fallo inter-pieza que marca las órdenes implicadas (R03, R04, R05, R15)."""
    frente["ok"] = False
    frente["fallos"].append(msg)
    for o in ordenes:
        frente["fallos_por_orden"].setdefault(str(o), []).append(msg)


def _falla_todos(frente: dict, filas: list, msg: str) -> None:
    """Fallo que bloquea el cargue completo (R12, R16): todas las piezas reciben la falla."""
    frente["ok"] = False
    frente["fallos"].append(msg)
    frente["fallos_grupo"].append(msg)
    for fila in filas:
        orden = str(fila.get("Orden", "")).strip()
        if orden:
            frente["fallos_por_orden"].setdefault(orden, []).append(msg)


# Alias legacy (no debe usarse en código nuevo, pero protege si queda alguna llamada)
_falla_en = _falla_pieza  # pragma: no cover


def _build_resultado(frentes: dict, alertas: list, advertencias: list, info: list) -> dict:
    es_apto = len(alertas) == 0
    if es_apto:
        resumen = "OK Cargue APROBADO — todos los frentes de validacion superados."
    else:
        fallidos = [k for k, v in frentes.items() if not v["ok"]]
        resumen  = f"ERROR Cargue RECHAZADO — fallo(s) en frente(s): {', '.join(fallidos)}."

    # Acumular fallos_por_orden de todos los frentes
    fallos_por_orden_global: dict = {}
    fallos_grupo_global: list = []
    for f in frentes.values():
        for orden, razones in f.get("fallos_por_orden", {}).items():
            fallos_por_orden_global.setdefault(orden, []).extend(razones)
        fallos_grupo_global.extend(f.get("fallos_grupo", []))

    return {
        "es_apto":          es_apto,
        "resumen":          resumen,
        "frentes":          frentes,
        "alertas":          alertas,
        "advertencias":     advertencias,
        "info":             info,
        "fallos_por_orden": fallos_por_orden_global,  # {orden: [razones]}
        "fallos_grupo":     fallos_grupo_global,       # razones que bloquean todos
    }


# ============================================================================
# FRENTE 1 — VALIDACIÓN DE HORNO
# Reglas: R08, R09, R10, R12, R13, composición BORO
# ============================================================================

def _validar_frente_horno(
    filas: list,
    datos_piezas: dict,
    horno_codigo: str,
    id_cargue: int,
    ref: dict,
    override_map: dict,
) -> dict:
    """
    Verifica que el horno sea válido para el tipo de cargue y para cada pieza.

    R12: horno ∈ hornos_compatibles del Tipo_Cargue (Cargue_Horno)
    R13: si ZFER tiene override en CAL_App_HornosPorZFER, el horno debe estar ahí
    BORO: piezas con BORO solo en {s1, s2, s3, h10}
    R08: H9 → solo Nivel 3 + WINDSHIELD/BACKLITE
    R09: H2 + PBS con cristal 12mm → rechazado
    R10: H2 + PBS con 2x cristal 10mm → solo cargue de 1 posición
    """
    frente = _frente_vacio()
    def_por_id             = ref["def_por_id"]
    posiciones_del_cargue  = len(filas)
    ordenes_grupo = [str(f.get("Orden", "")).strip() for f in filas]

    # R12: Horno compatible con el tipo de cargue
    if id_cargue in def_por_id:
        hornos_validos = def_por_id[id_cargue].hornos_compatibles
        pasa_r12 = not hornos_validos or horno_codigo in hornos_validos
        _tr(ordenes_grupo, "R12", "Horno del cargue vs hornos validos del Tipo de Cargue",
            {"horno_cargue": horno_codigo,
             "hornos_validos_tipo_cargue": hornos_validos or "cualquiera",
             "id_tipo_cargue": id_cargue},
            aplica=True, resultado=pasa_r12)
        if not pasa_r12:
            _falla_todos(
                frente, filas,
                f"R12 — El horno '{horno_codigo}' no es compatible con el Tipo de Cargue {id_cargue}. "
                f"Hornos validos para este tipo: {hornos_validos}.",
            )
    else:
        _tr(ordenes_grupo, "R12", "Horno del cargue vs hornos validos del Tipo de Cargue",
            {"id_tipo_cargue": id_cargue, "en_Cargues_BD": False},
            aplica=True, resultado=False)
        _falla_todos(
            frente, filas,
            f"R12 — El Tipo de Cargue {id_cargue} no existe en Cargues_BD.xlsx "
            f"o esta marcado como INACTIVO (no se puede continuar la validacion de horno).",
        )
        return frente

    for fila in filas:
        orden      = str(fila.get("Orden", "")).strip()
        datos      = datos_piezas.get(orden, _atributos_vacios())
        zfer       = datos["ZFER"]
        tipo_pieza = datos["TipoPieza"]
        nivel_agp  = datos["NivelAGP"]
        composicion = _obtener_composicion(datos["TIPOS_CONCAT"])
        espesores   = _extraer_espesores(datos["ESPESORES_CONCAT"])

        # R13: Override de horno por ZFER
        en_override = bool(zfer and zfer in override_map)
        if en_override:
            ov        = override_map[zfer]
            hornos_ov = [h for h in [ov.get("primer"), ov.get("segundo")] if h]
            pasa_r13  = not hornos_ov or horno_codigo in hornos_ov
            _tr([orden], "R13", "Horno actual vs hornos asignados al ZFER (override manual)",
                {"zfer": zfer, "hornos_asignados_zfer": hornos_ov,
                 "horno_actual": horno_codigo},
                aplica=True, resultado=pasa_r13)
            if not pasa_r13:
                _falla_pieza(
                    frente, orden,
                    f"R13 — (ZFER {zfer}): el ZFER tiene asignacion manual de hornos "
                    f"en CAL_App_HornosPorZFER ({hornos_ov}), pero el cargue esta en '{horno_codigo}'.",
                )
        else:
            _tr([orden], "R13", "Horno actual vs hornos asignados al ZFER (override manual)",
                {"zfer": zfer or "sin_ZFER", "en_override_map": False},
                aplica=False, resultado=True)

        # BORO: pieza con composicion CON_BORO en horno no habilitado
        es_boro  = composicion == "CON_BORO"
        pasa_boro = not es_boro or horno_codigo in _HORNOS_BORO
        _tr([orden], "BORO", "Pieza BORO: horno actual vs hornos habilitados para BORO",
            {"composicion_pieza": composicion,
             "horno_actual": horno_codigo,
             "hornos_habilitados_BORO": sorted(_HORNOS_BORO)},
            aplica=es_boro, resultado=pasa_boro)
        if not pasa_boro:
            _falla_pieza(
                frente, orden,
                f"R03/BORO — la pieza contiene vidrio Borosilicato (BORO) "
                f"y el horno '{horno_codigo}' no esta habilitado para BORO. "
                f"Hornos validos para BORO: {sorted(_HORNOS_BORO)}.",
            )

        # R08: H9 exclusivo solo Nivel 3 + WINDSHIELD/BACKLITE
        aplica_r08   = horno_codigo == "h9"
        pasa_r08_niv = nivel_agp == 3
        pasa_r08_tip = "WINDSHIELD" in tipo_pieza or "BACKLITE" in tipo_pieza
        _tr([orden], "R08", "H9: Nivel AGP de la pieza vs nivel requerido (3) / tipo de pieza",
            {"condicion_aplica": "horno==h9",
             "horno_actual": horno_codigo,
             "nivel_agp_pieza": nivel_agp, "nivel_requerido_h9": 3,
             "tipo_pieza": tipo_pieza, "tipos_ok_h9": "WINDSHIELD o BACKLITE"},
            aplica=aplica_r08, resultado=pasa_r08_niv and pasa_r08_tip)
        if aplica_r08:
            if not pasa_r08_niv:
                _falla_pieza(
                    frente, orden,
                    f"R08 — el horno H9 solo acepta piezas de Nivel AGP = 3, "
                    f"pero esta pieza es Nivel {nivel_agp}.",
                )
            if not pasa_r08_tip:
                _falla_pieza(
                    frente, orden,
                    f"R08 — el horno H9 solo acepta tipos WINDSHIELD o BACKLITE, "
                    f"pero el tipo de pieza es '{tipo_pieza}'.",
                )

        # R09 y R10: H2 + PBS
        es_pbs = any(x in tipo_pieza for x in ("WINDSHIELD", "PARABRISA", "PBS"))
        aplica_h2pbs = horno_codigo == "h2" and es_pbs
        if aplica_h2pbs:
            count_12 = sum(
                1 for e in espesores if e.startswith("12") and e in ("12", "12.0", "12,0")
            )
            count_10 = sum(
                1 for e in espesores if e.startswith("10") and e in ("10", "10.0", "10,0")
            )
            pasa_r09 = count_12 < 1
            pasa_r10 = not (count_10 >= 2 and posiciones_del_cargue > 1)
            _tr([orden], "R09", "H2+PBS: cantidad de cristales 12mm vs maximo permitido (0)",
                {"horno": horno_codigo, "tipo_pieza": tipo_pieza,
                 "espesores_pieza": espesores,
                 "count_12mm_detectados": count_12, "max_12mm_permitido": 0},
                aplica=True, resultado=pasa_r09)
            _tr([orden], "R10", "H2+PBS+2×10mm: solo en cargue de 1 posicion",
                {"horno": horno_codigo, "tipo_pieza": tipo_pieza,
                 "espesores_pieza": espesores,
                 "count_10mm_detectados": count_10,
                 "posiciones_cargue": posiciones_del_cargue,
                 "max_posiciones_si_2x10": 1},
                aplica=count_10 >= 2, resultado=pasa_r10)
            if not pasa_r09:
                _falla_pieza(
                    frente, orden,
                    f"R09 — Parabrisas (PBS) con cristal de 12mm no puede "
                    f"procesarse en el horno H2. Espesores detectados: {espesores}.",
                )
            if not pasa_r10:
                _falla_pieza(
                    frente, orden,
                    f"R10 — Parabrisas con 2 cristales de 10mm en H2 solo puede "
                    f"ir en un cargue de 1 posicion (Solo), pero este cargue tiene "
                    f"{posiciones_del_cargue} posicion(es). Espesores: {espesores}.",
                )
        else:
            _tr([orden], "R09", "H2+PBS: cantidad de cristales 12mm vs maximo permitido (0)",
                {"condicion_aplica": "horno==h2 AND tipo==WINDSHIELD",
                 "horno_actual": horno_codigo, "tipo_pieza": tipo_pieza},
                aplica=False, resultado=True)
            _tr([orden], "R10", "H2+PBS+2x10mm: solo en cargue de 1 posicion",
                {"condicion_aplica": "horno==h2 AND tipo==WINDSHIELD",
                 "horno_actual": horno_codigo, "tipo_pieza": tipo_pieza},
                aplica=False, resultado=True)

    return frente



# ============================================================================
# FRENTE 2 — COMPATIBILIDAD DE CARGUE (tipo vs posición)
# Reglas: R01, R02, R06, R07, R16
# ============================================================================

def _validar_frente_compatibilidad(
    filas: list,
    datos_piezas: dict,
    horno_codigo: str,
    id_cargue: int,
    ref: dict,
) -> dict:
    """
    Verifica que las piezas puedan ocupar las posiciones asignadas dentro del
    tipo de cargue, y aplica reglas de negocio especiales (Boon Edam, X5 Benteler).

    R16: Tipo_Cargue no puede estar INACTIVO
    R01: CodTipoPieza de la pieza debe estar en los tipos permitidos para la Posicion
    R02: Cargue Boon Edam → piezas tipo {41,42,43} deben ser de cliente Boon Edam
    R06: BMW X5 Benteler PBS → solo Cargue 3 y hornos h2/s1
    R07: BMW X5 Benteler Lateral → solo Cargue 7/8 y horno h2
    """
    frente     = _frente_vacio()
    def_por_id = ref["def_por_id"]
    ordenes_grupo = [str(f.get("Orden", "")).strip() for f in filas]

    # R16: Tipo de Cargue inactivo o inexistente (falla de grupo)
    pasa_r16 = id_cargue in def_por_id
    _tr(ordenes_grupo, "R16", "Tipo de Cargue activo en Cargues_BD",
        {"id_tipo_cargue": id_cargue,
         "IDs_activos_en_BD": "(ver Cargues_BD.xlsx)"},
        aplica=True, resultado=pasa_r16)
    if not pasa_r16:
        _falla_todos(
            frente, filas,
            f"R16 — El Tipo de Cargue {id_cargue} no existe o esta marcado como INACTIVO "
            f"en Cargues_BD.xlsx y no puede utilizarse.",
        )
        return frente

    definicion       = def_por_id[id_cargue]
    posiciones_config = definicion.posiciones_config

    for fila in filas:
        orden    = str(fila.get("Orden", "")).strip()
        posicion = str(fila.get("Posicion", "")).strip().upper()
        datos    = datos_piezas.get(orden, _atributos_vacios())

        cod_tipo = datos["CodTipoPieza"]
        cliente  = datos["Cliente"]
        vehiculo = datos["Vehiculo"]
        tipo_p   = datos["TipoPieza"]

        # R01: Tipo de pieza permitido en la posicion
        tipos_permitidos = posiciones_config.get(posicion, [])
        pasa_r01 = not tipos_permitidos or cod_tipo in tipos_permitidos
        _tr([orden], "R01", "CodTipoPieza de la pieza vs tipos permitidos en la posicion del cargue",
            {"posicion": posicion,
             "cod_tipo_pieza": cod_tipo,
             "tipos_permitidos_posicion": tipos_permitidos or "cualquiera",
             "id_tipo_cargue": id_cargue},
            aplica=bool(tipos_permitidos), resultado=pasa_r01)
        if not pasa_r01:
            _falla_pieza(
                frente, orden,
                f"R01 — Posicion '{posicion}': el tipo de pieza "
                f"'{cod_tipo}' no esta permitido aqui. "
                f"Tipos validos: {tipos_permitidos}.",
            )

        # R02: Boon Edam exclusivo
        aplica_r02 = id_cargue in _CARGUES_BOON_EDAM and cod_tipo in _TIPOS_BOON_EDAM
        pasa_r02 = not aplica_r02 or "BOON EDAM" in cliente
        _tr([orden], "R02", "Cargue Boon Edam: cliente de la pieza vs cliente requerido",
            {"id_tipo_cargue": id_cargue,
             "cargues_boon_edam": sorted(_CARGUES_BOON_EDAM),
             "cod_tipo_pieza": cod_tipo, "tipos_boon_edam": sorted(_TIPOS_BOON_EDAM),
             "cliente_pieza": cliente, "cliente_requerido": "BOON EDAM"},
            aplica=aplica_r02, resultado=pasa_r02)
        if not pasa_r02:
            _falla_pieza(
                frente, orden,
                f"R02 — el Tipo de Cargue {id_cargue} es exclusivo de "
                f"Boon Edam, pero la pieza (tipo {cod_tipo}) es del cliente "
                f"'{datos['Cliente'] or 'desconocido'}'.",
            )

        # R06 / R07: BMW X5 Benteler
        es_x5 = "BMW X5" in vehiculo and "BENTELER DE MEXICO SA DE CV" in cliente
        _tr([orden], "R06", "BMW X5 Benteler PBS: tipo cargue = 3, horno = h2 o s1",
            {"condicion_aplica": "es_X5_Benteler AND es_PBS",
             "vehiculo": vehiculo, "cliente": cliente,
             "es_X5_Benteler": es_x5, "tipo_pieza": tipo_p,
             "tipo_cargue_actual": id_cargue, "tipo_cargue_requerido": 3,
             "horno_actual": horno_codigo, "hornos_requeridos": ["h2", "s1"]},
            aplica=es_x5 and ("WINDSHIELD" in tipo_p or "PANORAMICO" in tipo_p),
            resultado=(id_cargue == 3 and horno_codigo in {"h2", "s1"}) if es_x5 else True)
        _tr([orden], "R07", "BMW X5 Benteler Lateral: tipo cargue = 7/8, horno = h2",
            {"condicion_aplica": "es_X5_Benteler AND es_Lateral",
             "vehiculo": vehiculo, "cliente": cliente,
             "es_X5_Benteler": es_x5, "tipo_pieza": tipo_p,
             "tipo_cargue_actual": id_cargue, "tipos_cargue_requeridos": [7, 8],
             "horno_actual": horno_codigo, "horno_requerido": "h2"},
            aplica=es_x5 and not ("WINDSHIELD" in tipo_p or "PANORAMICO" in tipo_p),
            resultado=(id_cargue in {7, 8} and horno_codigo == "h2") if es_x5 else True)
        if es_x5:
            es_pbs = "WINDSHIELD" in tipo_p or "PANORAMICO" in tipo_p
            if es_pbs:
                if id_cargue != 3:
                    _falla_pieza(
                        frente, orden,
                        f"R06 — (BMW X5 Benteler PBS): debe ir "
                        f"en Cargue tipo 3, pero esta en tipo {id_cargue}.",
                    )
                if horno_codigo not in {"h2", "s1"}:
                    _falla_pieza(
                        frente, orden,
                        f"R06 — (BMW X5 Benteler PBS): debe ir "
                        f"en horno h2 o s1, pero esta en '{horno_codigo}'.",
                    )
            else:
                if id_cargue not in {7, 8}:
                    _falla_pieza(
                        frente, orden,
                        f"R07 — (BMW X5 Benteler Lateral): debe ir "
                        f"en Cargue tipo 7 u 8, pero esta en tipo {id_cargue}.",
                    )
                if horno_codigo != "h2":
                    _falla_pieza(
                        frente, orden,
                        f"R07 — (BMW X5 Benteler Lateral): debe ir "
                        f"en horno h2, pero esta en '{horno_codigo}'.",
                    )

    return frente



# ============================================================================
# FRENTE 3 — INTER-COMPATIBILIDAD DE PIEZAS
# Reglas: R03, R04, R05
# ============================================================================

def _validar_frente_inter_piezas(
    filas: list,
    datos_piezas: dict,
) -> dict:
    """
    Verifica que TODAS las piezas del cargue sean compatibles entre sí.

    R03: No mezclar Soda Lime (SL_PURO) con Borosilicato (CON_BORO)
    R04: Niveles AGP 5/6/7 son exclusivos (no mezclan entre sí ni con 2/3/4)
    R05: Piezas Benteler son exclusivas: mismo cliente y mismo vehículo
    """
    frente = _frente_vacio()
    ordenes_grupo = [str(f.get("Orden", "")).strip() for f in filas]

    composiciones  = {}
    niveles        = {}
    benteler_info  = {}
    no_benteler    = []

    for fila in filas:
        orden  = str(fila.get("Orden", "")).strip()
        datos  = datos_piezas.get(orden, _atributos_vacios())

        composicion = _obtener_composicion(datos["TIPOS_CONCAT"])
        nivel_agp   = datos["NivelAGP"]
        cliente     = datos["Cliente"]
        vehiculo    = datos["Vehiculo"]

        composiciones[orden] = composicion
        niveles[orden]       = nivel_agp

        if "BENTELER" in cliente:
            benteler_info[orden] = vehiculo
        else:
            no_benteler.append(orden)

    # R03: Composicion mixta SL + BORO
    tipos_presentes = {c for c in composiciones.values() if c is not None}
    hay_sl   = "SL_PURO" in tipos_presentes
    hay_boro = "CON_BORO" in tipos_presentes
    pasa_r03 = not (hay_sl and hay_boro)
    _tr(ordenes_grupo, "R03", "Composicion del cargue: no mezclar SL_PURO con CON_BORO",
        {"composiciones_en_cargue": dict(composiciones),
         "tipos_presentes": sorted(tipos_presentes),
         "hay_SL_PURO": hay_sl, "hay_CON_BORO": hay_boro},
        aplica=True, resultado=pasa_r03)
    if not pasa_r03:
        sl_ords   = [o for o, c in composiciones.items() if c == "SL_PURO"]
        boro_ords = [o for o, c in composiciones.items() if c == "CON_BORO"]
        _falla_grupo(
            frente, sl_ords + boro_ords,
            f"R03 — Incompatibilidad de composicion: cargue mezcla Soda Lime "
            f"({sl_ords}) con Borosilicato ({boro_ords}). No pueden coexistir.",
        )

    # R04: Compatibilidad de Nivel AGP
    niveles_presentes    = {n for n in niveles.values() if n != 0}
    exclusivos_en_cargue = niveles_presentes & _NIVELES_EXCLUSIVOS
    mixtos_en_cargue     = niveles_presentes & _NIVELES_MIXTOS
    pasa_r04a = len(exclusivos_en_cargue) <= 1
    pasa_r04b = not (exclusivos_en_cargue and mixtos_en_cargue)
    _tr(ordenes_grupo, "R04", "Compatibilidad de Niveles AGP en el cargue",
        {"niveles_por_orden": dict(niveles),
         "niveles_presentes": sorted(niveles_presentes),
         "exclusivos_en_cargue": sorted(exclusivos_en_cargue),
         "mixtos_en_cargue": sorted(mixtos_en_cargue),
         "niveles_exclusivos": sorted(_NIVELES_EXCLUSIVOS),
         "niveles_mixtos": sorted(_NIVELES_MIXTOS)},
        aplica=True, resultado=pasa_r04a and pasa_r04b)
    if not pasa_r04a:
        ords_excl = [o for o, n in niveles.items() if n in exclusivos_en_cargue]
        _falla_grupo(
            frente, ords_excl,
            f"R04 — Niveles AGP exclusivos incompatibles: Niveles {sorted(exclusivos_en_cargue)}. "
            f"Los niveles 5, 6 y 7 solo pueden convivir consigo mismos.",
        )
    if not pasa_r04b:
        ords_impl = [o for o, n in niveles.items()
                     if n in exclusivos_en_cargue or n in mixtos_en_cargue]
        _falla_grupo(
            frente, ords_impl,
            f"R04 — Niveles AGP incompatibles: mezcla de niveles exclusivos "
            f"{sorted(exclusivos_en_cargue)} con niveles estandar {sorted(mixtos_en_cargue)}. "
            f"Los niveles 5, 6 y 7 no pueden coexistir con piezas de nivel 2, 3 o 4.",
        )

    # R05: Benteler exclusivo
    pasa_r05a = not (benteler_info and no_benteler)
    pasa_r05b = len(set(benteler_info.values())) <= 1
    _tr(ordenes_grupo, "R05", "Piezas Benteler: exclusividad de cliente y vehiculo",
        {"ordenes_benteler": list(benteler_info.keys()),
         "ordenes_no_benteler": no_benteler,
         "vehiculos_benteler_presentes": sorted(set(benteler_info.values()))},
        aplica=bool(benteler_info), resultado=pasa_r05a and pasa_r05b)
    if not pasa_r05a:
        _falla_grupo(
            frente, list(benteler_info.keys()) + no_benteler,
            f"R05 — Cargue Benteler no puede mezclar con otras piezas. "
            f"Ordenes Benteler: {list(benteler_info.keys())} | "
            f"Ordenes de otros clientes: {no_benteler}.",
        )
    if not pasa_r05b:
        vehiculos_distintos = sorted(set(benteler_info.values()))
        _falla_grupo(
            frente, list(benteler_info.keys()),
            f"R05 — Piezas Benteler de distintos vehiculos en el mismo cargue: "
            f"{vehiculos_distintos}. Solo puede haber un vehiculo Benteler por cargue.",
        )

    return frente



# ============================================================================
# FRENTE 4 — ANÁLISIS DE COMPLEJIDAD
# Reglas: R14, R15 + advertencias informativas
# ============================================================================

def _validar_frente_complejidad(
    filas: list,
    datos_piezas: dict,
    horno_codigo: str,
    ref: dict,
) -> dict:
    """
    Verifica las restricciones especiales de piezas complejas.

    R14: Pieza compleja tipo "Solo" → el cargue debe tener exactamente 1 posición.
    R15: Pieza compleja tipo "Molde Lleno/Compañera" → la pieza acompañante debe
         ser un molde lleno (patrón ^R\\d+) o la compañera natural (par L/R, mismo CodVeh).
    Horno: Las piezas complejas con Op_1/Op_2 definidas deben ir en esos hornos.
    Advertencias: Observación, Receta, Temperatura de curvado se reportan informativo.
    """
    frente = _frente_vacio()
    df_complejas     = ref["df_piezas_complejas"]
    posiciones_total = len(filas)

    if df_complejas is None or df_complejas.empty:
        frente["info"].append(
            "Piezas_complejas.xlsx no disponible o vacío — omitida la validación de complejidad."
        )
        return frente

    piezas_enriq = []
    for fila in filas:
        orden   = str(fila.get("Orden", "")).strip()
        datos   = datos_piezas.get(orden, _atributos_vacios())
        cod_veh = datos["CodVehiculo"]
        tipo_p  = datos["TipoPieza"]

        info_cx = obtener_info_compleja(cod_veh, tipo_p, df_complejas)
        piezas_enriq.append({
            "orden":      orden,
            "cod_veh":    cod_veh,
            "tipo_pieza": tipo_p,
            "molde":      str(fila.get("Molde", "")).strip(),
            "info_cx":    info_cx,
        })

    for pe in piezas_enriq:
        orden   = pe["orden"]
        info_cx = pe["info_cx"]

        if info_cx is None:
            _tr([orden], "F4", "Pieza compleja: horno/tipo cargue vs tabla Piezas_complejas",
                {"cod_veh": pe["cod_veh"], "tipo_pieza": pe["tipo_pieza"],
                 "es_pieza_compleja": False},
                aplica=False, resultado=True)
            continue

        tipo_cx  = (info_cx.get("cargue") or "Normal").strip()
        op_1     = info_cx.get("op_1")
        op_2     = info_cx.get("op_2")
        hornos_cx = [h for h in [op_1, op_2] if h]

        # Horno permitido para pieza compleja
        pasa_f4h = not hornos_cx or horno_codigo in hornos_cx
        _tr([orden], "F4", "Pieza compleja: horno actual vs hornos permitidos en Piezas_complejas",
            {"cod_veh": pe["cod_veh"], "tipo_pieza": pe["tipo_pieza"],
             "tipo_cargue_compleja": tipo_cx,
             "horno_actual": horno_codigo,
             "hornos_permitidos_compleja": hornos_cx or "cualquiera"},
            aplica=bool(hornos_cx), resultado=pasa_f4h)
        if not pasa_f4h:
            _falla_pieza(
                frente, orden,
                f"F4/Horno — (pieza compleja): horno '{horno_codigo}' "
                f"no esta entre los hornos permitidos segun Piezas_complejas.xlsx: {hornos_cx}.",
            )

        # R14: cargue tipo "Solo"
        pasa_r14 = not (tipo_cx == "Solo") or posiciones_total == 1
        _tr([orden], "R14", "Pieza compleja 'Solo': posiciones del cargue vs 1 (maximo)",
            {"tipo_pieza_compleja": tipo_cx,
             "posiciones_cargue": posiciones_total,
             "posiciones_requeridas_solo": 1},
            aplica=tipo_cx == "Solo", resultado=pasa_r14)
        if not pasa_r14:
            _falla_pieza(
                frente, orden,
                f"R14 — (pieza compleja 'Solo'): debe ir en un "
                f"cargue de exactamente 1 posicion, pero este cargue tiene {posiciones_total}.",
            )

        # R15: cargue tipo "Molde Lleno / Companera"
        aplica_r15 = tipo_cx == "Molde Lleno / Companera" and posiciones_total > 1
        if aplica_r15:
            otras = [p for p in piezas_enriq if p["orden"] != orden]
            pasa_r15 = False
            for otra in otras:
                if es_molde_lleno(otra["molde"]):
                    pasa_r15 = True
                    break
                if _es_companera_simple(pe, otra):
                    pasa_r15 = True
                    break
            nombres_otras = [p["orden"] for p in otras]
            _tr([orden], "R15", "Pieza compleja 'Molde Lleno/Companera': acompa\u00f1ante valido en cargue",
                {"tipo_pieza_compleja": tipo_cx,
                 "otras_ordenes": nombres_otras,
                 "otros_moldes": [p["molde"] for p in otras],
                 "requiere": "molde_lleno (^R\\d+) o companera_natural (par L/R mismo vehiculo)"},
                aplica=True, resultado=pasa_r15)
            if not pasa_r15:
                _falla_pieza(
                    frente, orden,
                    f"R15 — (pieza compleja 'Molde Lleno / Companera'): "
                    f"la(s) pieza(s) {nombres_otras} no son un molde lleno (^R\\d+) "
                    f"ni la companera natural valida (par L/R, mismo vehiculo).",
                )
        else:
            _tr([orden], "R15", "Pieza compleja 'Molde Lleno/Companera': acompa\u00f1ante valido en cargue",
                {"tipo_pieza_compleja": tipo_cx,
                 "condicion_aplica": "tipo==Molde Lleno/Companera AND posiciones>1",
                 "posiciones_cargue": posiciones_total},
                aplica=False, resultado=True)

        _agregar_advertencias_complejas(frente, pe, df_complejas, orden)

    return frente



def _es_companera_simple(pe_a: dict, pe_b: dict) -> bool:
    """
    Verifica si pe_b es la compañera natural de pe_a:
      1. Mismo CodVehiculo
      2. Mismo nombre base de pieza (sin el número final)
      3. Los números finales forman un par válido de _PARES_COMPANERAS
    """
    cod_veh_a = pe_a.get("cod_veh", "")
    cod_veh_b = pe_b.get("cod_veh", "")
    if cod_veh_a != cod_veh_b or not cod_veh_a:
        return False

    nombre_a = pe_a.get("tipo_pieza", "")
    nombre_b = pe_b.get("tipo_pieza", "")
    base_a   = re.sub(r'\d+\s*$', '', nombre_a).strip()
    base_b   = re.sub(r'\d+\s*$', '', nombre_b).strip()

    if base_a.lower() != base_b.lower():
        return False

    m_a = re.search(r'(\d+)\s*$', nombre_a)
    m_b = re.search(r'(\d+)\s*$', nombre_b)
    if not m_a or not m_b:
        return False

    n_a = int(m_a.group(1))
    n_b = int(m_b.group(1))
    par_de_a = _PARES_COMPANERAS.get(n_a) or _PARES_COMPANERAS_INV.get(n_a)
    return par_de_a == n_b


def _agregar_advertencias_complejas(frente: dict, pe: dict, df_complejas, orden: str):
    """Agrega advertencias informativas de Observación, Receta y Temperatura."""
    cod_veh  = pe.get("cod_veh", "")
    tipo_p   = pe.get("tipo_pieza", "")
    if not cod_veh or not tipo_p:
        return

    mask = (
        df_complejas["Cod_Veh"].astype(str).str.strip() == cod_veh
    ) & (
        df_complejas["Pieza"].astype(str).str.strip() == tipo_p
    )
    filas_cx = df_complejas[mask]
    if filas_cx.empty:
        return

    fila = filas_cx.iloc[0]
    for col in ["Observación", "Receta", "Temperatura de curvado", "Especificaciones del molde"]:
        if col not in fila.index:
            continue
        val = fila.get(col)
        val_str = str(val).strip() if val is not None else ""
        if val_str and val_str.lower() not in ("nan", "none", ""):
            frente["advertencias"].append(
                f"Orden {orden} — {col}: {val_str}"
            )


# ============================================================================
# FRENTE 5 — ESTADO DEL HERRAMENTAL
# Regla: R11
# ============================================================================

def _validar_frente_herramental(filas: list, ref: dict) -> dict:
    """
    Verifica el estado de cada herramental (molde) contra el caché de moldes.

    R11a: Repetición 0/00/000 → inválida para producción.
    R11b: Estado "ALERTA" en el caché → herramental requiere mantenimiento.
    R11c: alerta_nivel_alto == True → herramental fue usado con Nivel AGP ≥ 5.
    Advertencia: Estado "PRECAUCION" (≥80% del límite de usos).
    """
    frente      = _frente_vacio()
    molds_cache = ref["molds_cache"]
    _REP_INV    = {"0", "00", "000"}

    for fila in filas:
        orden     = str(fila.get("Orden", "")).strip()
        molde_raw = str(fila.get("Molde", "")).strip()
        rep_raw   = str(fila.get("Repeticion", "")).strip()

        # R11a: Repeticion invalida
        pasa_r11a = bool(rep_raw) and rep_raw not in _REP_INV
        _tr([orden], "R11", "Repeticion del molde: valor valido (no 0/00/000)",
            {"molde": molde_raw, "repeticion": rep_raw,
             "repeticiones_invalidas": sorted(_REP_INV)},
            aplica=True, resultado=pasa_r11a)
        if not pasa_r11a:
            _falla_pieza(
                frente, orden,
                f"R11 — la repeticion '{rep_raw}' no es valida. "
                f"Repeticiones 0, 00 y 000 estan reservadas y no se usan en produccion.",
            )
            continue

        if not molde_raw:
            frente["info"].append(
                f"sin campo Molde informado — se omite validación de herramental."
            )
            continue

        molde_datos = _buscar_en_cache(molde_raw, rep_raw, molds_cache)

        if molde_datos is None:
            _tr([orden], "R11", "Estado del herramental en molds_cache",
                {"molde": molde_raw, "repeticion": rep_raw,
                 "en_molds_cache": False},
                aplica=True, resultado=True)  # No bloqueante: se reporta como info
            frente["info"].append(
                f"herramental '{molde_raw}' Rep={rep_raw} "
                f"no encontrado en molds_cache.json — no se pudo validar su estado."
            )
            continue

        estado    = molde_datos.get("estadoContador", "OK")
        alerta_n  = molde_datos.get("alertaNivelAlto", False)
        usos      = molde_datos.get("cantidadUsos", 0)
        limite    = molde_datos.get("limiteUsos", 9999)
        restantes = max(0, limite - usos)
        clave     = molde_datos.get("clave", molde_raw)

        pasa_r11bc = estado != "ALERTA" and not alerta_n
        _tr([orden], "R11", "Estado del herramental en molds_cache",
            {"molde": clave, "repeticion": rep_raw,
             "estado_contador": estado, "alerta_nivel_alto": alerta_n,
             "usos_actuales": usos, "limite_usos": limite,
             "restantes": restantes},
            aplica=True, resultado=pasa_r11bc)
        if estado == "ALERTA":
            _falla_pieza(
                frente, orden,
                f"R11 — el herramental '{clave}' esta en ALERTA "
                f"({usos}/{limite} usos). Requiere mantenimiento.",
            )
        elif alerta_n:
            _falla_pieza(
                frente, orden,
                f"R11 — el herramental '{clave}' tiene alerta activa por "
                f"uso con piezas de Nivel AGP >= 5. Estado actual: {estado}.",
            )
        elif estado == "PRECAUCION":
            frente["advertencias"].append(
                f"el herramental '{clave}' está en PRECAUCIÓN "
                f"({usos}/{limite} usos — {restantes} uso(s) restante(s) antes del límite).",
            )
        else:
            frente["info"].append(
                f"herramental '{clave}' -> OK "
                f"({usos}/{limite} usos, {restantes} restante(s)).",
            )

    return frente


def _buscar_en_cache(molde_raw: str, repeticion: str, molds_cache: dict) -> Optional[dict]:
    """
    Localiza el herramental en el caché probando variantes del nombre.

    El caché usa clave: "{CodNorm} {Version} {Pieza} {Repeticion}"
    Ej: "1110 000 000 1"

    El campo Molde de SF_Cargue_SAP_Hornos puede ser:
      - "M1234 001 001"             (sin descripción)
      - "M 1110 00 00 Molde Anillo" (con descripción textual — CASO REAL BD)
      - "M1234.001.001"             (con puntos)
    """
    rep_str = str(repeticion).strip()

    # ── Extraer solo los segmentos numéricos del campo Molde ────────────────
    # "M 1110 00 00 Molde de Anillo" → ["1110", "00", "00"] → "1110 00 00"
    nums = re.findall(r'\d+', molde_raw)
    if not nums:
        return None
    molde_nums = " ".join(nums)  # "1110 00 00"

    # ── Intento 1: clave exacta (solo numérica + repetición) ─────────────────
    clave_exacta = f"{molde_nums} {rep_str}"
    if clave_exacta in molds_cache:
        return molds_cache[clave_exacta]

    # ── Intento 2: comparar normalizando padding de ceros ─────────────────────
    # El cache puede tener "000" donde el molde tiene "00", o viceversa.
    # Convertimos cada segmento a int para quitar zeros extras: "00" → 0 → "0"
    def _normalizar_nums(num_list: list) -> str:
        return " ".join(str(int(n)) for n in num_list)

    molde_norm = _normalizar_nums(nums)

    for clave, datos in molds_cache.items():
        rep_cache = str(datos.get("repeticion", "")).strip()
        if rep_cache != rep_str:
            continue
        # Quitar el último token (repetición) y normalizar los numéricos de la clave
        partes_clave = clave.split()[:-1]  # excluye el token de repetición
        if not partes_clave:
            continue
        # Verificar si son todos numéricos (deberían serlo en el cache)
        nums_clave = [p for p in partes_clave if p.isdigit() or re.match(r'^\d+$', p)]
        if not nums_clave:
            continue
        clave_norm = _normalizar_nums(nums_clave)
        if molde_norm == clave_norm:
            return datos

    return None



# ============================================================================
# FUNCIÓN PÚBLICA PRINCIPAL
# ============================================================================

def validar_cargue(filas: list) -> dict:
    """
    Auditoría multidimensional de un cargue — gate-keeper de 5 frentes.

    Recibe los mismos campos que registra la Power App en dbo.SF_Cargue_SAP_Hornos
    para un Cargue_Unico completo (una entrada por pieza/posición del cargue):

        Orden        : str       — número de orden de producción
        Horno        : str       — nombre BD largo ("01-HCV002") o código corto ("h2")
        Tipo_Cargue  : str       — "Cargue 3" o simplemente "3"
        Posicion     : str       — letra de posición dentro del cargue ("A", "B", ...)
        Molde        : str       — nombre del molde curvado tal como viene de la Power App
        Repeticion   : int|str   — número de repetición del molde
        Cargue_Unico : str       — identificador único del cargue (solo informativo)

    Desde esos datos mínimos consulta SQL para enriquecer con: NivelAGP,
    CodTipoPieza, ZFER, Cliente, Vehiculo, CodVehiculo, TipoPieza,
    TIPOS_CONCAT (BORO/SL), ESPESORES_CONCAT.

    Retorna un dict con:
        es_apto      : bool    — True si el cargue pasa todos los frentes
        resumen      : str     — Descripción del resultado
        frentes      : dict    — Detalle por frente (horno, compatibilidad,
                                 inter_piezas, complejidad, herramental)
        alertas      : [str]   — Restricciones incumplidas que BLOQUEAN el cargue
        advertencias : [str]   — Avisos que no bloquean pero deben revisarse
        info         : [str]   — Información adicional sobre herramentales, etc.
    """
    FRENTE_NOMBRES = ["horno", "compatibilidad", "inter_piezas", "complejidad", "herramental"]

    if not filas:
        return _build_resultado(
            frentes={k: _frente_vacio() for k in FRENTE_NOMBRES},
            alertas=["Input vacío: no se recibieron filas para validar."],
            advertencias=[],
            info=[],
        )

    _limpiar()   # reset del acumulador de traza para este cargue

    print(f"\n{'=' * 60}")
    print(f"VALIDADOR DE CARGUES — {len(filas)} pieza(s) a auditar")
    cargue_unico = filas[0].get("Cargue_Unico", "N/A")
    print(f"Cargue_Unico : {cargue_unico}")

    # ── 1. Normalizar horno ───────────────────────────────────────────────────
    horno_raw    = str(filas[0].get("Horno", "")).strip()
    horno_codigo = _normalizar_horno(horno_raw)
    print(f"Horno        : '{horno_raw}' -> código corto: '{horno_codigo}'")

    # Verificar que el codigo es reconocido
    if horno_codigo not in _CODIGOS_HORNOS_VALIDOS:
        return _build_resultado(
            frentes={k: _frente_vacio() for k in FRENTE_NOMBRES},
            alertas=[
                f"Horno '{horno_raw}' no reconocido. "
                f"Nombres BD validos: {sorted(_NOMBRES_BD_HORNOS)} "
                f"o codigos cortos: {sorted(_CODIGOS_HORNOS_VALIDOS)}"
            ],
            advertencias=[],
            info=[],
        )

    # ── 2. Extraer id_cargue ──────────────────────────────────────────────────
    tipo_cargue_str = str(filas[0].get("Tipo_Cargue", "")).strip()
    id_cargue       = _extraer_id_cargue(tipo_cargue_str)
    print(f"Tipo_Cargue  : '{tipo_cargue_str}' -> id_cargue: {id_cargue}")

    if id_cargue is None:
        return _build_resultado(
            frentes={k: _frente_vacio() for k in FRENTE_NOMBRES},
            alertas=[
                f"No se pudo determinar el ID de cargue desde '{tipo_cargue_str}'. "
                f"Se esperaba algo como 'Cargue 3' o simplemente '3'."
            ],
            advertencias=[],
            info=[],
        )

    # ── 3. Cargar referencias estáticas (lazy) ────────────────────────────────
    ref = _cargar_referencias_estaticas()

    # ── 3b. Inyectar molds_cache fresco (se actualiza en cada cargue) ─────────
    ref = {**ref, "molds_cache": _cargar_molds_cache()}

    # ── 4. Override de hornos por ZFER ────────────────────────────────────────
    print("   Consultando CAL_App_HornosPorZFER (override de hornos)...")
    try:
        override_map = obtener_hornos_por_zfer()
    except Exception as e:
        print(f"   [!]  No se pudo consultar CAL_App_HornosPorZFER: {e}")
        override_map = {}

    # ── 5. Enriquecer piezas desde SQL ────────────────────────────────────────
    ordenes = [str(f.get("Orden", "")).strip() for f in filas]
    print(f"   Enriqueciendo {len(ordenes)} pieza(s) desde SQL Server...")
    datos_piezas = _enriquecer_piezas(ordenes)

    for orden in ordenes:
        d = datos_piezas.get(orden, {})
        nivel = d.get("NivelAGP", "?")
        tipo  = d.get("TipoPieza", "?")
        zfer  = d.get("ZFER", "?")
        comp  = _obtener_composicion(d.get("TIPOS_CONCAT", "")) or "N/D"
        print(f"   Nivel={nivel}, Tipo={tipo}, ZFER={zfer}, Composición={comp}")

    print(f"{'=' * 60}")

    # ── 6. Ejecutar los 5 frentes de validación ───────────────────────────────
    print("   [F1] Validando horno...")
    frente_horno = _validar_frente_horno(
        filas, datos_piezas, horno_codigo, id_cargue, ref, override_map
    )

    print("   [F2] Validando compatibilidad de cargue...")
    frente_compat = _validar_frente_compatibilidad(
        filas, datos_piezas, horno_codigo, id_cargue, ref
    )

    print("   [F3] Validando inter-compatibilidad de piezas...")
    frente_inter = _validar_frente_inter_piezas(filas, datos_piezas)

    print("   [F4] Validando complejidad de piezas...")
    frente_comp = _validar_frente_complejidad(filas, datos_piezas, horno_codigo, ref)

    print("   [F5] Validando estado del herramental...")
    frente_herr = _validar_frente_herramental(filas, ref)

    frentes = {
        "horno":          frente_horno,
        "compatibilidad": frente_compat,
        "inter_piezas":   frente_inter,
        "complejidad":    frente_comp,
        "herramental":    frente_herr,
    }

    # ── 7. Consolidar alertas / advertencias / info ───────────────────────────
    alertas      = []
    advertencias = []
    info         = []

    for f in frentes.values():
        alertas.extend(f.get("fallos", []))
        advertencias.extend(f.get("advertencias", []))
        info.extend(f.get("info", []))

    resultado = _build_resultado(frentes, alertas, advertencias, info)

    # ── 8. Log de resultado ───────────────────────────────────────────────────
    icono = "[OK]" if resultado["es_apto"] else "[ERROR]"
    print(f"\n{icono} {resultado['resumen']}")
    if alertas:
        print(f"   Alertas bloqueantes ({len(alertas)}):")
        for a in alertas:
            print(f"      • {a}")
    if advertencias:
        print(f"   Advertencias ({len(advertencias)}):")
        for w in advertencias:
            print(f"      [!]  {w}")
    if info:
        print(f"   Info ({len(info)}):")
        for i in info:
            print(f"      [I]  {i}")
    print(f"{'=' * 60}\n")

    resultado["datos_piezas"] = datos_piezas   # expuesto para validacion_logger
    return resultado
