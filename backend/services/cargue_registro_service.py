# -*- coding: utf-8 -*-
"""
Servicio de Registro de Cargues (Modo Pruebas)
===============================================
Consulta masas reales desde SAP (ZFER) y persiste los registros
de cargue en un archivo Excel local SF_Cargue_SAP_Hornos_TEST.xlsx,
replicando la estructura de dbo.SF_Cargue_SAP_Hornos.

IMPORTANTE: Este servicio NUNCA escribe en la tabla de producción
dbo.SF_Cargue_SAP_Hornos. Solo opera sobre el archivo Excel de pruebas.
"""

import os
import uuid
from datetime import datetime
from typing import List, Dict, Optional

import pandas as pd
import pyodbc
from sqlalchemy import create_engine, text

from backend.config import db_configs
from backend.services.pending_cargues_service import agregar_ordenes_pendientes
from backend.services.shifts_service import get_current_shifts
from backend.utils.time_utils import get_colombia_now

# ─── Rutas ────────────────────────────────────────────────────────────────────
_MODULE_DIR  = os.path.dirname(os.path.abspath(__file__))
_XLSX_DB_DIR = os.path.join(_MODULE_DIR, "..", "smart_buffer", "xlsx_db")
TEST_XLSX    = os.path.join(_XLSX_DB_DIR, "SF_Cargue_SAP_Hornos_TEST.xlsx")

# ─── Columnas del Excel (replica dbo.SF_Cargue_SAP_Hornos) ───────────────────
CARGUE_COLUMNS = [
    "ID",
    "Orden",
    "Id_operario",
    "Cargado_SAP",
    "Fecha_cargue_PowerAPP",
    "Fecha_Cargue_SAP",
    "Razon",
    "Operacion",
    "Posicion",
    "Horno",
    "Molde",
    "Repeticion",
    "Tipo_Cargue",
    "Cargue_Unico",
    "Masa",
    "Masa_total",
    "Set_area",
]

# ─── Mapeo Reverso Hornos ─────────────────────────────────────────────────────
MAPEO_REVERSO_HORNOS: Dict[str, str] = {
    "s1":  "01-HCS01",
    "h1":  "01-HCV001",
    "h2":  "01-HCV002",
    "s2":  "01-HCS02",
    "s3":  "01-HCS03",
    "h9":  "01-HCV09",
    "h10": "01-HCV10",
}

# ─── Query ZFER para obtener masa ─────────────────────────────────────────────
_ZFER_QUERY = """
With A as (Select MATERIAL, ATWRT As FORMULA From ODATA_ZFER_CLASS_001 Where ATNAM = 'Z_FORMULA_CODE'),
B as (SELECT MATERIAL, [100], [200], [300], [400], [500], [600], [700], [800], [900] FROM (SELECT MATERIAL, POSICION, CONCAT(LEFT(TIPO, 1), ESPESOR) AS TIPO_CONCAT
    FROM ODATA_ZFER_BOM Where (TIPO = 'SL' or TIPO = 'BORO') and right(POSICION,2) = 00) AS fuente PIVOT (MAX(TIPO_CONCAT) FOR POSICION IN ([100], [200], [300], [400], [500], [600], [700], [800], [900])) AS pivote),
O as (Select MATERIAL, [099], [199], [299], [3600], [3700]
  From (Select MATERIAL, CONCAT(LEFT(TIPO, 1), ESPESOR) AS TIPO_CONCAT, POSICION From ODATA_ZFER_BOM Where POSICION IN (099, 199, 299, 3600, 3700)) AS fuente
  PIVOT (MAX(TIPO_CONCAT) FOR POSICION IN ([099], [199], [299], [3600], [3700])) AS pivote),
C as (Select MATERIAL, TEXTO_BREVE_MATERIAL From ODATA_ZFER_HEAD Where STATUS is null),
T as (Select MATERIAL, ATWRT as Tipo From ODATA_ZFER_CLASS_001 Where ATNAM = 'Z_PIECE_TYPE'),
V as (Select MATERIAL, ATWRT as Vehiculo From ODATA_ZFER_CLASS_001 Where ATNAM = 'Z_VEHICLE_CODE'),
L as (Select MATERIAL, ATWRT as NIVEL From ODATA_ZFER_CLASS_001 Where ATNAM = 'Z_AGP_LEVEL'),
Vs as (Select MATERIAL, ATWRT as Version From ODATA_ZFER_CLASS_001 Where ATNAM = 'Z_AGP_VERSION'),
G as (Select MATERIAL, CASE WHEN ATWRT = '01' THEN 'PLANA' ELSE 'CURVA' END as Geometria From ODATA_ZFER_CLASS_001 Where ATNAM = 'Z_GEOMETRY_TYPE'),
MG as (SELECT MATERIAL, [9000] AS MOLDE, [9200] AS GALGA FROM (SELECT MATERIAL, POSICION, CONCAT(DENOMINACION_COMPONENTE, ESPESOR) AS TIPO_CONCAT
    FROM ODATA_ZFER_BOM WHERE POSICION IN (9000, 9200)) AS fuente PIVOT (MAX(TIPO_CONCAT) FOR POSICION IN ([9000], [9200])) AS pivote),
VOL as (SELECT MATERIAL, ROUND(SUM(
        ISNULL(CAST(DIMEN_BRUTA_1 AS FLOAT), 0) *
        ISNULL(CAST(DIMEN_BRUTA_2 AS FLOAT), 0) *
        ISNULL(CAST(ESPESOR AS FLOAT), 0)
      ) / 1000000000 * 2500, 2) as Masa_Soda,
    ROUND(SUM(ISNULL(CAST(DIMEN_BRUTA_1 AS FLOAT), 0) *
        ISNULL(CAST(DIMEN_BRUTA_2 AS FLOAT), 0) *
        ISNULL(CAST(ESPESOR AS FLOAT), 0) * CASE
          WHEN TIPO = 'SL' THEN 2500 WHEN TIPO = 'BORO' THEN 2300
          ELSE 2500 END) / 1000000000, 2) as Masa_Real
      FROM ODATA_ZFER_BOM WHERE CLASE IS NOT NULL GROUP BY MATERIAL)
Select DISTINCT V.Vehiculo, Vs.Version, T.Tipo, A.MATERIAL, G.Geometria, L.NIVEL, A.FORMULA,
  CONCAT_WS('-', NULLIF(B.[100],''), NULLIF(B.[200],''), NULLIF(B.[300],''), NULLIF(B.[400],''),
    NULLIF(B.[500],''), NULLIF(B.[600],''), NULLIF(B.[700],''), NULLIF(B.[800],''), NULLIF(B.[900],'')) as Composicion,
  O.[099], O.[199], O.[299], O.[3600], O.[3700], MG.MOLDE, MG.GALGA,
  ISNULL(VOL.Masa_Soda, 0) as Masa_Soda, ISNULL(VOL.Masa_Real, 0) as Masa_Real
From C Left join B ON C.MATERIAL = B.MATERIAL
Left join A ON C.MATERIAL = A.MATERIAL
Left join T ON C.MATERIAL = T.MATERIAL
Left join G ON C.MATERIAL = G.MATERIAL
Left join V ON C.MATERIAL = V.MATERIAL
Left join L ON C.MATERIAL = L.MATERIAL
Left join O ON C.MATERIAL = O.MATERIAL
Left join Vs ON C.MATERIAL = Vs.MATERIAL
Left join MG ON C.MATERIAL = MG.MATERIAL
Left join VOL ON C.MATERIAL = VOL.MATERIAL
Where A.MATERIAL Is not null
  and V.Vehiculo is not null
  and G.Geometria = 'CURVA'
  and A.MATERIAL IN :zfer_list
"""


def obtener_masa_zfer(zfers: List[str]) -> Dict[str, float]:
    """
    Consulta la base de datos SAP ZFER para obtener Masa_Real por material.

    Args:
        zfers: Lista de códigos ZFER de las piezas del cargue.

    Returns:
        Diccionario {zfer: masa_real}. ZFERs no encontrados tendrán masa 0.0.
    """
    resultado: Dict[str, float] = {z: 0.0 for z in zfers}

    if not zfers:
        return resultado

    # Limpiar y deduplicar
    zfers_limpios = list({str(z).strip() for z in zfers if z and str(z).strip()})
    if not zfers_limpios:
        return resultado

    try:
        cfg = db_configs.zfer
        engine = create_engine(cfg.connection_string, connect_args={"timeout": 30})

        with engine.connect() as conn:
            # SQLAlchemy no soporta IN con lista directamente en text(); usamos formato expandido
            placeholders = ", ".join(f"'{z}'" for z in zfers_limpios)
            query_final = _ZFER_QUERY.replace("IN :zfer_list", f"IN ({placeholders})")
            df = pd.read_sql(text(query_final), conn)

        for _, row in df.iterrows():
            material = str(row.get("MATERIAL", "")).strip()
            masa     = float(row.get("Masa_Real", 0.0) or 0.0)
            if material:
                resultado[material] = masa

        print(f"✅  Masas ZFER obtenidas: {len([v for v in resultado.values() if v > 0])}/{len(zfers_limpios)} con valor > 0")

    except Exception as e:
        print(f"⚠️  Error consultando masas ZFER: {e}")

    return resultado


def registrar_cargue(
    carro_id: int,
    id_cargue: int,
    horno: str,
    id_operario: str,
    piezas: List[Dict],
) -> Dict:
    """
    Registra un cargue directamente en la base de datos SQL Server (dbo.SF_Cargue_SAP_Hornos).

    Cada pieza en `piezas` debe tener:
        - orden      : str   — número de orden de producción
        - posicion   : str   — letra de posición dentro del cargue
        - zfer       : str   — código de material SAP
        - molde_curvado : str — nombre del molde curvado
        - set_area   : float — área del set
        - repeticion : int   — número de repetición del molde ingresado por el operario

    Returns:
        {
            status, cargue_unico, filas_escritas, masa_total,
            masas_por_zfer: {zfer: masa}
        }
    """
    fecha_ahora = get_colombia_now()
    # Resolver el nombre largo del horno
    horno_largo = str(MAPEO_REVERSO_HORNOS.get(horno, horno))
    cargue_unico = f"COD-{fecha_ahora.strftime('%Y%m%d%H%M%S')}-{horno_largo}-{id_operario}"

    # Obtener masas desde SAP
    zfers_unicos = list({p.get("zfer", "") for p in piezas if p.get("zfer", "")})
    masas_por_zfer = obtener_masa_zfer(zfers_unicos)

    masa_total = round(sum(masas_por_zfer.get(p.get("zfer", ""), 0.0) for p in piezas), 4)

    filas_a_insertar = []
    fecha_str = fecha_ahora.strftime("%Y-%m-%d %H:%M:%S")

    for pieza in piezas:
        zfer = str(pieza.get("zfer", "")).strip()
        masa_p = round(masas_por_zfer.get(zfer, 0.0), 4)
        
        filas_a_insertar.append((
            str(pieza.get("orden", "")),
            str(id_operario),
            0, # Cargado_SAP
            fecha_str, # Fecha_cargue_PowerAPP
            None, # Fecha_Cargue_SAP
            "", # Razon
            800, # Operacion
            str(pieza.get("posicion", "")),
            horno_largo,
            str(pieza.get("molde_curvado", "")),
            int(pieza.get("repeticion", 1)),
            f"Cargue {id_cargue}", # Tipo_Cargue
            cargue_unico,
            masa_p,
            masa_total,
            float(pieza.get("set_area", 0.0))
        ))

    insert_query = """
    INSERT INTO dbo.SF_Cargue_SAP_Hornos (
        Orden, Id_operario, Cargado_SAP, Fecha_cargue_PowerAPP, Fecha_Cargue_SAP, 
        Razon, Operacion, Posicion, Horno, Molde, Repeticion, Tipo_Cargue, 
        Cargue_Unico, Masa, Masa_total, Set_area
    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """

    try:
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

        with pyodbc.connect(conn_str) as conn:
            cursor = conn.cursor()
            cursor.executemany(insert_query, filas_a_insertar)
            conn.commit()
            
        print(f"✅  dbo.SF_Cargue_SAP_Hornos: {len(filas_a_insertar)} filas insertadas (Cargue_Unico={cargue_unico})")

        # Guardar en caché de de-duplicación para ocultar del dashboard
        ordenes_guardadas = [fila[0] for fila in filas_a_insertar]
        agregar_ordenes_pendientes(ordenes_guardadas, cargue_unico)
        
    except Exception as e:
        print(f"❌  Error insertando en SQL Server: {e}")
        raise RuntimeError(f"No se pudo guardar el registro en la base de datos: {e}")

    return {
        "status":         "ok",
        "cargue_unico":   cargue_unico,
        "filas_escritas": len(filas_a_insertar),
        "masa_total":     masa_total,
        "masas_por_zfer": masas_por_zfer,
    }


def get_cargues_turno_actual() -> List[Dict]:
    """
    Identifica el turno activo, consulta a SQL Server (SF_Cargue_SAP_Hornos)
    los registros de ese turno agrupados por Cargue_Unico, y retorna
    su estado de subida a SAP para el panel lateral de historial.
    """
    ahora = get_colombia_now()
    turnos_dia = get_current_shifts(ahora)
    turno_activo = None
    
    for t in turnos_dia:
        if t["inicio"] <= ahora < t["fin"]:
            turno_activo = t
            break
            
    if not turno_activo:
        return []

    inicio_str = turno_activo["inicio"].strftime('%Y-%m-%d %H:%M:%S')
    fin_str = turno_activo["fin"].strftime('%Y-%m-%d %H:%M:%S')

    query = f"""
        SELECT 
            Cargue_Unico, 
            MAX(Horno) as Horno, 
            MAX(Tipo_Cargue) as Tipo_Cargue,
            MAX(Id_operario) as Operario,
            COUNT(*) as Total_Piezas,
            STRING_AGG(CAST(Orden AS VARCHAR(50)), ', ') as Ordenes_Lista,
            MAX(CAST(ISNULL(Cargado_SAP, 0) as INT)) as SAP_Enviado,
            MAX(Fecha_Cargue_SAP) as FechaSAP,
            MAX(Fecha_cargue_PowerAPP) as FechaRegistro
        FROM dbo.SF_Cargue_SAP_Hornos
        WHERE Fecha_cargue_PowerAPP >= '{inicio_str}' AND Fecha_cargue_PowerAPP < '{fin_str}'
        AND Cargue_Unico IS NOT NULL AND Cargue_Unico <> ''
        GROUP BY Cargue_Unico
        ORDER BY MAX(Fecha_cargue_PowerAPP) DESC
    """
    
    resultados = []
    try:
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
        
        with pyodbc.connect(conn_str) as conn:
            df = pd.read_sql(query, conn)
            
        # Cargar nombres de operarios para mostrar nombre en lugar de ID
        from backend.services.smart_buffer_service import cargar_operarios
        operarios_map = cargar_operarios()
        
        for _, row in df.iterrows():
            f_sap = row.get("FechaSAP")
            f_reg = row.get("FechaRegistro")
            
            f_sap_str = f_sap.strftime('%H:%M') if pd.notnull(f_sap) else None
            f_reg_str = f_reg.strftime('%H:%M') if pd.notnull(f_reg) else None
            
            op_id = str(row["Operario"] or "").strip()
            op_nombre = operarios_map.get(op_id, op_id)  # Fallback al ID si no hay nombre
            
            ordenes_raw = str(row.get("Ordenes_Lista") or "")
            ordenes_lista = [o.strip() for o in ordenes_raw.split(",") if o.strip()]
            
            resultados.append({
                "cargue_unico": str(row["Cargue_Unico"]),
                "horno": str(row["Horno"] or ""),
                "tipo_cargue": str(row["Tipo_Cargue"] or ""),
                "operario_id": op_id,
                "operario_nombre": op_nombre,
                "piezas": int(row["Total_Piezas"]),
                "ordenes": ordenes_lista,
                "sap_enviado": bool(row["SAP_Enviado"] == 1),
                "fecha_sap": f_sap_str,
                "fecha_registro": f_reg_str
            })
            
    except Exception as e:
        print(f"Error cargando el historial del turno actual: {e}")
        
    return resultados
