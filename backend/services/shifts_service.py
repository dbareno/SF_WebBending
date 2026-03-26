from datetime import datetime, timedelta, time
from typing import Dict, List, Optional
import os
import pandas as pd
import pyodbc
from backend.config import db_configs

_XLSX_DB_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "smart_buffer", "xlsx_db")
TEST_XLSX    = os.path.join(_XLSX_DB_DIR, "SF_Cargue_SAP_Hornos_TEST.xlsx")

# Reglas de Turnos por "Día Lógico" (1=Lunes ... 7=Domingo).
# start_offset y end_offset representan días de diferencia con el Día Lógico indicado.
SHIFT_RULES = {
    1: { # Lunes
        "T1": {"start_offset": -1, "start_time": time(18, 0), "end_offset": 0, "end_time": time(5, 0)},
        "T2": {"start_offset": 0,  "start_time": time(5, 0),  "end_offset": 0, "end_time": time(13, 0)},
        "T3": {"start_offset": 0,  "start_time": time(13, 0), "end_offset": 0, "end_time": time(21, 0)},
    },
    2: { # Martes
        "T1": {"start_offset": -1, "start_time": time(21, 0), "end_offset": 0, "end_time": time(5, 0)},
        "T2": {"start_offset": 0,  "start_time": time(5, 0),  "end_offset": 0, "end_time": time(12, 30)},
        "T3": {"start_offset": 0,  "start_time": time(12, 30),"end_offset": 0, "end_time": time(20, 0)},
    },
    3: { # Miércoles
        "T1": {"start_offset": -1, "start_time": time(20, 0), "end_offset": 0, "end_time": time(5, 0)},
        "T2": {"start_offset": 0,  "start_time": time(5, 0),  "end_offset": 0, "end_time": time(12, 30)},
        "T3": {"start_offset": 0,  "start_time": time(12, 30),"end_offset": 0, "end_time": time(20, 0)},
    },
    4: { # Jueves
        "T1": {"start_offset": -1, "start_time": time(20, 0), "end_offset": 0, "end_time": time(5, 0)},
        "T2": {"start_offset": 0,  "start_time": time(5, 0),  "end_offset": 0, "end_time": time(12, 30)},
        "T3": {"start_offset": 0,  "start_time": time(12, 30),"end_offset": 0, "end_time": time(20, 0)},
    },
    5: { # Viernes
        "T1": {"start_offset": -1, "start_time": time(20, 0), "end_offset": 0, "end_time": time(5, 0)},
        "T2": {"start_offset": 0,  "start_time": time(5, 0),  "end_offset": 0, "end_time": time(12, 30)},
        "T3": {"start_offset": 0,  "start_time": time(12, 30),"end_offset": 0, "end_time": time(20, 0)},
    },
    6: { # Sábado
        "T1": {"start_offset": -1, "start_time": time(20, 0), "end_offset": 0, "end_time": time(5, 0)},
        "T2": {"start_offset": 0,  "start_time": time(5, 0),  "end_offset": 0, "end_time": time(11, 0)},
        "T3": {"start_offset": 0,  "start_time": time(11, 0), "end_offset": 0, "end_time": time(17, 0)},
    },
    7: { # Domingo
        "T1": {"start_offset": -1, "start_time": time(17, 0), "end_offset": 0, "end_time": time(5, 0)},
        "T2": {"start_offset": 0,  "start_time": time(5, 0),  "end_offset": 0, "end_time": time(16, 0)},
    }
}

def _get_logical_day_boundaries(logical_date: datetime.date) -> Dict:
    """Construye los límites exactos de los turnos para un Día Lógico específico."""
    iso_weekday = logical_date.isoweekday()
    rules = SHIFT_RULES[iso_weekday]
    
    shifts = []
    # T1, T2, T3 (y extraer global start y end del Día Lógico)
    turnos_sorted = sorted(rules.keys()) # T1, T2, T3
    
    dia_start = None
    dia_end = None
    
    for req_turno in turnos_sorted:
        td = rules[req_turno]
        s_date = logical_date + timedelta(days=td["start_offset"])
        e_date = logical_date + timedelta(days=td["end_offset"])
        
        s_dt = datetime.combine(s_date, td["start_time"])
        e_dt = datetime.combine(e_date, td["end_time"])
        
        shifts.append({
            "turno": req_turno,
            "inicio": s_dt,
            "fin": e_dt,
            "set_area": 0.0 # Placeholder
        })
        
        if dia_start is None or s_dt < dia_start:
            dia_start = s_dt
        if dia_end is None or e_dt > dia_end:
            dia_end = e_dt
            
    return {
        "logical_date": logical_date,
        "iso_weekday": iso_weekday,
        "start": dia_start,
        "end": dia_end,
        "shifts": shifts
    }

def get_current_shifts(now: Optional[datetime] = None) -> List[Dict]:
    """
    Identifica el Día Lógico correcto basado en la hora actual
    y devuelve los límites de los turnos de dicho día.
    """
    if now is None:
        now = datetime.now()
        
    # El día lógico puede ser hoy, ayer (si son las 02:00 am del mates pertenece al Lunes) o mañana (poco probable)
    candidates = [now.date() - timedelta(days=1), now.date(), now.date() + timedelta(days=1)]
    
    current_bd = None
    for cand in candidates:
        bd = _get_logical_day_boundaries(cand)
        # Check if "now" falls within the global logical day boundaries
        if bd["start"] <= now < bd["end"]:
            current_bd = bd
            break
            
    # Fallback si por alguna razón cae en el pequeño hueco del domingo en la tarde (16:00 a 18:00)
    # Devolveremos el día lógico que esté mas "cerca", o siembre lo asignamos al domingo
    if current_bd is None:
        # Fallback al día de hoy sin restricciones si está en el hueco
        current_bd = _get_logical_day_boundaries(now.date())
        
    return current_bd["shifts"]


def get_produccion_ultimos_dias(n_dias: int = 3) -> list:
    """
    Calcula el Set Área producido en los últimos n_dias días lógicos,
    excluyendo duplicados y reprocesos (filtro CV_REP = 'Regular').

    Reutiliza ProductionService.get_production_dashboard() ya existente.

    Returns:
        Lista de dicts [{fecha, area_m2, piezas}] ordenada cronológicamente.
    """
    from backend.services.production_service import ProductionService

    hoy = datetime.now().date()
    start = hoy - timedelta(days=n_dias)

    service = ProductionService()
    try:
        data = service.get_production_dashboard(
            start_date=start.strftime("%Y-%m-%d"),
            end_date=hoy.strftime("%Y-%m-%d 23:59:59"),
            cv_rep_filters=["Regular"],
        )
    except Exception as e:
        print(f"Error en get_produccion_ultimos_dias: {e}")
        return []

    # Rellenar días sin producción para que siempre haya n_dias entradas
    daily_map: dict = {}
    for row in data.get("daily", []):
        daily_map[row["Date_Only"]] = row

    resultado = []
    for i in range(n_dias):
        fecha = (hoy - timedelta(days=n_dias - 1 - i)).strftime("%Y-%m-%d")
        row = daily_map.get(fecha, {"Date_Only": fecha, "piezas": 0, "area_m2": 0.0})
        resultado.append({
            "fecha": fecha,
            "area_m2": round(float(row.get("area_m2", 0)), 4),
            "piezas": int(row.get("piezas", 0)),
        })

    return resultado


def get_shift_metrics(now: Optional[datetime] = None) -> List[Dict]:
    """
    Obtiene los turnos del día lógico actual y calcula el Set Área 
    ejecutado por turno leyendo la base de datos de Cargues.
    """
    shifts = get_current_shifts(now)
    
    # 1. Tratar de leer desde SQL (SF_Cargue_SAP_Hornos)
    try:
        # Extraer los limites de todos los turnos para hacer una sola querie eficiente
        earliest_dt = min(s["inicio"] for s in shifts)
        latest_dt = max(s["fin"] for s in shifts)
        
        # Conectar a SQL Server (SF)
        driver = db_configs.smartfactory.DRIVER
        import platform
        if platform.system() != 'Windows' and driver == 'SQL Server':
            driver = 'ODBC Driver 18 for SQL Server'
            
        conn_str = (
            f"Driver={{{driver}}};"
            f"Server={db_configs.smartfactory.SERVER};"
            f"Database={db_configs.smartfactory.DB};"
            f"UID={db_configs.smartfactory.USER};"
            f"PWD={db_configs.smartfactory.PASSWORD};"
            "TrustServerCertificate=yes;"
        )
        
        # Format datetimes exactly as SQL Server unambiguous string 'YYYYMMDD HH:MM:SS'
        earliest_str = earliest_dt.strftime('%Y%m%d %H:%M:%S')
        latest_str = latest_dt.strftime('%Y%m%d %H:%M:%S')
        
        query = f"""
            SELECT Fecha_cargue_PowerAPP, Set_area 
            FROM dbo.SF_Cargue_SAP_Hornos 
            WHERE Fecha_cargue_PowerAPP >= '{earliest_str}' 
            AND Fecha_cargue_PowerAPP < '{latest_str}'
        """
        
        with pyodbc.connect(conn_str) as conn:
            df_logico = pd.read_sql(query, conn)
            
        if df_logico.empty:
            for s in shifts:
                s["inicio"] = s["inicio"].isoformat()
                s["fin"] = s["fin"].isoformat()
            return shifts
            
        # Parse Dates (safely remove timezone if present)
        df_dt = pd.to_datetime(df_logico['Fecha_cargue_PowerAPP'], errors='coerce')
        if df_dt.dt.tz is not None:
            df_dt = df_dt.dt.tz_localize(None)
        df_logico['Fecha_cargue_PowerAPP'] = df_dt
        # Ensure Numeric Set Area
        df_logico['Set_area'] = pd.to_numeric(df_logico['Set_area'], errors='coerce').fillna(0.0)
        
        for s in shifts:
            st = s["inicio"]
            et = s["fin"]
            mask = (df_logico['Fecha_cargue_PowerAPP'] >= st) & (df_logico['Fecha_cargue_PowerAPP'] < et)
            total_area = df_logico.loc[mask, 'Set_area'].sum()
            
            s["set_area"] = round(float(total_area), 4)
            s["inicio"] = st.isoformat()
            s["fin"] = et.isoformat()
            
        return shifts
        
    except Exception as e:
        print(f"Error calculando métricas de turno: {e}")
        for s in shifts:
            if isinstance(s["inicio"], datetime):
                s["inicio"] = s["inicio"].isoformat()
            if isinstance(s["fin"], datetime):
                s["fin"] = s["fin"].isoformat()
        return shifts
