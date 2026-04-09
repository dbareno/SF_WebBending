# -*- coding: utf-8 -*-
"""
validacion_logger.py
====================
Logger de depuracion para validador_cargues.py.
SOLO PARA USO EN FASE DE PRUEBAS. No se incluye en produccion.

Modo de uso:
    # En test_validador.py, despues de llamar validar_cargue():
    from backend.smart_buffer.validacion_logger import imprimir_traza
    resultado = validar_cargue(filas)
    imprimir_traza(resultado, filas)

    # Para desactivar sin tocar el codigo:
    DEBUG_VALIDACIONES = False   (linea 20 de este archivo)
    o variable de entorno:  set DEBUG_VALIDACIONES=false
"""

import os
from datetime import datetime

# ── Control principal ─────────────────────────────────────────────────────────
# Cambiar a False para silenciar completamente el log (sin afectar validaciones)
DEBUG_VALIDACIONES: bool = (
    os.getenv("DEBUG_VALIDACIONES", "false").lower() not in {"0", "false", "no"}
)

# ── Acumulador de trazas (se resetea por cada llamada a validar_cargue) ───────
_TRAZA: list = []


def limpiar_traza() -> None:
    """Debe llamarse al inicio de cada validar_cargue()."""
    _TRAZA.clear()


def trace_regla(
    ordenes:     list | str,
    regla:       str,
    descripcion: str,
    vals:        dict,
    aplica:      bool,
    resultado:   bool,  # True = GO, False = NO_GO
) -> None:
    """
    Registra la evaluacion de una regla en el acumulador.
    Es un no-op cuando DEBUG_VALIDACIONES = False.

    Args:
        ordenes     : orden o lista de ordenes evaluadas
        regla       : codigo de la regla (ej: "R12", "R09", "BORO")
        descripcion : texto corto que describe la regla
        vals        : dict con los valores comparados {clave: valor}
        aplica      : False si la condicion previa no activa la regla (N/A)
        resultado   : True=GO, False=NO_GO
    """
    if not DEBUG_VALIDACIONES:
        return
    if isinstance(ordenes, str):
        ordenes = [ordenes]
    _TRAZA.append({
        "ordenes":     [str(o) for o in ordenes],
        "regla":       regla,
        "descripcion": descripcion,
        "vals":        vals,
        "aplica":      aplica,
        "resultado":   resultado,
    })


# ── Renderizacion ─────────────────────────────────────────────────────────────

_SEP  = "=" * 78
_SEP2 = "-" * 78
_LBL  = 22   # ancho de la columna de etiquetas en los bloques de atributos


def _fmt_val(v) -> str:
    """Formatea un valor para mostrarlo limpio en el log."""
    if isinstance(v, (set, frozenset)):
        return "{" + ", ".join(sorted(str(x) for x in v)) + "}"
    if isinstance(v, list):
        return "[" + ", ".join(str(x) for x in v) + "]"
    return str(v)


def _etiqueta(texto: str) -> str:
    return f"  {texto:{_LBL}}: "


def imprimir_traza(
    resultado: dict,
    filas:     list,
    to_file:   bool = True,
    to_console: bool = True,
) -> str:
    """
    Genera el log tabular de validacion y lo muestra en consola y/o lo guarda.

    Args:
        resultado  : retorno de validar_cargue() (incluye datos_piezas)
        filas      : las mismas filas que se pasaron al validador
        to_file    : guardar en logs/ con timestamp automatico
        to_console : imprimir en la terminal

    Returns:
        Ruta del archivo generado, o '' si to_file=False.
    """
    if not DEBUG_VALIDACIONES:
        return ""

    lines = _generar_lineas(resultado, filas)
    texto = "\n".join(lines)

    if to_console:
        print(texto)

    ruta = ""
    if to_file:
        logs_dir = os.path.join(os.path.dirname(__file__), "logs")
        os.makedirs(logs_dir, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        ruta = os.path.join(logs_dir, f"validaciones_{ts}.log")
        with open(ruta, "w", encoding="utf-8") as f:
            f.write(texto + "\n")
        if to_console:
            print(f"\n  [Log guardado en: {ruta}]")

    return ruta


def _generar_lineas(resultado: dict, filas: list) -> list[str]:
    L = []

    datos_piezas = resultado.get("datos_piezas", {})
    frentes      = resultado.get("frentes", {})
    fpo          = resultado.get("fallos_por_orden", {})   # {orden: [razones]}
    fg           = resultado.get("fallos_grupo", [])
    es_apto      = resultado.get("es_apto", False)

    # cabecera
    cargue_unico = filas[0].get("Cargue_Unico", "?") if filas else "?"
    horno_raw    = filas[0].get("Horno", "?") if filas else "?"
    tipo_cargue  = filas[0].get("Tipo_Cargue", "?") if filas else "?"
    ts           = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    L.append(_SEP)
    L.append(f"  LOG DE VALIDACION  |  {cargue_unico}")
    L.append(f"  Generado  : {ts}")
    L.append(f"  Horno     : {horno_raw}  |  Tipo Cargue: {tipo_cargue}  |  {len(filas)} pieza(s)")
    L.append(_SEP)

    # ── Bloque 1: atributos enriquecidos ──────────────────────────────────────
    L.append("\n[1] ATRIBUTOS ENRIQUECIDOS (inputs de las reglas)")
    L.append(_SEP2)

    col_w = [10, 4, 22, 4, 10, 14, 12, 24]
    hdr   = ["Orden", "Pos", "TipoPieza", "Niv", "ZFER", "Composicion", "Espesores", "Molde (Rep)"]
    L.append("  " + "  ".join(h.ljust(col_w[i]) for i, h in enumerate(hdr)))
    L.append("  " + "  ".join("-" * col_w[i] for i in range(len(hdr))))

    for fila in filas:
        orden = str(fila.get("Orden", "")).strip()
        d     = datos_piezas.get(orden, {})
        pos   = str(fila.get("Posicion", "")).strip()
        tipo  = d.get("TipoPieza", "?")[:22]
        niv   = str(d.get("NivelAGP", "?"))
        zfer  = d.get("ZFER", "?")[:10]
        comp  = d.get("TIPOS_CONCAT", "")
        # Componer composicion legible
        if "BORO" in comp.upper():
            composicion = "CON_BORO"
        elif comp:
            composicion = "SL_PURO"
        else:
            composicion = "?"
        espes = d.get("ESPESORES_CONCAT", "?")[:12]
        molde = str(fila.get("Molde", ""))[:20]
        rep   = str(fila.get("Repeticion", ""))
        molde_rep = f"{molde} (R:{rep})"[:24]
        fila_vals = [orden, pos, tipo, niv, zfer, composicion, espes, molde_rep]
        L.append("  " + "  ".join(str(v).ljust(col_w[i]) for i, v in enumerate(fila_vals)))

    # Mostrar cliente/vehiculo (comun a todas las piezas usualmente)
    if datos_piezas:
        primera = next(iter(datos_piezas.values()))
        cliente  = primera.get("Cliente", "")
        vehiculo = primera.get("Vehiculo", "")
        if cliente or vehiculo:
            L.append(f"\n  Cliente / Vehiculo: {cliente} / {vehiculo}")

    # ── Bloque 2: evaluacion de reglas ────────────────────────────────────────
    L.append("\n[2] EVALUACION DE REGLAS")

    frente_actual = ""
    FRENTE_LABELS = {
        "horno":          "F1 — HORNO",
        "compatibilidad": "F2 — COMPATIBILIDAD (posicion / tipo de pieza)",
        "inter_piezas":   "F3 — INTER-COMPATIBILIDAD DE PIEZAS",
        "complejidad":    "F4 — PIEZAS COMPLEJAS",
        "herramental":    "F5 — HERRAMENTAL (moldes)",
    }
    # Agrupar trazas por frente (usando prefijo de regla)
    REGLA_A_FRENTE = {
        "R12": "horno", "R13": "horno", "BORO": "horno",
        "R08": "horno", "R09": "horno", "R10": "horno",
        "R16": "compatibilidad", "R01": "compatibilidad",
        "R02": "compatibilidad", "R06": "compatibilidad", "R07": "compatibilidad",
        "R03": "inter_piezas", "R04": "inter_piezas", "R05": "inter_piezas",
        "F4":  "complejidad", "R14": "complejidad", "R15": "complejidad",
        "R11": "herramental",
    }

    for entrada in _TRAZA:
        regla   = entrada["regla"]
        frente  = REGLA_A_FRENTE.get(regla, "")

        if frente != frente_actual:
            frente_actual = frente
            label = FRENTE_LABELS.get(frente, frente)
            ok_frente = frentes.get(frente, {}).get("ok", True)
            estado_frente = "OK" if ok_frente else "FALLO"
            L.append(_SEP2)
            L.append(f"  {label}  [{estado_frente}]")
            L.append(_SEP2)

        ordenes_str = ", ".join(entrada["ordenes"])
        resultado   = entrada["resultado"]
        aplica      = entrada["aplica"]
        desc        = entrada["descripcion"]
        vals        = entrada["vals"]

        if not aplica:
            etiqueta_res = "  N/A  "
        elif resultado:
            etiqueta_res = "  GO  ✓"
        else:
            etiqueta_res = "NO_GO  ✗"

        L.append(f"\n  {regla:6}  [{etiqueta_res}]  {desc}")
        L.append(f"  {'Orden(es)':{_LBL}}: {ordenes_str}")
        for k, v in vals.items():
            L.append(f"  {k:{_LBL}}: {_fmt_val(v)}")

    # ── Bloque 3: GO por pieza ────────────────────────────────────────────────
    L.append("\n" + _SEP2)
    L.append("[3] GO POR PIEZA")
    L.append(_SEP2)
    ordenes_lista = [str(f.get("Orden", "")).strip() for f in filas]
    n_go  = 0
    n_ngo = 0
    for orden in ordenes_lista:
        razones = fpo.get(orden, []) + (fg if fg and orden not in fpo else [])
        if razones:
            n_ngo += 1
            L.append(f"  {orden}   NO_GO  ✗")
            for r in razones:
                L.append(f"    -> {r}")
        else:
            n_go += 1
            L.append(f"  {orden}   GO     ✓")

    L.append(f"\n  GO: {n_go}/{len(filas)}   NO_GO: {n_ngo}/{len(filas)}")

    # ── Bloque 4: resultado final ─────────────────────────────────────────────
    L.append(_SEP2)
    L.append("[4] RESULTADO FINAL")
    L.append(_SEP2)
    rego_lbl = "1  →  Cargue APROBADO  ✓" if es_apto else "0  →  Cargue RECHAZADO  ✗"
    L.append(f"  ReGO : {rego_lbl}")
    if fg:
        L.append(f"  Fallos de cargue completo:")
        for msg in fg:
            L.append(f"    -> {msg}")
    L.append(_SEP)

    return L
