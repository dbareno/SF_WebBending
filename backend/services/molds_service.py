import pandas as pd
from sqlalchemy import create_engine
import concurrent.futures
from datetime import datetime
from pydantic import BaseModel
from typing import List, Optional
import time
import os
import json
from backend.config import db_configs
from backend.utils.logger import system_logger

# ------------------------------------------------------------------
# CONSTANTES (Lógica de Mantenimiento Híbrido)
# ------------------------------------------------------------------
CACHE_FILE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "..",
    "smart_buffer",
    "xlsx_db",
    "molds_cache.json"
)

UMBRAL_NIVEL_ALTO  = 5
LIMITE_PARABRISAS  = 10
LIMITE_GENERAL     = 25
PCT_PRECAUCION     = 0.80

# Excepciones de moldes con calibración estricta (1 uso máximo)
# Formato: lista de (cod_numerico_normalizado, version_numerica_normalizada)
MOLDES_CALIBRACION_ESTRICTA = [
    ('1244', '0'),  # X5 OEM Benteler — versiones 0 / 00 / 000
]
LIMITE_X5_OEM = 1

class MoldData(BaseModel):
    # Identificación
    codHer: str
    codHerNorm: str
    version: str
    pieza: str
    repeticion: str
    clave: str
    tipoMant: Optional[str] = None

    # Contador de usos
    cantidadUsos: int
    limiteUsos: int

    # Fechas
    fechaReleaseMant: Optional[str] = None
    ultimaFechaUso: Optional[str] = None

    # Estado del contador (baseline por usos)
    estadoContador: str

    # Alerta independiente por nivel
    alertaNivelAlto: bool
    usosNivelAlto: int
    ultimoUsoNivel: str

    # Ubicación física (desde AppControlInventarios_RegistroInventario)
    ubicacion: Optional[str] = None
    puesto: Optional[str] = None

    # Componente / Lote (Orden del último uso en historial)
    lote: Optional[str] = None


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
    Obtiene los datos de los herramentales M aplicando lógica Híbrida de Mantenimiento.
    """
    # 1. Consulta UltimoMto (Productivity DB) - Solo tipo 'M'
    query_ultimo_mto = """
    WITH Mantenimiento AS (
        SELECT 
            Tipo, CodHer, Version, Pieza, Repeticion, FechaReleaseMant, TipoMant,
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
    SELECT Tipo, CodHer, CodHerNorm, Version, Pieza, Repeticion, FechaReleaseMant, Clave, TipoMant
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

    # 3. Consulta ZFER (DB_COL_SAP DB) para complementar información requerida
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
    ),
    TablaNivel AS (
        SELECT MATERIAL, TRY_CAST(ATWRT AS FLOAT) AS NIVELAGP
        FROM ODATA_ZFER_CLASS_001
        WHERE ATNAM = 'Z_AGP_LEVEL'
    )
    SELECT P.MATERIAL, P.T_PIEZA, P.COD_PIEZA, N.NIVELAGP
    FROM TablaPieza P
    LEFT JOIN TablaNivel N ON P.MATERIAL = N.MATERIAL
    """

    # 4. Consulta Consulta1 (Comercial DB)
    query_consulta1 = """
    SELECT DISTINCT ZFER, ORDEN
    FROM BI_TAB_FIN_TURNO_SAP
    WHERE PTO_TRABAJO = '01CORTE' AND CLV_MODEL = '01VEXT' AND CONTADOR = 1
    """

    # 5. Consulta RegistroInventario (Productivity DB) - Ubicación física del molde
    # ROW_NUMBER() garantiza 1 sola fila por clave. Cuando se conozca la columna de
    # fecha exacta, reemplazar (SELECT NULL) por esa columna DESC para tomar siempre
    # el registro más reciente.
    query_inventario = """
    WITH InventarioRanked AS (
        SELECT
            RIGHT('0000' + CAST(TRY_CAST(CodMolde AS INT) AS VARCHAR(10)), 4)  AS CodMoldeNorm,
            RIGHT('000'  + LTRIM(RTRIM(CAST(TRY_CAST(Version   AS INT) AS VARCHAR(10)))), 3) AS VersionNorm,
            RIGHT('000'  + LTRIM(RTRIM(CAST(TRY_CAST(Pieza     AS INT) AS VARCHAR(10)))), 3) AS PiezaNorm,
            LTRIM(RTRIM(Repeticion)) AS Repeticion,
            Ubicacion,
            Puesto,
            Lote,
            ROW_NUMBER() OVER (
                PARTITION BY
                    TRY_CAST(CodMolde AS INT),
                    TRY_CAST(Version  AS INT),
                    TRY_CAST(Pieza    AS INT),
                    LTRIM(RTRIM(Repeticion))
                ORDER BY (SELECT NULL)  -- TODO: reemplazar por columna de fecha DESC
            ) AS rn
        FROM AppControlInventarios_RegistroInventario
        WHERE LTRIM(RTRIM(TIPO)) = 'M'
    )
    SELECT CodMoldeNorm, VersionNorm, PiezaNorm, Repeticion, Ubicacion, Puesto, Lote
    FROM InventarioRanked
    WHERE rn = 1
    """

    # Ejecutar paralelamente
    with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
        f_mto = executor.submit(fetch_dataframe, query_ultimo_mto, db_configs.productivity, 'UltimoMto')
        f_historial = executor.submit(fetch_dataframe, query_historial, db_configs.smartfactory, 'HistorialCargue')
        f_zfer = executor.submit(fetch_dataframe, query_zfer, db_configs.zfer, 'ZFER')
        f_cons1 = executor.submit(fetch_dataframe, query_consulta1, db_configs.comercial, 'Consulta1')
        f_inv = executor.submit(fetch_dataframe, query_inventario, db_configs.productivity, 'RegistroInventario')

        df_mto = f_mto.result()
        df_hist = f_historial.result()
        df_zfer = f_zfer.result()
        df_cons1 = f_cons1.result()
        df_inv = f_inv.result()

    if df_mto.empty:
        return []

    # ── Cruce con RegistroInventario (Ubicación / Puesto) ────────────────────
    # Todo este bloque está envuelto en try/except para garantizar que cualquier
    # error (tabla inexistente, cast fallido, NaN inesperado) NO rompa el flujo
    # principal. En caso de error simplemente se añaden columnas nulas.
    try:
        if not df_inv.empty:
            def _safe_pad(val, width: int) -> str:
                """Zero-pad numérico. Maneja NaN, None y strings no-numéricos."""
                if val is None:
                    return ''
                s = str(val).strip()
                if not s or s.lower() == 'nan':
                    return ''
                return str(int(s)).zfill(width) if s.isdigit() else s

            # Clave de cruce en df_mto
            # lambda segura: verifica que x sea str antes de llamar .isdigit()
            df_mto['_CodNumNorm'] = (
                df_mto['CodHer']
                .str.upper()
                .str.replace('M', '', regex=False)
                .str.strip()
                .apply(lambda x: x.zfill(4) if isinstance(x, str) and x.isdigit() else (x if isinstance(x, str) else ''))
            )
            df_mto['_VersionPad'] = df_mto['Version'].apply(lambda v: _safe_pad(v, 3))
            df_mto['_PiezaPad']   = df_mto['Pieza'].apply(lambda p: _safe_pad(p, 3))
            df_mto['_RepStr']     = df_mto['Repeticion'].astype(str).str.strip()
            df_mto['_JoinKey']    = (
                df_mto['_CodNumNorm'] + '|' +
                df_mto['_VersionPad'] + '|' +
                df_mto['_PiezaPad']   + '|' +
                df_mto['_RepStr']
            )

            # Clave de cruce en df_inv (columnas ya normalizadas por SQL)
            df_inv['_JoinKey'] = (
                df_inv['CodMoldeNorm'].astype(str).str.strip() + '|' +
                df_inv['VersionNorm'].astype(str).str.strip()  + '|' +
                df_inv['PiezaNorm'].astype(str).str.strip()    + '|' +
                df_inv['Repeticion'].astype(str).str.strip()
            )
            # Asegurar unicidad en df_inv antes del join (por si acaso)
            df_inv_unique = df_inv.drop_duplicates(subset='_JoinKey', keep='first')

            df_mto = pd.merge(
                df_mto,
                df_inv_unique[['_JoinKey', 'Ubicacion', 'Puesto', 'Lote']],
                on='_JoinKey',
                how='left'
            )
            system_logger.info(
                f"JOIN RegistroInventario: {df_inv_unique['_JoinKey'].nunique()} claves únicas. "
                f"Moldes con ubicación: {df_mto['Ubicacion'].notna().sum()}/{len(df_mto)}"
            )
        else:
            system_logger.warning("RegistroInventario vacío o tabla no encontrada. Ubicación/Puesto/Lote = None.")
            df_mto['Ubicacion'] = None
            df_mto['Puesto']    = None
            df_mto['Lote']      = None
    except Exception as e:
        system_logger.error(f"Error en cruce RegistroInventario (no crítico): {e}. Ubicación/Puesto/Lote = None.")
        df_mto['Ubicacion'] = None
        df_mto['Puesto']    = None
        df_mto['Lote']      = None

    # Join Historial con Consulta1 (Para obtener ZFER)
    df_hist = pd.merge(df_hist, df_cons1, left_on='Orden', right_on='ORDEN', how='left')
    
    # Join con ZFER (Para T_PIEZA y NIVELAGP si falta)
    df_hist = pd.merge(df_hist, df_zfer, left_on='ZFER', right_on='MATERIAL', how='left')

    # Resolver Fecha Cargue (preferencia Fecha_Cargue_SAP)
    if 'Fecha_Cargue_SAP' in df_hist.columns and 'Fecha_cargue_PowerAPP' in df_hist.columns:
        df_hist['FechaUso'] = df_hist['Fecha_Cargue_SAP'].combine_first(df_hist['Fecha_cargue_PowerAPP'])
    else:
        df_hist['FechaUso'] = df_hist.get('Fecha_Cargue_SAP', None)

    df_hist['FechaUso'] = pd.to_datetime(df_hist['FechaUso'], errors='coerce')
    df_mto['FechaReleaseMant'] = pd.to_datetime(df_mto['FechaReleaseMant'], errors='coerce')

    # Resolver NIVELAGP
    # Usar el del historial si existe, si no, usar el de ZFER
    if 'NIVELAGP_HISTORIAL' in df_hist.columns:
        df_hist['NIVELAGP_FINAL'] = df_hist['NIVELAGP_HISTORIAL'].combine_first(df_hist.get('NIVELAGP', pd.Series(dtype=float)))
    else:
        df_hist['NIVELAGP_FINAL'] = df_hist.get('NIVELAGP', 0)
    
    # Asegurar numérico
    df_hist['NIVELAGP_FINAL'] = pd.to_numeric(df_hist['NIVELAGP_FINAL'], errors='coerce').fillna(0)

    resultados = []

    # Iterar cada molde M desde mantenimiento
    for _, row in df_mto.iterrows():
        tipo_mto = str(row.get('Tipo', '')).strip()
        cod = str(row['CodHerNorm']).strip()
        cod_her_orig = str(row['CodHer']).strip()
        
        # Filtros de exclusión
        # Preservar la lógica original pero tolerando espacios en códigos numéricos
        cod_clean = cod.replace(' ', '')
        if not (cod_her_orig.startswith('M') or cod.startswith('M') or cod_clean.isdigit()):
            continue
        rep = str(row['Repeticion']).strip()
        if rep in ('0', '00', '000') or not rep:
            continue
            
        clave = str(row['Clave']).strip()
        fecha_mant = row['FechaReleaseMant']

        # Encontrar usos en historial
        usos = df_hist[df_hist['Clave'] == clave]
        
        # Usos post-mto
        if pd.notnull(fecha_mant):
            usos_futuros = usos[usos['FechaUso'] > fecha_mant]
        else:
            usos_futuros = usos
            
        cantidad_usos = len(usos_futuros)
        ultima_fecha = None
        t_pieza_ultimo_uso = None
        nivel_ultimo_uso = 0.0
        
        # Evaluar Alerta Nivel Alto
        # Count de usos donde NIVELAGP >= UMBRAL_NIVEL_ALTO
        usos_nivel_alto = len(usos_futuros[usos_futuros['NIVELAGP_FINAL'] >= UMBRAL_NIVEL_ALTO])
        alerta_nivel_alto = usos_nivel_alto >= 1

        if not usos_futuros.empty:
            # Uso más reciente para deducir Límite y Último Nivel
            uso_reciente = usos_futuros.loc[usos_futuros['FechaUso'].idxmax()]
            ultima_fecha = uso_reciente['FechaUso']
            t_pieza_ultimo_uso = uso_reciente.get('T_PIEZA')
            nivel_ultimo_uso = uso_reciente.get('NIVELAGP_FINAL', 0)
        
        ultimo_uso_nivel = 'ALTO' if nivel_ultimo_uso >= UMBRAL_NIVEL_ALTO else 'BAJO'
            
        # Determinar Límite Aplicable
        # — Primero verificar si el molde cae en una excepción de calibración estricta —
        cod_numerico = cod_her_orig.upper().replace('M', '').replace(' ', '')
        version_str = str(row.get('Version', '')).strip()
        # Normalizar version: quitar ceros a la izquierda → '000' / '00' / '0' → '0'
        try:
            version_norm = str(int(version_str)) if version_str else ''
        except ValueError:
            version_norm = version_str

        es_calibracion_estricta = any(
            cod_numerico == cod_exc and version_norm == ver_exc
            for cod_exc, ver_exc in MOLDES_CALIBRACION_ESTRICTA
        )

        if es_calibracion_estricta:
            limite_usos = LIMITE_X5_OEM
        elif t_pieza_ultimo_uso == 'PARABRISAS' or t_pieza_ultimo_uso == 'POSTERIOR':
            limite_usos = LIMITE_PARABRISAS
        elif t_pieza_ultimo_uso == 'LATERAL':
            limite_usos = LIMITE_GENERAL
        else:
            # Lógica fallback si no hay historial: usar código de pieza del Mto
            pieza_mto = str(row['Pieza']) if pd.notnull(row['Pieza']) else ""
            if pieza_mto in ('0', '00', '000', '9', '09', '009'):
                limite_usos = LIMITE_PARABRISAS
            else:
                limite_usos = LIMITE_GENERAL

        # Estado Contador
        if cantidad_usos >= limite_usos or alerta_nivel_alto:
            estado_contador = 'ALERTA'
        elif cantidad_usos >= limite_usos * PCT_PRECAUCION:
            estado_contador = 'PRECAUCION'
        else:
            estado_contador = 'OK'

        # Dar formato
        fecha_mant_str = fecha_mant.strftime('%Y-%m-%d %H:%M') if pd.notnull(fecha_mant) else None
        ultima_fecha_str = ultima_fecha.strftime('%Y-%m-%d %H:%M') if pd.notnull(ultima_fecha) else None
        
        # Recuperar Ubicacion / Puesto / Lote del JOIN (puede ser NaN si no hubo coincidencia)
        _ubicacion = row.get('Ubicacion')
        _puesto    = row.get('Puesto')
        _lote      = row.get('Lote')

        resultados.append(MoldData(
            codHer=cod_her_orig,
            codHerNorm=cod,
            version=str(row['Version']) if pd.notnull(row['Version']) else "",
            pieza=str(row['Pieza']) if pd.notnull(row['Pieza']) else "",
            repeticion=rep,
            clave=clave,
            tipoMant=str(row.get('TipoMant')) if pd.notnull(row.get('TipoMant')) else None,
            cantidadUsos=cantidad_usos,
            limiteUsos=limite_usos,
            fechaReleaseMant=fecha_mant_str,
            ultimaFechaUso=ultima_fecha_str,
            estadoContador=estado_contador,
            alertaNivelAlto=alerta_nivel_alto,
            usosNivelAlto=usos_nivel_alto,
            ultimoUsoNivel=ultimo_uso_nivel,
            ubicacion=str(_ubicacion) if pd.notnull(_ubicacion) else None,
            puesto=str(_puesto) if pd.notnull(_puesto) else None,
            lote=str(_lote).strip() if pd.notnull(_lote) and str(_lote).strip() not in ('', 'nan') else None,
        ))

    return resultados


def refresh_molds_cache() -> List[MoldData]:
    """
    Actualiza el caché de moldes ejecutando la consulta completa y guardando
    los resultados en un archivo JSON. Retorna la lista actualizada.
    """
    system_logger.info("Iniciando actualización de caché de moldes en segundo plano...")
    start = time.time()
    
    resultados = get_molds_data()
    
    # Asegurar que el directorio exista
    os.makedirs(os.path.dirname(CACHE_FILE_PATH), exist_ok=True)
    
    # Convertir a dicts y guardar
    with open(CACHE_FILE_PATH, "w", encoding="utf-8") as f:
        json.dump([r.dict() for r in resultados], f, ensure_ascii=False, indent=2)
        
    system_logger.info(f"Caché de moldes actualizado en {time.time() - start:.2f}s ({len(resultados)} items).")
    return resultados


def get_cached_molds() -> List[MoldData]:
    """
    Retorna los datos de moldes desde el caché (rápido).
    Si el archivo no existe, fuerza una actualización (lento).
    """
    if not os.path.exists(CACHE_FILE_PATH):
        system_logger.warning("Caché de moldes no encontrado. Ejecutando actualización initial completa...")
        return refresh_molds_cache()
        
    try:
        with open(CACHE_FILE_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [MoldData(**item) for item in data]
    except Exception as e:
        system_logger.error(f"Error leyendo caché de moldes: {e}. Forzando actualización completa...")
        return refresh_molds_cache()
