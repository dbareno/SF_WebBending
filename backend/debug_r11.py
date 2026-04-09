"""
debug_r11.py - Diagnostico de la regla R11 (limite de usos del herramental)
Ejecutar desde la raiz del proyecto: py backend/debug_r11.py
"""
import sys, io
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
import json, re, os, sys

sys.path.insert(0, os.path.abspath("."))

# ── 1. Cargar molds_cache.json ─────────────────────────────────────────────
MOLDS_PATH = "backend/smart_buffer/xlsx_db/molds_cache.json"
with open(MOLDS_PATH, encoding="utf-8") as f:
    molds_list = json.load(f)

cache = {item["clave"]: item for item in molds_list}

alertas = [d for d in molds_list if d.get("estadoContador") == "ALERTA"]
print(f"\n[INFO] Total moldes en cache : {len(molds_list)}")
print(f"[INFO] Moldes en ALERTA      : {len(alertas)}")
print(f"[INFO] Primeras 5 claves ALERTA:")
for a in alertas[:5]:
    print(f"       clave=[{a['clave']}]  usos={a.get('cantidadUsos')}/{a.get('limiteUsos')}")

# ── 2. Simular _buscar_en_cache igual que el validador ─────────────────────
def buscar_en_cache(molde_raw: str, repeticion: str) -> dict | None:
    rep_str       = str(repeticion).strip()
    molde_limpio  = re.sub(r'^M\s*', '', molde_raw.strip(), flags=re.IGNORECASE).strip()
    molde_normal  = molde_limpio.replace(".", " ").strip()

    clave_exacta  = f"{molde_normal} {rep_str}"
    if clave_exacta in cache:
        return cache[clave_exacta]

    molde_sin_esp = molde_normal.replace(" ", "")
    for clave, datos in cache.items():
        rep_cache = str(datos.get("repeticion", "")).strip()
        if rep_cache != rep_str:
            continue
        clave_sin_rep = " ".join(clave.split()[:-1])
        if molde_sin_esp == clave_sin_rep.replace(" ", ""):
            return datos
    return None

# ── 3. Probar con un molde real en ALERTA ──────────────────────────────────
print("\n[TEST] Probando búsqueda con moldes en ALERTA:")
for a in alertas[:3]:
    clave = a["clave"]
    partes = clave.split()
    rep = partes[-1]
    molde = " ".join(partes[:-1])   # Sin la repetición al final
    resultado = buscar_en_cache(molde, rep)
    encontrado = resultado is not None
    estado = resultado.get("estadoContador") if resultado else "N/A"
    print(f"  molde=[{molde}] rep=[{rep}]  -> encontrado={encontrado}  estado={estado}")

# ── 4. Leer un cargue real de la BD y ver qué campo Molde tiene ───────────
print("\n[BD] Leyendo campo Molde de la tabla SF_Cargue_SAP_Hornos (últimos 5)...")
try:
    from backend.config import db_configs
    from backend.smart_buffer.prioridad_piezas import _exec_sql
    df = _exec_sql(
        "SELECT TOP 5 Cargue_Unico, Orden, Molde, Repeticion, Validador "
        "FROM [dbo].[SF_Cargue_SAP_Hornos] ORDER BY Id DESC",
        db_configs.smartfactory,
    )
    if df is not None and not df.empty:
        print(df.to_string(index=False))
        # Probar la búsqueda con esos valores reales
        print("\n[TEST] Búsqueda con datos reales de la BD:")
        for _, row in df.iterrows():
            molde_bd = str(row.get("Molde", "") or "").strip()
            rep_bd   = str(row.get("Repeticion", "") or "").strip()
            if not molde_bd:
                continue
            res = buscar_en_cache(molde_bd, rep_bd)
            estado_bd = res.get("estadoContador") if res else "NO_ENCONTRADO"
            print(f"  Molde=[{molde_bd}] Rep=[{rep_bd}]  → estado_cache={estado_bd}")
    else:
        print("  (sin resultados)")
except Exception as e:
    print(f"  Error conectando a BD: {e}")
