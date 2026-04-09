"""
Genera SF_Cargue_test.xlsx con los 11 registros de ejemplo
y las columnas GO, ReGO, ESTADO, Razon_GO listas para que
el orquestador las llene.
"""
import sys
import os
import pandas as pd

# Ajustar path para importaciones relativas
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

OUTPUT_PATH = os.path.join(
    os.path.dirname(__file__),
    "smart_buffer", "xlsx_db", "SF_Cargue_test.xlsx"
)

rows = [
    {
        "id": 11715, "Orden": "11271788", "Id_operario": 108692,
        "Cargado_SAP": 0,
        "Fecha_cargue_PowerAPP": "2026-04-07 15:07:46.267",
        "Fecha_Cargue_SAP": None, "Razon": None,
        "Operacion": 800, "Posicion": "B",
        "Horno": "01-HCV002",
        "Molde": "M 1574 00 00 MOLDE ANILLO", "Repeticion": 5,
        "Tipo_Cargue": "Cargue 2",
        "Cargue_Unico": "COD-20260407150745-01-HCV002-108692",
        "Masa": 97.95, "Masa_total": 196.24, "Set_area": 0.359111111111111,
    },
    {
        "id": 11714, "Orden": "11270980", "Id_operario": 108692,
        "Cargado_SAP": 0,
        "Fecha_cargue_PowerAPP": "2026-04-07 15:07:45.347",
        "Fecha_Cargue_SAP": None, "Razon": None,
        "Operacion": 800, "Posicion": "A",
        "Horno": "01-HCV002",
        "Molde": "M 1574 00 00 MOLDE ANILLO", "Repeticion": 3,
        "Tipo_Cargue": "Cargue 2",
        "Cargue_Unico": "COD-20260407150745-01-HCV002-108692",
        "Masa": 98.29, "Masa_total": 196.24, "Set_area": 0.359111111111111,
    },
    {
        "id": 11713, "Orden": "11271940", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 14:56:59.907",
        "Fecha_Cargue_SAP": "2026-04-07 15:11:26.567", "Razon": None,
        "Operacion": 800, "Posicion": "B",
        "Horno": "01-HCV001",
        "Molde": "R2000 Molde Lleno", "Repeticion": 3,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407145658-01-HCV001-109769",
        "Masa": 72.72, "Masa_total": 145.44, "Set_area": 0.124666666666667,
    },
    {
        "id": 11712, "Orden": "11272053", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 14:56:58.597",
        "Fecha_Cargue_SAP": "2026-04-07 15:11:26.567", "Razon": None,
        "Operacion": 800, "Posicion": "A",
        "Horno": "01-HCV001",
        "Molde": "R2000 Molde Lleno", "Repeticion": 9,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407145658-01-HCV001-109769",
        "Masa": 72.72, "Masa_total": 145.44, "Set_area": 0.124666666666667,
    },
    {
        "id": 11711, "Orden": "11272051", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 14:27:55.183",
        "Fecha_Cargue_SAP": "2026-04-07 14:31:26.683", "Razon": None,
        "Operacion": 800, "Posicion": "B",
        "Horno": "01-HCV001",
        "Molde": "R2000 Molde Lleno", "Repeticion": 2,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407142754-01-HCV001-109769",
        "Masa": 72.72, "Masa_total": 145.44, "Set_area": 0.124666666666667,
    },
    {
        "id": 11710, "Orden": "11271941", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 14:27:54.007",
        "Fecha_Cargue_SAP": "2026-04-07 14:31:26.683", "Razon": None,
        "Operacion": 800, "Posicion": "A",
        "Horno": "01-HCV001",
        "Molde": "R2000 Molde Lleno", "Repeticion": 11,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407142754-01-HCV001-109769",
        "Masa": 72.72, "Masa_total": 145.44, "Set_area": 0.124666666666667,
    },
    {
        "id": 11709, "Orden": "11273198", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 13:44:35.813",
        "Fecha_Cargue_SAP": "2026-04-07 13:51:25.170", "Razon": None,
        "Operacion": 800, "Posicion": "B",
        "Horno": "01-HCV001",
        "Molde": "R2500 Molde Lleno", "Repeticion": 14,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407134434-01-HCV001-109769",
        "Masa": 44.94, "Masa_total": 89.88, "Set_area": 0.102222222222222,
    },
    {
        "id": 11708, "Orden": "11273211", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 13:44:34.647",
        "Fecha_Cargue_SAP": "2026-04-07 13:51:25.170", "Razon": None,
        "Operacion": 800, "Posicion": "A",
        "Horno": "01-HCV001",
        "Molde": "R2500 Molde Lleno", "Repeticion": 23,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407134434-01-HCV001-109769",
        "Masa": 44.94, "Masa_total": 89.88, "Set_area": 0.102222222222222,
    },
    {
        "id": 11707, "Orden": "11275399", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 13:24:13.143",
        "Fecha_Cargue_SAP": "2026-04-07 13:31:47.377", "Razon": None,
        "Operacion": 800, "Posicion": "B",
        "Horno": "01-HCV001",
        "Molde": "R1800 MOLDE LLENO", "Repeticion": 9,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407132412-01-HCV001-109769",
        "Masa": None, "Masa_total": None, "Set_area": 0.100666666666667,
    },
    {
        "id": 11706, "Orden": "11275405", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 13:24:12.033",
        "Fecha_Cargue_SAP": "2026-04-07 13:31:47.377", "Razon": None,
        "Operacion": 800, "Posicion": "A",
        "Horno": "01-HCV001",
        "Molde": "R1800 MOLDE LLENO", "Repeticion": 2,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407132412-01-HCV001-109769",
        "Masa": None, "Masa_total": None, "Set_area": 0.100666666666667,
    },
    {
        # Cargue de una sola pieza — valido, solo sin evaluacion inter-pieza
        "id": 11705, "Orden": "11274803", "Id_operario": 109769,
        "Cargado_SAP": 1,
        "Fecha_cargue_PowerAPP": "2026-04-07 13:23:38.873",
        "Fecha_Cargue_SAP": "2026-04-07 13:31:47.377", "Razon": None,
        "Operacion": 800, "Posicion": "B",
        "Horno": "01-HCV001",
        "Molde": "R2000 Molde Lleno", "Repeticion": 8,
        "Tipo_Cargue": "Cargue 35",
        "Cargue_Unico": "COD-20260407132337-01-HCV001-109769",
        "Masa": 69.36, "Masa_total": 138.72, "Set_area": 0.120888888888889,
    },
]

df = pd.DataFrame(rows)

# Agregar columnas de validacion con valores iniciales
df["GO"]       = 0
df["ReGO"]     = 0
df["ESTADO"]   = 0
df["Razon_GO"] = ""

os.makedirs(os.path.dirname(OUTPUT_PATH), exist_ok=True)
df.to_excel(OUTPUT_PATH, index=False)
print(f"[OK] SF_Cargue_test.xlsx creado: {len(df)} registros, {len(df['Cargue_Unico'].unique())} grupos.")
print(f"     Ruta: {OUTPUT_PATH}")
