from datetime import datetime, timedelta

def get_colombia_now() -> datetime:
    """
    Retorna la hora actual en Colombia (UTC-5) como un datetime naive.
    Asegura que tanto el entorno local como producción (servidores en UTC)
    generen la hora correcta para cálculos de turnos y BD.
    """
    return datetime.utcnow() - timedelta(hours=5)
