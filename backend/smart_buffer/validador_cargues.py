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


# ============================================================================
# CONSTANTES
# ============================================================================

# Mapeo inverso: nombre BD largo → código corto ("01-HCV002" → "h2")
_MAPEO_INVERSO_HORNOS: dict = {v: k for k, v in MAPEO_HORNOS.items()}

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


def _cargar_referencias_estaticas() -> dict:
    """
    Carga (lazy, una vez por proceso) los archivos de referencia estáticos:
      - Cargues_BD.xlsx   → definiciones de cargue, posiciones, hornos
      - TablasVista_PrioridadHornos.xlsx → XLS_PZHORNOS, ZFERCOMPLEJOS, TAMANO
      - Piezas_complejas.xlsx
      - molds_cache.json
    """
    global _REF_CACHE
    if _REF_CACHE:
        return _REF_CACHE

    print("   [Validador] Cargando referencias estáticas...")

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

    # 4. Caché de herramentales
    molds_cache: dict = {}
    try:
        with open(_MOLDS_CACHE_PATH, "r", encoding="utf-8") as f:
            molds_list = json.load(f)
        molds_cache = {item["clave"]: item for item in molds_list}
        print(f"   [Validador] molds_cache.json: {len(molds_cache)} herramentales")
    except Exception as e:
        print(f"   [Validador] [!]  molds_cache.json no disponible: {e}")

    _REF_CACHE = {
        "def_por_id":          def_por_id,
        "xls_pzhornos":        xls_pzhornos,
        "xls_zfercomplejos":   xls_zfercomplejos,
        "xls_tamano":          xls_tamano,
        "df_piezas_complejas": df_piezas_complejas,
        "molds_cache":         molds_cache,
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

    # ── 2. TCAL_CALENDARIO → CodVehiculo ─────────────────────────────────────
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


def _normalizar_horno(horno_raw: str) -> str:
    """Convierte nombre largo ('01-HCV002') o corto ('h2') a código corto."""
    codigo = _MAPEO_INVERSO_HORNOS.get(horno_raw.strip(), horno_raw.strip())
    return codigo


# ============================================================================
# HELPERS DE RESULTADO
# ============================================================================

def _frente_vacio() -> dict:
    return {"ok": True, "fallos": [], "advertencias": [], "info": []}


def _falla_en(frente: dict, msg: str) -> None:
    frente["ok"] = False
    frente["fallos"].append(msg)


def _build_resultado(frentes: dict, alertas: list, advertencias: list, info: list) -> dict:
    es_apto = len(alertas) == 0
    if es_apto:
        resumen = "OK Cargue APROBADO — todos los frentes de validación superados."
    else:
        fallidos = [k for k, v in frentes.items() if not v["ok"]]
        resumen  = f"ERROR Cargue RECHAZADO — fallo(s) en frente(s): {', '.join(fallidos)}."
    return {
        "es_apto":      es_apto,
        "resumen":      resumen,
        "frentes":      frentes,
        "alertas":      alertas,
        "advertencias": advertencias,
        "info":         info,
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

    # R12: Horno compatible con el tipo de cargue
    if id_cargue in def_por_id:
        hornos_validos = def_por_id[id_cargue].hornos_compatibles
        if hornos_validos and horno_codigo not in hornos_validos:
            _falla_en(
                frente,
                f"R12 — El horno '{horno_codigo}' no es compatible con el Tipo de Cargue {id_cargue}. "
                f"Hornos válidos para este tipo: {hornos_validos}.",
            )
    else:
        _falla_en(
            frente,
            f"R12 — El Tipo de Cargue {id_cargue} no existe en Cargues_BD.xlsx "
            f"o está marcado como INACTIVO (no se puede continuar la validación de horno).",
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

        # R13: Override de horno por ZFER (mayor prioridad que reglas generales)
        if zfer and zfer in override_map:
            ov    = override_map[zfer]
            hornos_ov = [h for h in [ov.get("primer"), ov.get("segundo")] if h]
            if hornos_ov and horno_codigo not in hornos_ov:
                _falla_en(
                    frente,
                    f"R13 — Orden {orden} (ZFER {zfer}): el ZFER tiene asignación manual de hornos "
                    f"en CAL_App_HornosPorZFER → {hornos_ov}, pero el cargue está en '{horno_codigo}'.",
                )

        # BORO: composición CON_BORO requiere horno específico
        if composicion == "CON_BORO" and horno_codigo not in _HORNOS_BORO:
            _falla_en(
                frente,
                f"R03/BORO — Orden {orden}: la pieza contiene vidrio Borosilicato (BORO) "
                f"y el horno '{horno_codigo}' no está habilitado para BORO. "
                f"Hornos válidos para BORO: {sorted(_HORNOS_BORO)}.",
            )

        # R08: H9 exclusivo
        if horno_codigo == "h9":
            if nivel_agp != 3:
                _falla_en(
                    frente,
                    f"R08 — Orden {orden}: el horno H9 solo acepta piezas de Nivel AGP = 3, "
                    f"pero esta pieza es Nivel {nivel_agp}.",
                )
            if "WINDSHIELD" not in tipo_pieza and "BACKLITE" not in tipo_pieza:
                _falla_en(
                    frente,
                    f"R08 — Orden {orden}: el horno H9 solo acepta tipos WINDSHIELD o BACKLITE, "
                    f"pero el tipo de pieza es '{tipo_pieza}'.",
                )

        # R09 y R10: H2 + Parabrisas
        if horno_codigo == "h2" and "WINDSHIELD" in tipo_pieza:
            count_12 = sum(
                1 for e in espesores if e.startswith("12") and e in ("12", "12.0", "12,0")
            )
            count_10 = sum(
                1 for e in espesores if e.startswith("10") and e in ("10", "10.0", "10,0")
            )

            if count_12 >= 1:
                _falla_en(
                    frente,
                    f"R09 — Orden {orden}: Parabrisas (PBS) con cristal de 12mm no puede "
                    f"procesarse en el horno H2. Espesores detectados: {espesores}.",
                )

            if count_10 >= 2 and posiciones_del_cargue > 1:
                _falla_en(
                    frente,
                    f"R10 — Orden {orden}: Parabrisas con 2 cristales de 10mm en H2 solo puede "
                    f"ir en un cargue de 1 posición (Solo), pero este cargue tiene "
                    f"{posiciones_del_cargue} posición(es). Espesores: {espesores}.",
                )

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

    # R16: Tipo de Cargue inactivo o inexistente
    if id_cargue not in def_por_id:
        _falla_en(
            frente,
            f"R16 — El Tipo de Cargue {id_cargue} no existe o está marcado como INACTIVO "
            f"en Cargues_BD.xlsx y no puede utilizarse.",
        )
        return frente  # Sin definición no podemos continuar

    definicion       = def_por_id[id_cargue]
    posiciones_config = definicion.posiciones_config  # {posicion → [tipos_permitidos]}

    for fila in filas:
        orden    = str(fila.get("Orden", "")).strip()
        posicion = str(fila.get("Posicion", "")).strip().upper()
        datos    = datos_piezas.get(orden, _atributos_vacios())

        cod_tipo = datos["CodTipoPieza"]
        cliente  = datos["Cliente"]
        vehiculo = datos["Vehiculo"]
        tipo_p   = datos["TipoPieza"]

        # R01: Tipo de pieza permitido en la posición
        tipos_permitidos = posiciones_config.get(posicion, [])
        if tipos_permitidos and cod_tipo not in tipos_permitidos:
            _falla_en(
                frente,
                f"R01 — Orden {orden}, Posición '{posicion}': el tipo de pieza "
                f"'{cod_tipo}' no está permitido aquí. "
                f"Tipos válidos para esta posición: {tipos_permitidos}.",
            )

        # R02: Boon Edam exclusivo
        if id_cargue in _CARGUES_BOON_EDAM:
            if cod_tipo in _TIPOS_BOON_EDAM and "BOON EDAM" not in cliente:
                _falla_en(
                    frente,
                    f"R02 — Orden {orden}: el Tipo de Cargue {id_cargue} es exclusivo de "
                    f"cliente Boon Edam, pero la pieza (tipo {cod_tipo}) pertenece al cliente "
                    f"'{datos['Cliente'] or 'desconocido'}'.",
                )

        # R06 / R07: BMW X5 Benteler
        es_x5 = "BMW X5" in vehiculo and "BENTELER DE MEXICO SA DE CV" in cliente
        if es_x5:
            es_pbs = "WINDSHIELD" in tipo_p or "PANORAMICO" in tipo_p
            if es_pbs:
                if id_cargue != 3:
                    _falla_en(
                        frente,
                        f"R06 — Orden {orden} (BMW X5 Benteler - Parabrisas): debe ir "
                        f"en Cargue tipo 3, pero está asignado al Cargue tipo {id_cargue}.",
                    )
                if horno_codigo not in {"h2", "s1"}:
                    _falla_en(
                        frente,
                        f"R06 — Orden {orden} (BMW X5 Benteler - Parabrisas): debe ir "
                        f"en horno h2 o s1, pero está en '{horno_codigo}'.",
                    )
            else:
                if id_cargue not in {7, 8}:
                    _falla_en(
                        frente,
                        f"R07 — Orden {orden} (BMW X5 Benteler - Lateral): debe ir "
                        f"en Cargue tipo 7 u 8, pero está en Cargue tipo {id_cargue}.",
                    )
                if horno_codigo != "h2":
                    _falla_en(
                        frente,
                        f"R07 — Orden {orden} (BMW X5 Benteler - Lateral): debe ir "
                        f"en horno h2, pero está en '{horno_codigo}'.",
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

    composiciones  = {}
    niveles        = {}
    benteler_info  = {}   # {orden: vehiculo}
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

    # R03: Composición mixta SL + BORO
    tipos_presentes = {c for c in composiciones.values() if c is not None}
    if "SL_PURO" in tipos_presentes and "CON_BORO" in tipos_presentes:
        sl_ords   = [o for o, c in composiciones.items() if c == "SL_PURO"]
        boro_ords = [o for o, c in composiciones.items() if c == "CON_BORO"]
        _falla_en(
            frente,
            f"R03 — Incompatibilidad de composición: el cargue mezcla vidrio Soda Lime "
            f"(Órdenes: {sl_ords}) con vidrio Borosilicato "
            f"(Órdenes: {boro_ords}). No pueden coexistir en el mismo cargue.",
        )

    # R04: Compatibilidad de Nivel AGP
    niveles_presentes  = {n for n in niveles.values() if n != 0}
    exclusivos_en_cargue = niveles_presentes & _NIVELES_EXCLUSIVOS
    mixtos_en_cargue     = niveles_presentes & _NIVELES_MIXTOS

    if len(exclusivos_en_cargue) > 1:
        _falla_en(
            frente,
            f"R04 — Niveles AGP exclusivos incompatibles: el cargue contiene piezas "
            f"de Niveles {sorted(exclusivos_en_cargue)}. Los niveles 5, 6 y 7 solo pueden "
            f"convivir consigo mismos (no entre niveles distintos del grupo).",
        )

    if exclusivos_en_cargue and mixtos_en_cargue:
        _falla_en(
            frente,
            f"R04 — Niveles AGP incompatibles: el cargue mezcla niveles exclusivos "
            f"{sorted(exclusivos_en_cargue)} con niveles mixtos {sorted(mixtos_en_cargue)}. "
            f"Los niveles 5, 6 y 7 no pueden coexistir con piezas de nivel 2, 3 o 4.",
        )

    # R05: Benteler exclusivo
    if benteler_info and no_benteler:
        _falla_en(
            frente,
            f"R05 — Un cargue Benteler no puede mezclar con piezas de otros clientes. "
            f"Órdenes Benteler: {list(benteler_info.keys())} | "
            f"Órdenes de otros clientes: {no_benteler}.",
        )

    if len(set(benteler_info.values())) > 1:
        vehiculos_distintos = sorted(set(benteler_info.values()))
        _falla_en(
            frente,
            f"R05 — Piezas Benteler de distintos vehículos en el mismo cargue. "
            f"Vehículos detectados: {vehiculos_distintos}. "
            f"Solo puede haber un vehículo Benteler por cargue.",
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

    # Enriquecer cada fila con su info de pieza compleja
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
            continue  # Pieza no-compleja → sin restricción especial

        tipo_cx  = (info_cx.get("cargue") or "Normal").strip()
        op_1     = info_cx.get("op_1")
        op_2     = info_cx.get("op_2")
        hornos_cx = [h for h in [op_1, op_2] if h]

        # Verificar horno permitido para piezas complejas
        if hornos_cx and horno_codigo not in hornos_cx:
            _falla_en(
                frente,
                f"F4/Horno — Orden {orden} (pieza compleja): el horno '{horno_codigo}' "
                f"no está entre los hornos permitidos para esta pieza según "
                f"Piezas_complejas.xlsx: {hornos_cx}.",
            )

        # R14: cargue tipo "Solo" → exactamente 1 posición
        if tipo_cx == "Solo" and posiciones_total != 1:
            _falla_en(
                frente,
                f"R14 — Orden {orden} (pieza compleja tipo 'Solo'): debe ir en un "
                f"cargue de exactamente 1 posición, pero este cargue tiene "
                f"{posiciones_total} posición(es).",
            )

        # R15: cargue tipo "Molde Lleno / Compañera"
        if tipo_cx == "Molde Lleno / Compañera" and posiciones_total > 1:
            otras = [p for p in piezas_enriq if p["orden"] != orden]
            for otra in otras:
                # ¿Es molde lleno?
                if es_molde_lleno(otra["molde"]):
                    break  # OK
                # ¿Es compañera natural (par L/R del mismo CodVeh)?
                if _es_companera_simple(pe, otra):
                    break  # OK
            else:
                nombres_otras = [p["orden"] for p in otras]
                _falla_en(
                    frente,
                    f"R15 — Orden {orden} (pieza compleja 'Molde Lleno / Compañera'): "
                    f"la(s) pieza(s) acompañante(s) {nombres_otras} no son un molde lleno "
                    f"(patrón ^R\\d+) ni la compañera natural válida (par L/R, mismo vehículo).",
                )

        # Advertencias informativas del Excel de complejas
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

        # R11a: Repetición inválida
        if not rep_raw or rep_raw in _REP_INV:
            _falla_en(
                frente,
                f"R11 — Orden {orden}: la repetición '{rep_raw}' no es válida. "
                f"Repeticiones 0, 00 y 000 están reservadas y no se usan en producción.",
            )
            continue

        if not molde_raw:
            frente["info"].append(
                f"Orden {orden}: sin campo Molde informado — se omite validación de herramental."
            )
            continue

        molde_datos = _buscar_en_cache(molde_raw, rep_raw, molds_cache)

        if molde_datos is None:
            frente["info"].append(
                f"Orden {orden}: herramental '{molde_raw}' Rep={rep_raw} "
                f"no encontrado en molds_cache.json — no se pudo validar su estado."
            )
            continue

        estado    = molde_datos.get("estadoContador", "OK")
        alerta_n  = molde_datos.get("alertaNivelAlto", False)
        usos      = molde_datos.get("cantidadUsos", 0)
        limite    = molde_datos.get("limiteUsos", 9999)
        restantes = max(0, limite - usos)
        clave     = molde_datos.get("clave", molde_raw)

        # R11b: Estado ALERTA
        if estado == "ALERTA":
            _falla_en(
                frente,
                f"R11 — Orden {orden}: el herramental '{clave}' está en estado ALERTA "
                f"({usos}/{limite} usos). Requiere mantenimiento antes de su próximo uso.",
            )
        elif alerta_n:
            # R11c: Usado con Nivel AGP alto
            _falla_en(
                frente,
                f"R11 — Orden {orden}: el herramental '{clave}' tiene alerta activa por "
                f"uso con piezas de Nivel AGP ≥ 5. Estado actual: {estado}.",
            )
        elif estado == "PRECAUCION":
            frente["advertencias"].append(
                f"Orden {orden}: el herramental '{clave}' está en PRECAUCIÓN "
                f"({usos}/{limite} usos — {restantes} uso(s) restante(s) antes del límite).",
            )
        else:
            frente["info"].append(
                f"Orden {orden}: herramental '{clave}' -> OK "
                f"({usos}/{limite} usos, {restantes} restante(s)).",
            )

    return frente


def _buscar_en_cache(molde_raw: str, repeticion: str, molds_cache: dict) -> Optional[dict]:
    """
    Localiza el herramental en el caché probando variantes del nombre.

    El caché usa clave con formato: "{CodNorm} {Version} {Pieza} {Repeticion}"
    El campo Molde de SF_Cargue_SAP_Hornos puede ser:
      - "M1234 001 001"  (con prefijo M)
      - "1234 001 001"   (sin prefijo)
      - "M1234.001.001"  (con puntos)
    """
    # Normalizar: quitar prefijo M y reemplazar puntos por espacios
    molde_limpio  = re.sub(r'^M\s*', '', molde_raw.strip(), flags=re.IGNORECASE).strip()
    molde_normal  = molde_limpio.replace(".", " ").strip()
    rep_str       = str(repeticion).strip()

    # Intento 1: clave exacta construida
    clave_exacta = f"{molde_normal} {rep_str}"
    if clave_exacta in molds_cache:
        return molds_cache[clave_exacta]

    # Intento 2: búsqueda por coincidencia de segmentos numéricos y repetición
    molde_sin_espacios = molde_normal.replace(" ", "")
    for clave, datos in molds_cache.items():
        rep_cache = str(datos.get("repeticion", "")).strip()
        if rep_cache != rep_str:
            continue
        # Comparar los segmentos del molde ignorando el padding de ceros
        clave_sin_rep    = " ".join(clave.split()[:-1])  # quitar último token (rep)
        clave_sin_esp    = clave_sin_rep.replace(" ", "")
        if molde_sin_espacios == clave_sin_esp:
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

    print(f"\n{'=' * 60}")
    print(f"VALIDADOR DE CARGUES — {len(filas)} pieza(s) a auditar")
    cargue_unico = filas[0].get("Cargue_Unico", "N/A")
    print(f"Cargue_Unico : {cargue_unico}")

    # ── 1. Normalizar horno ───────────────────────────────────────────────────
    horno_raw    = str(filas[0].get("Horno", "")).strip()
    horno_codigo = _normalizar_horno(horno_raw)
    print(f"Horno        : '{horno_raw}' -> código corto: '{horno_codigo}'")

    # Verificar que el código es reconocido
    if horno_codigo not in MAPEO_HORNOS:
        return _build_resultado(
            frentes={k: _frente_vacio() for k in FRENTE_NOMBRES},
            alertas=[
                f"Horno '{horno_raw}' no reconocido. "
                f"Hornos válidos: {list(MAPEO_HORNOS.keys())} "
                f"o sus equivalentes en BD: {list(MAPEO_HORNOS.values())}"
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
        print(f"   Orden {orden}: Nivel={nivel}, Tipo={tipo}, ZFER={zfer}, Composición={comp}")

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

    return resultado
