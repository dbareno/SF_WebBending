# -*- coding: utf-8 -*-
"""
Service for RyR Planta (Rechazos y Reprocesos)
====================================
Fetches and processes reject data from the Comercial database, calculating
shifts, timestamps, and oven captains.
"""

import pandas as pd
from typing import Dict, Any

from backend.services.database_service import DatabaseService
from backend.config import db_configs
from backend.utils.logger import api_logger
from backend.utils.json_utils import df_to_json_ready_dict

class RyRPlantaService:
    def __init__(self):
        self.db_service = DatabaseService()
        self.logger = api_logger

    def get_ryr_data(self) -> Dict[str, Any]:
        """
        Retrieves RyR data, processes calculated columns, and returns for API.
        """
        query = """
        WITH op AS (
            SELECT CAST(ORDEN AS int) AS ORDEN, MERCADO, DESC_CLIENTE, VehCode, VehModel FROM [dbo].[VW_CAMBIOESTADO]
                WHERE [DATE_NOTIF] >= DATEADD(MONTH, -4, DATEFROMPARTS(YEAR(GETDATE()), MONTH(GETDATE()), 1))
          AND [DATE_NOTIF] < DATEADD(DAY, 1, EOMONTH(GETDATE()))
                AND PTO_TRABAJO = '01CORTE'
                AND CLV_MODEL   = '01VEXT'
                AND CONTADOR    = 1
        )
        SELECT CAST(R.ORDEN AS int) AS ORDEN, CAST(MATERIAL AS int) AS ZFER, R.DESC_MATERIAL,
            CASE WHEN PATINDEX('%[0-9][0-9][0-9]%', R.DESC_MATERIAL) > 0
                    THEN SUBSTRING(R.DESC_MATERIAL, PATINDEX('%[0-9][0-9][0-9]%', R.DESC_MATERIAL), 3)
                ELSE NULL
            END                         AS PIEZA,
            PUESTO_TRABAJO, CLAVE_MODELO, CAST(FECHA_ALTA AS date) AS FECHA_RECHAZO,  DATEPART(WEEK, FECHA_ALTA) AS NumeroSemana,  
            CAST(STUFF(STUFF(RIGHT('000000' + CAST(HORA_ALTA AS varchar(6)), 6), 3, 0, ':'), 6, 0, ':') AS time) AS HORA_RECHAZO,
            DESC_EMPLEADO,TIPO, DESC_DEFECTO, DESC_ORIGEN, DESC_CAUSA, SET_AREA, NIVEL_AGP, DESC_GEOMETRIA,
            CAST(
            ROUND(
                CASE 
                    WHEN RIGHT(ENWRT, 2) = '00' THEN ENWRT/100 
                    ELSE ENWRT 
                END, 2) AS DECIMAL(18,2)) CostoRechazo,
            CAST(
            ROUND(
                CASE 
                    WHEN RIGHT(ENWRT, 2) = '00' THEN (ENWRT/100.0) / 4000
                    ELSE ENWRT / 4000.0
                END, 2) AS DECIMAL(18,2)) AS CostoRechazoUSD,
            FORMU, MERCADO, DESC_CLIENTE, VehCode, VehModel
        FROM T_PBI_RECHAZO_COSTO_HIST R INNER JOIN op ON R.ORDEN = op.ORDEN
        WHERE FECHA_ALTA >= DATEADD(MONTH, -4, DATEFROMPARTS(YEAR(GETDATE()), MONTH(GETDATE()), 1))
          AND FECHA_ALTA < DATEADD(DAY, 1, EOMONTH(GETDATE()))
          AND TIPO <> 'RECHAZO PLAN' 
          AND ID_ORIGEN = 'CURVADO' 
        ORDER BY FECHA_ALTA DESC, PUESTO_TRABAJO DESC;
        """
        # AND ID_ORIGEN = 'CURVADO' #se coloca debajo de RECHAZO PLAN
        try:
            # Query from "comercial" DB as specified in prompt
            df = self.db_service.execute_query(query, db_configs.comercial)

            if df.empty:
                return {
                    'success': True,
                    'data': [],
                    'last_updated': pd.Timestamp.now().isoformat()
                }

            # 1. Calculate 'Datetime rechazo'
            df['Datetime rechazo'] = pd.to_datetime(
                df['FECHA_RECHAZO'].astype(str) + ' ' + df['HORA_RECHAZO'].astype(str),
                errors='coerce'
            )

            # 2. Calculate 'Turno'
            def calculate_turno(row):
                dt = row['Datetime rechazo']
                if pd.isna(dt):
                    return "T1"
                dia = dt.dayofweek  # 0 = Monday, ..., 6 = Sunday
                hora = dt.hour
                
                if dia == 0 or dia == 6:  # Monday or Sunday
                    if 21 <= hora <= 23: return "T1"
                    elif 5 <= hora < 13: return "T2"
                    elif 13 <= hora < 21: return "T3"
                    else: return "T1"
                elif dia == 5:  # Saturday
                    if 21 <= hora <= 23: return "T1"
                    elif 5 <= hora < 11: return "T2"
                    elif 11 <= hora < 17: return "T3"
                    else: return "T1"
                else:  # Tuesday to Friday
                    if 20 <= hora <= 23: return "T1"
                    elif 5 <= hora < 12: return "T2"
                    elif 12 <= hora < 20: return "T3"
                    else: return "T1"
                    
            df['Turno'] = df.apply(calculate_turno, axis=1)

            # 3. Calculate 'CapitanHornos'
            def calculate_capitan(row):
                turno = row['Turno']
                semana = row.get('NumeroSemana')
                if pd.isna(semana) and not pd.isna(row['Datetime rechazo']):
                    semana = row['Datetime rechazo'].isocalendar().week
                elif pd.isna(semana):
                    return None
                    
                turnos_base = ["Luis de Hoyos", "Ciro Maldonado", "Uber Pinzón"]
                
                if turno == "T1": indice_turno = 0
                elif turno == "T2": indice_turno = 1
                elif turno == "T3": indice_turno = 2
                else: return None
                
                offset = (semana - 1) % 3
                indice_final = int((indice_turno + offset) % 3)
                
                return turnos_base[indice_final]

            df['CapitanHornos'] = df.apply(calculate_capitan, axis=1)

            # Format Datetime rechazo as ISO string for JSON serialization
            df['Datetime rechazo'] = df['Datetime rechazo'].apply(lambda x: x.isoformat() if pd.notnull(x) else None)

            # Fill NA to prevent JSON serialization errors
            df.fillna(value="", inplace=True)
            
            # Convert to dict for response
            data = df_to_json_ready_dict(df)
            
            return {
                'success': True,
                'data': data,
                'last_updated': pd.Timestamp.now().isoformat()
            }

        except Exception as e:
            self.logger.error(f"Error fetching RyR Planta data: {str(e)}")
            return {
                'success': False,
                'error': str(e)
            }

_ryr_service = None

def get_ryr_service() -> RyRPlantaService:
    global _ryr_service
    if _ryr_service is None:
        _ryr_service = RyRPlantaService()
    return _ryr_service
