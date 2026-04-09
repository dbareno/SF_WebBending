import sqlalchemy as sa
from backend.config import db_configs
from backend.services.database_service import get_database_service

svc = get_database_service()
with svc._get_connection(db_configs.smartfactory) as conn:
    print("Conectado.")
    query = sa.text("UPDATE [dbo].[SF_Cargue_SAP_Hornos] SET Validador = :v, Resultado_Cargue = :r, Razon_Ajuste = :a WHERE ID = :i")
    params = {"v": 0, "r": 0, "a": "Test: Algo", "i": 3295}   # El ID que vi en la salida anterior era 3295
    print("Ejecutando con params:", params)
    try:
        res = conn.execute(query, params)
        print("Afectadas:", res.rowcount)
    except Exception as e:
        print("ERROR:", str(e))
