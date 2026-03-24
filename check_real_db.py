"""
Script de diagnóstico que consulta las últimas 3 filas de SF_Cargue_SAP_Hornos
para comparar su estructura con el Excel de pruebas.
"""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

import pyodbc
import pandas as pd
from backend.config import db_configs

cfg = db_configs.smartfactory
conn_str = (
    f"Driver={{{cfg.DRIVER}}};"
    f"Server={cfg.SERVER};"
    f"Database={cfg.DB};"
    f"UID={cfg.USER};"
    f"PWD={cfg.PASSWORD};"
    "TrustServerCertificate=yes;"
)

with pyodbc.connect(conn_str) as conn:
    df = pd.read_sql(
        "SELECT TOP 5 * FROM dbo.SF_Cargue_SAP_Hornos ORDER BY Fecha_cargue_PowerAPP DESC",
        conn,
    )

print("=== COLUMNAS ===")
for col in df.columns:
    sample = df[col].iloc[0] if not df.empty else "N/A"
    print(f"  {col:35s} -> {type(sample).__name__:12s} | Ejemplo: {repr(sample)}")
