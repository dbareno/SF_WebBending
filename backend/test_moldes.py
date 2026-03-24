import sys
import os

# Ajustar ruta para que los imports de backend funcionen
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.smart_buffer.armador_cargues import ejecutar_armado

if __name__ == "__main__":
    print("\n" + "="*50)
    print("Iniciando prueba de disponibilidad de moldes...")
    print("="*50 + "\n")
    try:
        # Se ejecuta todo el proceso desde la Base de Datos hasta el final
        resultado = ejecutar_armado()
        
        print("\n=== RESUMEN DE LA EJECUCIÓN ===")
        print(f"Total Piezas: {resultado['resumen']['total_piezas']}")
        print(f"Cargues Generados: {resultado['resumen']['cargues_generados']}")
        print(f"Piezas Pendientes o Sin Molde: {resultado['resumen']['piezas_sin_asignar']}")
        
    except Exception as e:
        print(f"\n❌ Error durante la ejecución: {e}")
