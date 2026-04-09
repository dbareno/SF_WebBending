import sqlalchemy as sa
from backend.config import db_configs
from backend.services.database_service import get_database_service

svc = get_database_service()
with svc._get_connection(db_configs.smartfactory) as conn:
    razon = "R09 — Orden 11226718: Parabrisas (PBS) con cristal de 12mm no puede procesarse en el horno H2. Espesores detectados: ['10', '8', '6', '10', '12', '6', '6']."
    params = {"v": 0, "r": 0, "a": razon, "i": 3295}
    query = """
        UPDATE [dbo].[SF_Cargue_SAP_Hornos]
        SET Validador = :v,
            Resultado_Cargue = :r,
            Razon_Ajuste = :a
        WHERE ID = :i
    """
    try:
        conn.execute(sa.text(query), params)
        print("EXITO")
    except Exception as e:
        print("ERROR:", str(e))
