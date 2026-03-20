import pandas as pd
from sqlalchemy import create_engine
import concurrent.futures
from datetime import datetime
from pydantic import BaseModel
from typing import List, Optional
import time
from backend.config import db_configs
from backend.utils.logger import system_logger

class MoldData(BaseModel):
    codHer: str
    version: str
    pieza: str
    repeticion: str
    cantidadUsos: int
    fechaReleaseMant: Optional[str] = None
    ultimaFechaUso: Optional[str] = None
    clave: str


def fetch_dataframe(query: str, db_config, name: str) -> pd.DataFrame:
    """Ejecuta una consulta SQL y retorna un DataFrame usando SQLAlchemy"""
    system_logger.info(f"Iniciando consulta SQL para {name}...")
    start = time.time()
    try:
        engine = create_engine(db_config.connection_string)
        with engine.connect() as conn:
            df = pd.read_sql(query, conn)
        system_logger.info(f"Consulta {name} completada en {time.time() - start:.2f}s ({len(df)} filas)")
        return df
    except Exception as e:
        system_logger.error(f"Error en consulta {name}: {e}")
        return pd.DataFrame()


def get_molds_data() -> List[MoldData]:
    """
    Obtiene los datos de los herramentales M combinando las 4 bases de datos
    """
    # 1. Consulta UltimoMto (Productivity DB)
    query_ultimo_mto = """
    WITH Mantenimiento AS (
        SELECT 
            Tipo, CodHer, Version, Pieza, Repeticion, FechaReleaseMant,
            CASE 
                WHEN CodHer LIKE '%Z%' 
                THEN 'Z' + RIGHT('0000' + SUBSTRING(CodHer, CHARINDEX('Z', CodHer) + 1, LEN(CodHer)), 4)
                ELSE CodHer
            END AS CodHerNorm,
            CONCAT(
                CASE 
                    WHEN CodHer LIKE '%Z%' 
                    THEN 'Z' + RIGHT('0000' + SUBSTRING(CodHer, CHARINDEX('Z', CodHer) + 1, LEN(CodHer)), 4)
                    ELSE CodHer
                END, ' ', Version, ' ', Pieza, ' ', Repeticion
            ) AS Clave,
            ROW_NUMBER() OVER (
                PARTITION BY CONCAT(
                    CASE 
                        WHEN CodHer LIKE '%Z%' 
                        THEN 'Z' + RIGHT('0000' + SUBSTRING(CodHer, CHARINDEX('Z', CodHer) + 1, LEN(CodHer)), 4)
                        ELSE CodHer
                    END, ' ', Version, ' ', Pieza, ' ', Repeticion
                )
                ORDER BY FechaReleaseMant DESC
            ) AS Fila
        FROM AppControlInventarios_ManttoHead
        WHERE Estatus = 'Finalizado'
    )
    SELECT Tipo, CodHer, CodHerNorm, Version, Pieza, Repeticion, FechaReleaseMant, Clave
    FROM Mantenimiento
    WHERE Fila = 1
    """

    # 2. Consulta HistorialCargue (SmartFactory DB)
    query_historial = """
    WITH MoldeLimpio AS (
        SELECT *,
            TRIM(
                CASE 
                    WHEN TRIM([Molde]) LIKE 'M %' THEN SUBSTRING(TRIM([Molde]), 3, LEN([Molde]))
                    WHEN TRIM([Molde]) LIKE 'M[0-9]%' THEN SUBSTRING(TRIM([Molde]), 2, LEN([Molde]))
                    ELSE TRIM([Molde])
                END
            ) AS MoldeSinM
        FROM [SmartFactory].[dbo].[SF_Cargue_SAP_Hornos]
    ),
    MoldeNormalizado AS (
        SELECT *, REPLACE(MoldeSinM, '.', ' ') AS MoldeConEspacios
        FROM MoldeLimpio
    ),
    MoldeCortado AS (
        SELECT *,
            CHARINDEX(' ', MoldeConEspacios) AS Pos1,
            CHARINDEX(' ', MoldeConEspacios, CHARINDEX(' ', MoldeConEspacios) + 1) AS Pos2,
            CHARINDEX(' ', MoldeConEspacios, CHARINDEX(' ', MoldeConEspacios, CHARINDEX(' ', MoldeConEspacios) + 1) + 1) AS Pos3
        FROM MoldeNormalizado
    ),
    MoldeRecortado AS (
        SELECT *,
            LEFT(MoldeConEspacios, 
                CASE WHEN Pos3 > 0 THEN Pos3 - 1 ELSE LEN(MoldeConEspacios) END
            ) AS MoldeFinal
        FROM MoldeCortado
    ),
    MoldeSegmentos AS (
        SELECT *,
            TRIM(PARSENAME(REPLACE(MoldeFinal, ' ', '.'), 3)) AS Seg1,
            TRIM(PARSENAME(REPLACE(MoldeFinal, ' ', '.'), 2)) AS Seg2,
            TRIM(PARSENAME(REPLACE(MoldeFinal, ' ', '.'), 1)) AS Seg3
        FROM MoldeRecortado
    )
    SELECT 
        Orden, 
        [Fecha_cargue_PowerAPP], 
        [Fecha_Cargue_SAP], 
        [Molde],
        [Repeticion],
        CASE 
            WHEN Pos1 = 0 THEN CONCAT('R', TRIM([Molde]))
            ELSE CONCAT(
                RIGHT('0000' + ISNULL(Seg1, ''), IIF(LEN(ISNULL(Seg1, '')) >= 4, LEN(ISNULL(Seg1, '')), 4)), ' ',
                RIGHT('000' + ISNULL(Seg2, ''), 3), ' ',
                RIGHT('000' + ISNULL(Seg3, ''), 3), ' ',
                [Repeticion]
            )
        END AS Clave
    FROM MoldeSegmentos
    """

    # 3. Consulta ZFER (DB_COL_SAP DB)
    query_zfer = """
    WITH TablaPieza AS (
        SELECT 
            MATERIAL,
            CASE 
                WHEN ATWRT IN ('001', '002', '003', '004', '005', '006', '011', '012') THEN 'LATERAL'
                WHEN ATWRT = '000' THEN 'PARABRISAS'
                WHEN ATWRT = '009' THEN 'POSTERIOR'
                WHEN ATWRT = '090' THEN 'SRF90'
                WHEN ATWRT IN ('010', '025') THEN 'SRF10-25'
                ELSE 'OTROS'
            END AS T_PIEZA,
            ATWRT AS COD_PIEZA
        FROM ODATA_ZFER_CLASS_001
        WHERE ATNAM = 'Z_PIECE_TYPE'
    )
    SELECT P.MATERIAL, P.T_PIEZA, P.COD_PIEZA
    FROM TablaPieza P
    """

    # 4. Consulta Consulta1 (Comercial DB)
    query_consulta1 = """
    SELECT DISTINCT ZFER, ORDEN
    FROM BI_TAB_FIN_TURNO_SAP
    WHERE PTO_TRABAJO = '01CORTE' AND CLV_MODEL = '01VEXT' AND CONTADOR = 1
    """

    # Ejecutar las 4 consultas de forma paralela para acelerar la respuesta
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        f_mto = executor.submit(fetch_dataframe, query_ultimo_mto, db_configs.productivity, 'UltimoMto')
        f_historial = executor.submit(fetch_dataframe, query_historial, db_configs.smartfactory, 'HistorialCargue')
        f_zfer = executor.submit(fetch_dataframe, query_zfer, db_configs.zfer, 'ZFER')
        f_cons1 = executor.submit(fetch_dataframe, query_consulta1, db_configs.comercial, 'Consulta1')

        df_mto = f_mto.result()
        df_hist = f_historial.result()
        df_zfer = f_zfer.result()
        df_cons1 = f_cons1.result()

    if df_mto.empty:
        return []

    # Filtrar solo herramentales de Anillo (Moldes M) que según el mock son M, o su tipo.
    # O podríamos retornar todos y filtrar en frontend. El requerimiento dice:
    # "Solo para molde anillo, que son los que en la columna Molde inician con M"
    # Filtrar df_mto para quedarse solo con M (o donde CodHer contiene M o CodHerNorm es numérico puro tras quitar M)
    df_mto_m = df_mto[df_mto['CodHerNorm'].astype(str).str.startswith(('M',), na=False) | df_mto['CodHer'].astype(str).str.startswith(('M',), na=False)]
    if df_mto_m.empty:
        # A veces el CodHerNorm en anillos solo tiene los numeros, dejemos todo y filtramos los anillos.
        # En el frontend los anillos siempre se muestran. Mejor enviamos todos los tipos M
        df_mto_m = df_mto  # Enviamos todo y aplicamos logica

    # Join Historial con Consulta1
    df_hist = pd.merge(df_hist, df_cons1, left_on='Orden', right_on='ORDEN', how='left')
    
    # Join con ZFER
    df_hist = pd.merge(df_hist, df_zfer, left_on='ZFER', right_on='MATERIAL', how='left')

    # Determinar Fecha Cargue final (preferencia a Fecha_Cargue_SAP)
    if 'Fecha_Cargue_SAP' in df_hist.columns and 'Fecha_cargue_PowerAPP' in df_hist.columns:
        df_hist['FechaUso'] = df_hist['Fecha_Cargue_SAP'].combine_first(df_hist['Fecha_cargue_PowerAPP'])
    else:
        df_hist['FechaUso'] = df_hist.get('Fecha_Cargue_SAP', None)

    # Convertir a datetime para comparaciones
    df_hist['FechaUso'] = pd.to_datetime(df_hist['FechaUso'], errors='coerce')
    df_mto['FechaReleaseMant'] = pd.to_datetime(df_mto['FechaReleaseMant'], errors='coerce')

    resultados = []

    # Iterar cada molde M desde mantenimiento
    for _, row in df_mto.iterrows():
        # Verificamos si es anillo (M)
        cod = str(row['CodHerNorm']).strip()
        cod_her_orig = str(row['CodHer']).strip()
        # Si no empieza con M o es numérico (a veces M se quita), se considera Anillo si viene validado. 
        # Enviemos todos y el frontend/backend filtran "M "
        if not (cod_her_orig.startswith('M') or cod.startswith('M') or cod.isdigit()):
            continue
            
        # Filtrar repeticion 0 (se usa para calidad, no curvado)
        rep = str(row['Repeticion']).strip()
        if rep in ('0', '00', '000') or not rep:
            continue
            
        clave = str(row['Clave']).strip()
        fecha_mant = row['FechaReleaseMant']

        # Encontrar los usos de este molde en el historial
        usos = df_hist[df_hist['Clave'] == clave]
        
        usos_posteriores = 0
        ultima_fecha = None
        
        if not usos.empty:
            # Filtrar usos posteriores al último mantenimiento
            # Si no hay fecha de mantenimiento, todos son posteriores.
            if pd.notnull(fecha_mant):
                usos_futuros = usos[usos['FechaUso'] >= fecha_mant]
            else:
                usos_futuros = usos
            
            usos_posteriores = len(usos_futuros)
            if not usos_futuros.empty:
                ultima_fecha = usos_futuros['FechaUso'].max()

        # Formatear fechas
        fecha_mant_str = fecha_mant.strftime('%Y-%m-%d %H:%M') if pd.notnull(fecha_mant) else None
        ultima_fecha_str = ultima_fecha.strftime('%Y-%m-%d %H:%M') if pd.notnull(ultima_fecha) else None

        # Pieza real
        pieza_str = str(row['Pieza']) if pd.notnull(row['Pieza']) else ""
        
        # Para el codHer enviar siempre la versión más legible (generalmente CodHer)
        cod_her_final = cod_her_orig
        
        resultados.append(MoldData(
            codHer=cod_her_final,
            version=str(row['Version']) if pd.notnull(row['Version']) else "",
            pieza=pieza_str,
            repeticion=str(row['Repeticion']) if pd.notnull(row['Repeticion']) else "",
            cantidadUsos=usos_posteriores,
            fechaReleaseMant=fecha_mant_str,
            ultimaFechaUso=ultima_fecha_str,
            clave=clave
        ))

    return resultados
