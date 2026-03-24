# -*- coding: utf-8 -*-
import sys
import os
from pathlib import Path

# Add backend to path
sys.path.append(str(Path(__file__).resolve().parents[1]))

from backend.config import db_configs
from sqlalchemy import create_engine, text

def check_config():
    print("=== RyR Config Diagnostic ===")
    try:
        config = db_configs.comercial
        print(f"Server: {config.SERVER}")
        print(f"Database: {config.DB}")
        print(f"User: {config.USER}")
        print(f"Driver: '{config.DRIVER}'")
        
        conn_str = config.connection_string
        # Mask password
        safe_conn_str = conn_str.replace(config.PASSWORD, "***")
        print(f"Generated Conn String: {safe_conn_str}")
        
        print("\nAttempting connection with SQLAlchemy...")
        engine = create_engine(conn_str, connect_args={"timeout": 5})
        with engine.connect() as conn:
            print("Successfully connected!")
            result = conn.execute(text("SELECT 1"))
            print(f"Query test (SELECT 1): {result.fetchone()[0]}")
            
    except Exception as e:
        print(f"\nConnection Failed!")
        print(f"Error: {type(e).__name__}")
        print(f"Message: {str(e)}")

if __name__ == "__main__":
    check_config()
