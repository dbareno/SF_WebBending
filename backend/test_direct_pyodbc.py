# -*- coding: utf-8 -*-
import pyodbc
import sys
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.config import db_configs

def test_direct_pyodbc():
    config = db_configs.comercial
    print(f"Testing direct pyodbc connection to {config.SERVER}...")
    
    # Try multiple connection string variants
    conn_strings = [
        # Variant 1: Modern (ODBC 18)
        f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={config.SERVER};DATABASE={config.DB};UID={config.USER};PWD={config.PASSWORD};Encrypt=no;TrustServerCertificate=yes;Connection Timeout=10;",
        # Variant 2: Minimal
        f"DRIVER={{ODBC Driver 18 for SQL Server}};SERVER={config.SERVER};DATABASE={config.DB};UID={config.USER};PWD={config.PASSWORD};",
    ]
    
    for i, conn_str in enumerate(conn_strings):
        print(f"\nVariant {i+1}: {conn_str.replace(config.PASSWORD, '***')}")
        try:
            conn = pyodbc.connect(conn_str)
            print("SUCCESS!")
            cursor = conn.cursor()
            cursor.execute("SELECT TOP 1 * FROM VW_CAMBIOESTADO")
            print("Query SUCCESS!")
            conn.close()
            return
        except Exception as e:
            print(f"FAILED: {e}")

if __name__ == "__main__":
    test_direct_pyodbc()
