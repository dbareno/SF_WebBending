import pandas as pd
import os

_XLSX_DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend", "smart_buffer", "xlsx_db")
TEST_XLSX    = os.path.join(_XLSX_DB_DIR, "SF_Cargue_SAP_Hornos_TEST.xlsx")

df = pd.read_excel(TEST_XLSX)
print("Columns:", list(df.columns))

if 'Fecha_cargue_PowerAPP' in df.columns:
    df['Fecha_cargue_PowerAPP'] = pd.to_datetime(df['Fecha_cargue_PowerAPP'], errors='coerce')
    print("Min date:", df['Fecha_cargue_PowerAPP'].min())
    print("Max date:", df['Fecha_cargue_PowerAPP'].max())
