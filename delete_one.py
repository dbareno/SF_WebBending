import sys
import os
import pyodbc

# Ensure we can import backend config
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__))))
from backend.config import db_configs
import platform

driver = db_configs.smartfactory.DRIVER
if platform.system() != 'Windows' and driver == 'SQL Server':
    driver = 'ODBC Driver 18 for SQL Server'
    
conn_str = (
    f"Driver={{{driver}}};"
    f"Server={db_configs.smartfactory.SERVER};"
    f"Database={db_configs.smartfactory.DB};"
    f"UID={db_configs.smartfactory.USER};"
    f"PWD={db_configs.smartfactory.PASSWORD};"
    "TrustServerCertificate=yes;"
)

cargue_unico = "COD-20260410093317-01-HCV002-101006"

try:
    with pyodbc.connect(conn_str) as conn:
        print(f"Borrando registros para Cargue_Unico: {cargue_unico}")
        res = conn.execute("DELETE FROM [dbo].[SF_Cargue_SAP_Hornos] WHERE Cargue_Unico = ?", cargue_unico)
        count = res.rowcount
        conn.commit()
        print(f"Éxito: Se borraron {count} filas coincidentes con el registro {cargue_unico}.")
except Exception as e:
    print(f"Error borrando: {e}")
