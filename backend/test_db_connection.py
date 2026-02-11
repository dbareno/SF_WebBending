# -*- coding: utf-8 -*-
"""
Script de Diagnostico de Conexion SQL Server
===========================================
Prueba la conexion a SQL Server con diferentes configuraciones
"""

import pyodbc
import time
from backend.config import db_configs

def test_connection_simple():
    """Prueba conexion simple con pyodbc"""
    print("=" * 80)
    print("TEST 1: Conexion Simple con pyodbc")
    print("=" * 80)
    
    config = db_configs.planta
    print(f"\n[INFO] Configuracion:")
    print(f"   - Server: {config.SERVER}")
    print(f"   - Database: {config.DB}")
    print(f"   - User: {config.USER}")
    print(f"   - Driver: {config.DRIVER}")
    
    # Prueba con diferentes configuraciones
    connection_strings = [
        # Opcion 1: Configuración óptima para red interna
        f"DRIVER={{{config.DRIVER}}};SERVER={config.SERVER};DATABASE={config.DB};UID={config.USER};PWD={config.PASSWORD};TrustServerCertificate=yes;Encrypt=no;Connection Timeout=30;",
        
        # Opcion 2: Con puerto TCP/IP explícito
        f"DRIVER={{{config.DRIVER}}};SERVER={config.SERVER},1433;DATABASE={config.DB};UID={config.USER};PWD={config.PASSWORD};TrustServerCertificate=yes;Encrypt=no;Connection Timeout=30;",
        
        # Opcion 3: Solo con timeout extendido (sin Encrypt=no - puede fallar)
        f"DRIVER={{{config.DRIVER}}};SERVER={config.SERVER};DATABASE={config.DB};UID={config.USER};PWD={config.PASSWORD};TrustServerCertificate=yes;Timeout=30;",
        
        # Opcion 4: Configuración mínima
        f"DRIVER={{{config.DRIVER}}};SERVER={config.SERVER};DATABASE={config.DB};UID={config.USER};PWD={config.PASSWORD};",
    ]
    
    for i, conn_str in enumerate(connection_strings, 1):
        print(f"\n[TEST] Probando opcion {i}...")
        print(f"   String: {conn_str.replace(config.PASSWORD, '***')}")
        
        try:
            start_time = time.time()
            conn = pyodbc.connect(conn_str)
            elapsed = time.time() - start_time
            
            print(f"   [OK] CONEXION EXITOSA en {elapsed:.2f} segundos")
            
            # Ejecutar query de prueba
            cursor = conn.cursor()
            cursor.execute("SELECT @@VERSION")
            version = cursor.fetchone()[0]
            print(f"   [INFO] SQL Server Version: {version[:100]}...")
            
            # Probar query de ciclos termicos
            cursor.execute("""
                SELECT TOP 5 ID, TIEMPO, DATO 
                FROM [H1_Temp_control_Curvado]
                ORDER BY TIEMPO DESC
            """)
            rows = cursor.fetchall()
            print(f"   [INFO] Datos de prueba obtenidos: {len(rows)} filas")
            
            conn.close()
            print(f"   [OK] Esta configuracion funciona!")
            return conn_str  # Retornar el string exitoso
            
        except pyodbc.OperationalError as e:
            print(f"   [ERROR] Error Operacional: {str(e)[:200]}")
        except pyodbc.Error as e:
            print(f"   [ERROR] Error de pyodbc: {str(e)[:200]}")
        except Exception as e:
            print(f"   [ERROR] Error inesperado: {str(e)[:200]}")
    
    return None


def test_connection_sqlalchemy():
    """Prueba conexion con SQLAlchemy"""
    print("\n" + "=" * 80)
    print("TEST 2: Conexion con SQLAlchemy")
    print("=" * 80)
    
    from sqlalchemy import create_engine, text
    from urllib.parse import quote_plus
    
    config = db_configs.planta
    
    # URL encode para credenciales (maneja caracteres especiales)
    encoded_user = quote_plus(config.USER)
    encoded_password = quote_plus(config.PASSWORD)
    driver_encoded = config.DRIVER.replace(' ', '+')
    
    # Diferentes connection strings para SQLAlchemy
    connection_strings = [
        # Opcion 1: Usar la configuración del config.py (RECOMENDADA)
        config.connection_string,
        
        # Opcion 2: Configuración manual completa con Encrypt=no
        f"mssql+pyodbc://{encoded_user}:{encoded_password}@{config.SERVER}/{config.DB}?driver={driver_encoded}&TrustServerCertificate=yes&Encrypt=no&Connection+Timeout=30",
        
        # Opcion 3: Con puerto TCP/IP explícito
        f"mssql+pyodbc://{encoded_user}:{encoded_password}@{config.SERVER}:1433/{config.DB}?driver={driver_encoded}&TrustServerCertificate=yes&Encrypt=no&Connection+Timeout=30",
        
        # Opcion 4: Sin Encrypt=no (probablemente FALLARÁ)
        f"mssql+pyodbc://{encoded_user}:{encoded_password}@{config.SERVER}/{config.DB}?driver={driver_encoded}&TrustServerCertificate=yes&Connection+Timeout=30",
    ]
    
    for i, conn_str in enumerate(connection_strings, 1):
        print(f"\n[TEST] Probando SQLAlchemy opcion {i}...")
        safe_str = conn_str.replace(config.PASSWORD, '***')
        print(f"   String: {safe_str}")
        
        try:
            start_time = time.time()
            
            # Crear engine con configuraciones especificas
            engine = create_engine(
                conn_str,
                pool_pre_ping=True,
                pool_recycle=3600,
                echo=False  # Cambiar a True para debug
            )
            
            # Probar conexion
            with engine.connect() as conn:
                elapsed = time.time() - start_time
                print(f"   [OK] CONEXION EXITOSA en {elapsed:.2f} segundos")
                
                # Query de prueba
                result = conn.execute(text("SELECT @@VERSION"))
                version = result.fetchone()[0]
                print(f"   [INFO] SQL Server Version: {version[:100]}...")
                
                # Probar query de ciclos
                result = conn.execute(text("""
                    SELECT TOP 5 ID, TIEMPO, DATO 
                    FROM [H1_Temp_control_Curvado]
                    ORDER BY TIEMPO DESC
                """))
                rows = result.fetchall()
                print(f"   [INFO] Datos de prueba: {len(rows)} filas")
                
            engine.dispose()
            print(f"   [OK] Esta configuracion de SQLAlchemy funciona!")
            return conn_str
            
        except Exception as e:
            print(f"   [ERROR] Error: {str(e)[:200]}")
    
    return None


def check_driver_installation():
    """Verifica instalacion de drivers ODBC"""
    print("\n" + "=" * 80)
    print("TEST 3: Drivers ODBC Disponibles")
    print("=" * 80)
    
    drivers = pyodbc.drivers()
    print(f"\n[INFO] Drivers instalados ({len(drivers)}):")
    for driver in drivers:
        print(f"   - {driver}")
        
    # Verificar si esta el driver necesario
    required_driver = "ODBC Driver 18 for SQL Server"
    if required_driver in drivers:
        print(f"\n[OK] Driver requerido '{required_driver}' esta instalado")
    else:
        print(f"\n[WARN] Driver requerido '{required_driver}' NO encontrado")
        print(f"   Drivers alternativos disponibles:")
        for driver in drivers:
            if "SQL Server" in driver:
                print(f"   - {driver}")


if __name__ == "__main__":
    print("\n" + "=" * 80)
    print("DIAGNOSTICO DE CONEXION SQL SERVER")
    print("=" * 80 + "\n")
    
    # Ver ificar drivers
    check_driver_installation()
    
    # Probar conexiones
    working_pyodbc = test_connection_simple()
    working_sqlalchemy = test_connection_sqlalchemy()
    
    # Resumen final
    print("\n" + "=" * 80)
    print("RESUMEN FINAL")
    print("=" * 80)
    
    if working_pyodbc:
        print(f"\n[OK] Conexion pyodbc exitosa con:")
        print(f"   {working_pyodbc.replace(db_configs.planta.PASSWORD, '***')}")
    else:
        print(f"\n[ERROR] No se pudo conectar con pyodbc")
    
    if working_sqlalchemy:
        print(f"\n[OK] Conexion SQLAlchemy exitosa con:")
        print(f"   {working_sqlalchemy.replace(db_configs.planta.PASSWORD, '***')}")
    else:
        print(f"\n[ERROR] No se pudo conectar con SQLAlchemy")
    
    if not working_pyodbc and not working_sqlalchemy:
        print("\nPOSIBLES SOLUCIONES:")
        print("   1. Verificar que SQL Server este corriendo en 192.168.2.188")
        print("   2. Verificar que SQL Server acepte conexiones remotas")
        print("   3. Verificar firewall en el servidor SQL")
        print("   4. Verificar credenciales de usuario")
        print("   5. Verificar que el puerto 1433 este habilitado")
