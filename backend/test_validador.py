"""
test_validador.py
=================
Script de prueba para validador_cargues.py y orquestador_validacion.py.

Uso:
    python backend/test_validador.py                     # modo validador (default)
    python backend/test_validador.py --modo validador    # mismo
    python backend/test_validador.py --modo orquestador  # modo orquestador
"""
import sys
import os
import argparse

# Ajustar path para imports relativos al workspace
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


def modo_validador(cargue_id_especifico=None):
    """Valida un cargue especifico de forma directa con log tabular completo."""
    from backend.smart_buffer.validador_cargues import validar_cargue
    from backend.smart_buffer.validacion_logger import imprimir_traza
    import pandas as pd

    print("\n--- Ejecutando prueba de Validador de Cargues ---\n")

    # Si no se pasó uno, usamos el que solicitaste
    if not cargue_id_especifico:
        cargue_id_especifico = "COD-20251212095257-01-HCV002-107583"

    excel_path = os.path.join(os.path.dirname(__file__), "smart_buffer", "xlsx_db", "SF_Cargue_test.xlsx")
    
    if not os.path.exists(excel_path):
        print(f"Error: No se encuentra el archivo {excel_path}")
        return

    df = pd.read_excel(excel_path)
    df_filtrado = df[df["Cargue_Unico"] == cargue_id_especifico]

    if df_filtrado.empty:
        print(f"Error: No se encontro el cargue '{cargue_id_especifico}' en el Excel.")
        return

    # Convertir las filas a diccionario
    cargue_prueba = df_filtrado.to_dict("records")

    resultado = validar_cargue(cargue_prueba)

    # Log tabular detallado: atributos + evaluacion por regla + GO por pieza
    imprimir_traza(resultado, cargue_prueba)


def modo_orquestador(cargue_id: str):
    """Ejecuta el orquestador directo usando SQL server."""
    from backend.smart_buffer.orquestador_validacion import orquestar

    print(f"\n--- Ejecutando Orquestador de Validacion para {cargue_id} ---\n")
    resumen = orquestar(cargue_id)

    print("\n=== RESUMEN FINAL ===")
    if "error" in resumen:
        print(f"  Error: {resumen['error']}")
    else:
        print(f"  Cargue:       {resumen['cargue_unico']}")
        print(f"  Piezas:       {resumen['piezas']}")
        print(f"  ReGO global:  {resumen['rego']}")
        print(f"  Filas update: {resumen['actualizadas']}")
    print("=====================\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Test del validador / orquestador de cargues")
    parser.add_argument(
        "--modo",
        choices=["validador", "orquestador"],
        default="validador",
        help="Modo de ejecucion: 'validador' (default) o 'orquestador'",
    )
    parser.add_argument(
        "--cargue",
        type=str,
        default="COD-20251212095257-01-HCV002-107583",
        help="ID del Cargue Unico a validar o procesar en el orquestador",
    )
    args = parser.parse_args()

    if args.modo == "orquestador":
        modo_orquestador(args.cargue)
    else:
        modo_validador(args.cargue)
