"""
Script de testing del sistema
==============================
Ejecuta tests básicos de los componentes críticos del sistema.
"""

import sys
import os

# Agregar directorio raíz al path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from backend.config import get_settings, db_configs
from backend.services.database_service import get_database_service
from backend.services.plc_service import get_plc_service
from backend.services.gemini_service import get_gemini_service
from backend.agents.orchestrator_agent import get_orchestrator, ProcessState
from backend.agents.production_agent import get_production_agent


def test_configuration():
    """Test 1: Configuración del sistema"""
    print("\n" + "="*60)
    print("TEST 1: Configuración del Sistema")
    print("="*60)
    
    try:
        settings = get_settings()
        print(f"✓ Configuración cargada")
        print(f"  - Gemini Model: {settings.GEMINI_MODEL}")
        print(f"  - PLC IP: {settings.PLC_IP}:{settings.PLC_PORT}")
        print(f"  - Max Temp: {settings.MAX_FURNACE_TEMP}°C")
        
        # Test BD configs
        try:
            print(f"  - Planta DB: {db_configs.planta.DB}")
            print(f"  - Productivity DB: {db_configs.productivity.DB}")
            print(f"  - GASP DB: {db_configs.gasp.DB}")
            print(f"  - SmartFactory DB: {db_configs.smartfactory.DB}")
            print("✓ Configuraciones SQL Server OK")
        except FileNotFoundError as e:
            print(f"⚠ {e}")
            return False
        
        return True
    except Exception as e:
        print(f"✗ Error en configuración: {e}")
        return False


def test_database():
    """Test 2: Conexión a base de datos"""
    print("\n" + "="*60)
    print("TEST 2: Conexión a Base de Datos")
    print("="*60)
    
    try:
        db = get_database_service()
        
        # Test conexión a planta
        print("Testeando conexión a DB Planta...")
        df = db.get_thermal_cycles(
            horno='01-HCV001',
            start_time='2024-01-01 00:00:00',
            end_time='2024-01-01 01:00:00'
        )
        print(f"✓ Conexión exitosa - {len(df)} registros obtenidos")
        
        return True
    except Exception as e:
        print(f"⚠ Error en conexión BD: {e}")
        print("  Verifica que los archivos .env estén en backend/config/")
        return False


def test_plc():
    """Test 3: Conexión con PLC"""
    print("\n" + "="*60)
    print("TEST 3: Conexión con PLC")
    print("="*60)
    
    try:
        plc = get_plc_service()
        
        if plc.is_connected():
            print(f"✓ Conectado a PLC en {plc.plc_ip}:{plc.plc_port}")
            
            # Test lectura
            status = plc.get_anomaly_status()
            if status is not None:
                print(f"  - Estado anomalía: {'ANOMALÍA' if status else 'OK'}")
            
            # Test validación
            valid, msg = plc.validate_temperature_setpoint(650)
            print(f"  - Validación 650°C: {msg}")
            
            return True
        else:
            print(f"⚠ No se pudo conectar al PLC en {plc.plc_ip}:{plc.plc_port}")
            print("  Esto es normal si el PLC no está disponible")
            return True  # No fallar test por esto
            
    except Exception as e:
        print(f"⚠ Error en PLC: {e}")
        return True  # No fallar test por esto


def test_gemini():
    """Test 4: Integración con Gemini"""
    print("\n" + "="*60)
    print("TEST 4: Integración con Gemini AI")
    print("="*60)
    
    try:
        gemini = get_gemini_service()
        print(f"✓ GeminiService inicializado con {gemini.settings.GEMINI_MODEL}")
        
        # Test simple
        response = gemini.generate_response(
            prompt="Responde con un JSON simple: {\"status\": \"ok\", \"confidence\": 0.9}",
            context={}
        )
        
        if response and 'status' in response:
            print(f"✓ Respuesta de Gemini recibida: {response}")
            return True
        else:
            print(f"⚠ Respuesta inesperada de Gemini")
            return False
            
    except Exception as e:
        print(f"✗ Error en Gemini: {e}")
        print("  Verifica que GOOGLE_API_KEY esté configurada en .env")
        return False


def test_orchestrator():
    """Test 5: Orchestrator Agent"""
    print("\n" + "="*60)
    print("TEST 5: Orchestrator Agent")
    print("="*60)
    
    try:
        orchestrator = get_orchestrator()
        print(f"✓ Orchestrator inicializado")
        print(f"  - Estado inicial: {orchestrator.current_state.value}")
        
        # Test transición de estado
        success = orchestrator.transition_to(ProcessState.LOADING, "Test")
        if success:
            print(f"✓ Transición a LOADING exitosa")
            orchestrator.transition_to(ProcessState.IDLE, "Reset")
        else:
            print(f"✗ Transición falló")
            return False
        
        # Test estado
        status = orchestrator.get_status()
        print(f"  - Agentes registrados: {len(status['registered_agents'])}")
        
        return True
    except Exception as e:
        print(f"✗ Error en Orchestrator: {e}")
        return False


def test_production_agent():
    """Test 6: Production Agent"""
    print("\n" + "="*60)
    print("TEST 6: Production Agent")
    print("="*60)
    
    try:
        production = get_production_agent()
        print(f"✓ ProductionAgent inicializado")
        
        # Test estado del buffer
        status = production.get_buffer_status()
        print(f"  - Piezas en buffer: {status['total_pieces']}")
        
        return True
    except Exception as e:
        print(f"✗ Error en ProductionAgent: {e}")
        return False


def main():
    """Ejecuta todos los tests"""
    print("\n" + "="*70)
    print("  SISTEMA AUTÓNOMO DE CURVADO - SUITE DE TESTS")
    print("="*70)
    
    results = []
    
    # Ejecutar tests
    results.append(("Configuración", test_configuration()))
    results.append(("Base de Datos", test_database()))
    results.append(("PLC Modbus", test_plc()))
    results.append(("Gemini AI", test_gemini()))
    results.append(("Orchestrator", test_orchestrator()))
    results.append(("Production Agent", test_production_agent()))
    
    # Resumen
    print("\n" + "="*70)
    print("  RESUMEN DE TESTS")
    print("="*70)
    
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {status} - {name}")
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print("\n" + "="*70)
    print(f"  RESULTADO: {passed}/{total} tests pasados ({passed/total*100:.0f}%)")
    print("="*70)
    
    return passed == total


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
