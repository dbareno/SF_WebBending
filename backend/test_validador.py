import os
import sys
import json

# Añadir la raíz del proyecto al sys.path para que los imports funcionen
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.smart_buffer.validador_cargues import validar_cargue

def main():
    # ============== EDITA ESTOS DATOS DE PRUEBA ==============
    # Pega aquí la información del cargue que quieres probar.
    # Debe tener los campos mínimos que envía la Power App:
    # Orden, Horno, Tipo_Cargue, Posicion, Molde, Repeticion
    cargue_prueba = [
        {
            "Orden": "11272099",
            "Horno": "01-HCV001",
            "Tipo_Cargue": "Cargue 23",
            "Posicion": "C",
            "Cargue_Unico": "COD-20260331155446-01-HCV001-102003",
            "Molde": "M 1715 000 002 Molde Anillo",
            "Repeticion": 3
        },
        {
            "Orden": "11262238",
            "Horno": "01-HCV001",
            "Tipo_Cargue": "Cargue 23",
            "Posicion": "B",
            "Cargue_Unico": "COD-20260331155446-01-HCV001-102003",
            "Molde": "R1700 Molde Lleno",
            "Repeticion": 15
        },
        {
            "Orden": "11272082",
            "Horno": "01-HCV001",
            "Tipo_Cargue": "Cargue 23",
            "Posicion": "A",
            "Cargue_Unico": "COD-20260331155446-01-HCV001-102003",
            "Molde": "M 1715 000 001 Molde Anillo",
            "Repeticion": 1
        }
    ]
    # =========================================================

    print("\n--- Ejecutando prueba de Validador de Cargues ---\n")
    resultado = validar_cargue(cargue_prueba)
    
    # El validador ya imprime un reporte visual en consola,
    # pero aquí también imprimimos el JSON resultante completo que devolvería:
    print("\n--- Objeto JSON de Respuesta Final ---")
    print(json.dumps(resultado, indent=2, ensure_ascii=False))

if __name__ == "__main__":
    main()
