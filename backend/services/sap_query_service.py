# -*- coding: utf-8 -*-
"""
Sistema de Consulta de Fábrica - Servicio Backend
Created on Wed Apr 23 17:21:04 2025

@author: jcmartinez
"""
import pandas as pd
import warnings
from PIL import Image
import matplotlib.pyplot as plt
from pathlib import Path
import pyodbc
from typing import Tuple, Dict, Any, Optional
from dataclasses import dataclass, field
import io
import base64

from backend.config import db_configs
from backend.utils.logger import system_logger


@dataclass
class SearchResult:
    """Clase para encapsular los resultados de búsqueda"""
    df_main: pd.DataFrame
    df_op_zfer_veh: pd.DataFrame
    df_curv: pd.DataFrame
    df_rch_rpc: pd.DataFrame
    df_bombas_moldes: pd.DataFrame
    df_bom_vidrios: pd.DataFrame
    df_bom_plasticos_vidrios: pd.DataFrame
    df_ultima_pos_planta: pd.DataFrame
    df_archivos_dxf: pd.DataFrame
    df_rutaPlanos: pd.DataFrame
    df_ryr_historico: pd.DataFrame = field(default_factory=pd.DataFrame)
    df_ryr_historico_sin_zfer: pd.DataFrame = field(default_factory=pd.DataFrame)
    figure_base64: Optional[str] = None


class DatabaseConnector:
    """Clase para manejar conexiones a bases de datos"""
    
    def __init__(self):
        """Inicializa las credenciales de las bases de datos"""
        self.credenciales = {
            'SF': {
                'SERVER': db_configs.smartfactory.SERVER,
                'DB': db_configs.smartfactory.DB,
                'USER': db_configs.smartfactory.USER,
                'PASSWORD': db_configs.smartfactory.PASSWORD,
                'DRIVER': db_configs.smartfactory.DRIVER
            },
            'comercial': {
                'SERVER': db_configs.comercial.SERVER,
                'DB': db_configs.comercial.DB,
                'USER': db_configs.comercial.USER,
                'PASSWORD': db_configs.comercial.PASSWORD,
                'DRIVER': db_configs.comercial.DRIVER
            },
            'ZFER': {
                'SERVER': db_configs.zfer.SERVER,
                'DB': db_configs.zfer.DB,
                'USER': db_configs.zfer.USER,
                'PASSWORD': db_configs.zfer.PASSWORD,
                'DRIVER': db_configs.zfer.DRIVER
            },
            'calendario': {
                'SERVER': db_configs.calendario.SERVER,
                'DB': db_configs.calendario.DB,
                'USER': db_configs.calendario.USER,
                'PASSWORD': db_configs.calendario.PASSWORD,
                'DRIVER': db_configs.calendario.DRIVER
            }
        }
    
    def connect_and_query(self, db_type: str, query: str) -> pd.DataFrame:
        """
        Ejecuta una consulta en la base de datos especificada
        
        Args:
            db_type: Tipo de base de datos ('SF', 'comercial', 'ZFER', 'calendario')
            query: Consulta SQL a ejecutar
            
        Returns:
            DataFrame con los resultados o DataFrame vacío si hay error
        """
        if db_type not in self.credenciales:
            system_logger.error(f"Tipo de base de datos no valido: {db_type}")
            return pd.DataFrame()
            
        cred = self.credenciales[db_type]
        
        # Ajustar driver según la plataforma (en Linux/Docker 'SQL Server' no existe)
        driver = cred['DRIVER']
        import platform
        if platform.system() != 'Windows' and driver == 'SQL Server':
            driver = 'ODBC Driver 18 for SQL Server'

        # Construir cadena de conexión
        conn_str = (
            f"Driver={{{driver}}};"
            f"Server={cred['SERVER']};"
            f"Database={cred['DB']};"
            f"UID={cred['USER']};"
            f"PWD={cred['PASSWORD']};"
            "TrustServerCertificate=yes;"
        )
        
        try:
            with pyodbc.connect(conn_str) as conn:
                df = pd.read_sql(query, conn)
            return df
            
        except Exception as e:
            system_logger.error(f"Error en la conexion a {db_type}: {e}")
            return pd.DataFrame()


class FactoryDataManager:
    """Clase principal para gestionar datos de fábrica"""
    
    def __init__(self):
        """Inicializa el gestor de datos"""
        self.db_connector = DatabaseConnector()
        warnings.filterwarnings("ignore")
    
    def get_caracs_op(self, zfer: int, tipo: Optional[str] = 'TR') -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Obtiene características de operación por ZFER
        
        Args:
            zfer: Número ZFER
            tipo: Tipo de operación ('AR' para plásticos, 'TR' para vidrios)
            
        Returns:
            Tupla con DataFrames de BOM y rutas DXF
        """
        query_caracs = f"""
            SELECT MATERIAL, ALTERNATIVA, POSICION, ESPESOR, CLASE, TIPO, CANTIDAD, 
            DIMEN_BRUTA_1, DIMEN_BRUTA_2, DIMEN_BRUTA_3, UNIDAD_DIM_BRUTA, CLAVE_FORMULA,
            TEXTO1, TEXTO2
            FROM [dbo].[ODATA_ZFER_BOM]
            WHERE MATERIAL = {zfer} AND CLASE IS NOT NULL AND CLAVE_FORMULA = '{tipo}'
            ORDER BY ALTERNATIVA, POSICION 
        """
        if tipo is None:
            query_caracs = f"""
                SELECT MATERIAL, ALTERNATIVA, POSICION, ESPESOR, CLASE, TIPO, CANTIDAD, 
                DIMEN_BRUTA_1, DIMEN_BRUTA_2, DIMEN_BRUTA_3, UNIDAD_DIM_BRUTA, CLAVE_FORMULA,
                TEXTO1, TEXTO2
                FROM [dbo].[ODATA_ZFER_BOM]
                WHERE MATERIAL = {zfer} AND CLASE IS NOT NULL
                ORDER BY ALTERNATIVA, POSICION
            """
        
        query_rutas_dxf = f"""
            SELECT MATERIAL, ALTERNATIVA, POSICION, DOCUMENTO, RUTA FROM [dbo].[ODATA_ZFER_RUTAS_DXF]
            WHERE MATERIAL = {zfer}
            ORDER BY ALTERNATIVA, POSICION 
        """
        
        df_bom = self.db_connector.connect_and_query('ZFER', query_caracs)
        df_dxf = self.db_connector.connect_and_query('ZFER', query_rutas_dxf)
        
        return df_bom, df_dxf
    
    def get_bombas_op(self, zfer: int) -> pd.DataFrame:
        """
        Obtiene información de bombas y moldes por ZFER
        
        Args:
            zfer: Número ZFER
            
        Returns:
            DataFrame con información de bombas y moldes
        """
        query_moldes_bombas = f"""
            DECLARE @columns NVARCHAR(MAX);
            DECLARE @sql NVARCHAR(MAX);
            DECLARE @zfer NVARCHAR(100) = '{zfer}';
            
            -- Step 1: Generate the list of distinct ATRIBUTO values
            WITH buffer AS (
                SELECT 
                    Class.MATERIAL AS ZFER,
                    ATNAM AS ATRIBUTO,
                    COALESCE(CAST((CASE WHEN ATFLV = 0 THEN NULL ELSE ATFLV END) AS VARCHAR), ATWRT) AS VALOR_OR_ESPECIFICACION
                FROM [dbo].[ODATA_ZFER_CLASS_001] Class
                INNER JOIN (
                    SELECT MATERIAL FROM ODATA_ZFER_HEAD WHERE STATUS IS NULL
                ) AS HEAD 
                    ON Class.MATERIAL = HEAD.MATERIAL
                WHERE 
                    (ATNAM LIKE '%BOMB%' OR ATNAM LIKE 'Z_TOL%' OR ATNAM LIKE 'Z_VEHICLE_COD%')
                    AND Class.MATERIAL = @zfer
            )
            SELECT @columns = STRING_AGG(QUOTENAME(ATRIBUTO), ',')
            FROM (SELECT DISTINCT ATRIBUTO FROM buffer) AS A;
            
            -- Step 2: Build the dynamic SQL
            SET @sql = N'
            WITH buffer AS (
                SELECT 
                    Class.MATERIAL AS ZFER,
                    ATNAM AS ATRIBUTO,
                    COALESCE(CAST((CASE WHEN ATFLV = 0 THEN NULL ELSE ATFLV END) AS VARCHAR), ATWRT) AS VALOR_OR_ESPECIFICACION
                FROM [dbo].[ODATA_ZFER_CLASS_001] Class
                INNER JOIN (
                    SELECT MATERIAL FROM ODATA_ZFER_HEAD WHERE STATUS IS NULL
                ) AS HEAD 
                    ON Class.MATERIAL = HEAD.MATERIAL
                WHERE 
                    (ATNAM LIKE ''%BOMB%'' OR ATNAM LIKE ''Z_TOL%'' OR ATNAM LIKE ''Z_VEHICLE_COD%'')
                    AND Class.MATERIAL = @zfer
            ),
            herramentales AS (
                SELECT DISTINCT MATERIAL AS ZFER, DENOMINACION_COMPONENTE AS COMPONENTE
                FROM [dbo].[ODATA_ZFER_BOM]
                WHERE POSICION = 9100 OR POSICION = 9000 OR POSICION = 9200
            ),
            final AS (
                SELECT ZFER, ' + @columns + '
                FROM buffer
                PIVOT (
                    MAX(VALOR_OR_ESPECIFICACION)
                    FOR ATRIBUTO IN (' + @columns + ')
                ) AS PivotTable
            ),
            ungroupped AS (
                SELECT 
                    final.ZFER, ' + @columns + ',
                    CASE WHEN COMPONENTE LIKE ''%Galga%'' THEN COMPONENTE ELSE NULL END AS Galga,
                    CASE WHEN COMPONENTE LIKE ''%Molde%'' THEN COMPONENTE ELSE NULL END AS Molde,
                    CASE WHEN COMPONENTE LIKE ''%Plantilla%'' THEN COMPONENTE ELSE NULL END AS Plantilla
                FROM final
                INNER JOIN herramentales ON herramentales.ZFER = final.ZFER
            )
            SELECT 
                ZFER,
                ' + @columns + ',
                MAX(Galga) AS Galga,
                MAX(Molde) AS Molde,
                MAX(Plantilla) AS Plantilla
            FROM ungroupped
            GROUP BY ZFER, ' + @columns + ';
            ';
            
            -- Step 3: Execute the dynamic SQL
            EXEC sp_executesql @sql, N'@zfer NVARCHAR(100)', @zfer = @zfer;
        """
        
        return self.db_connector.connect_and_query('ZFER', query_moldes_bombas)
    
    def get_plano_op(self, zfer: int) -> pd.DataFrame:
        """Obtiene rutas a planos JPG por ZFER"""
        query_planos = f"""
            SELECT MATERIAL, VERSION, DOCUMENTO, PLANO FROM [dbo].[ODATA_ZFER_RUTAS_JPG]
            WHERE MATERIAL = {zfer}
        """
        
        return self.db_connector.connect_and_query('ZFER', query_planos)
    
    def get_ultima_pos(self, orden: int) -> pd.DataFrame:
        """Obtiene última posición registrada en calendario por orden"""
        query_calend = f"""
            SELECT FechaRegistro, Orden, ZFER, CodTipoPieza AS Pieza, AbrvPieza, TipoPieza, Vehiculo, NivelAGP AS LVL,
            Puestodetrabajo AS Puesto, KeyModel, ColorTOC, HorasQuietas AS Horas, Formula, MoldeCurvado,
            CodVehiculo, CantHerramental, TIPO_NOTIFI, Cliente, PedidoSAP, PedidoGenesis, Mercado
            FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
            WHERE Plancurve = 'CURVE' AND Orden = {orden} 
            ORDER BY Puestodetrabajo ASC
        """
        
        return self.db_connector.connect_and_query('calendario', query_calend)
    
    def get_calendar_by_zfer(self, zfer: int) -> pd.DataFrame:
        """Obtiene calendario completo por ZFER"""
        query_calenda = f"""
            SELECT FechaRegistro, Orden, ZFER, CodTipoPieza AS Pieza, AbrvPieza, TipoPieza, Vehiculo, NivelAGP AS LVL,
            Puestodetrabajo AS Puesto, KeyModel, ColorTOC, HorasQuietas AS Horas, Formula, MoldeCurvado,
            CodVehiculo, CantHerramental, TIPO_NOTIFI, Cliente, PedidoSAP, PedidoGenesis, Mercado
            FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT]
            WHERE Plancurve = 'CURVE' AND ZFER = {zfer}
            ORDER BY Puestodetrabajo ASC, Orden ASC
        """
        
        df = self.db_connector.connect_and_query('calendario', query_calenda)
        
        if not df.empty:
            system_logger.info(f'Consulta en calendario por ZFER: {zfer}')
            system_logger.info(f'Registros encontrados: {len(df)}')
        
        return df
    
    def search_by_op(self, orden: int) -> SearchResult:
        """
        Búsqueda completa por número de orden
        
        Args:
            orden: Número de orden de producción
            
        Returns:
            SearchResult con todos los datos relacionados
        """
        query_op = f"""
            SELECT *
            FROM [dbo].[VW_CAMBIOESTADO] 
            WHERE ORDEN = {orden} 
            ORDER BY DATE_NOTIF DESC, HRA_NOTIF DESC
        """
        
        df_main = self.db_connector.connect_and_query('comercial', query_op)
        
        return self._process_search_results(df_main, search_type="OP", search_value=orden)
    
    def search_by_zfer(self, zfer: int) -> SearchResult:
        """
        Búsqueda completa por número ZFER
        
        Args:
            zfer: Número ZFER
            
        Returns:
            SearchResult con todos los datos relacionados
        """
        query_zfer = f"""
            SELECT DATE_NOTIF, HRA_NOTIF, ORDEN, ZFER, TIPO_NOTIF, ANULADO, ORIGEN, PTO_TRABAJO, CLV_MODEL, 
            TXT_MATERIAL, DESC_CLIENTE, HORNO, PartCod, VehCode, AGPLevel, EMPLEADO, DEFECTO, CAUSA, FormulaCod
            FROM [dbo].[VW_CAMBIOESTADO] 
            WHERE ZFER = {zfer} 
            ORDER BY DATE_NOTIF DESC, HRA_NOTIF DESC
        """
        
        df_main = self.db_connector.connect_and_query('comercial', query_zfer)
        
        return self._process_search_results(df_main, search_type="ZFER", search_value=zfer)
    
    def _process_search_results(self, df_main: pd.DataFrame, search_type: str, search_value: int) -> SearchResult:
        """
        Procesa los resultados de búsqueda y obtiene datos relacionados
        
        Args:
            df_main: DataFrame principal con los resultados
            search_type: Tipo de búsqueda ("OP" o "ZFER")
            search_value: Valor buscado
            
        Returns:
            SearchResult con todos los datos procesados
        """
        # Inicializar DataFrames vacíos
        empty_df = pd.DataFrame()
        df_op_zfer_veh = empty_df
        df_curv = empty_df
        df_rch_rpc = empty_df
        df_bombas_moldes = empty_df
        df_bom_vidrios = empty_df
        df_bom_plasticos_vidrios = empty_df
        df_ultima_pos_planta = empty_df
        df_archivos_dxf = empty_df
        df_rutaPlanos = empty_df
        df_ryr_historico = empty_df
        df_ryr_historico_sin_zfer = empty_df
        figure_base64 = None
        
        if df_main.empty:
            system_logger.warning(f"No se encontraron registros para {search_type}: {search_value}")
        else:
            system_logger.info(f"Registros encontrados para {search_type}: {search_value}")
            
            # Extraer información básica
            df_op_zfer_veh = df_main[['ZFER', 'ORDEN', 'TXT_MATERIAL', 'PartCod', 'VehCode', 'AGPLevel']].iloc[0:1]
            df_curv = df_main.loc[df_main['PTO_TRABAJO'] == '06CURVAD'].reset_index(drop=True)
            df_rch_rpc = df_main.loc[
                (df_main['TIPO_NOTIF'] == 'RECHAZO') | 
                (df_main['TIPO_NOTIF'] == 'REPROCESO')
            ].reset_index(drop=True)
            
            if not df_op_zfer_veh.empty:
                var_zfer = df_op_zfer_veh['ZFER'].iloc[0]
                var_orden = df_op_zfer_veh['ORDEN'].iloc[0]
                var_txtMaterial = df_op_zfer_veh['TXT_MATERIAL'].iloc[0]

                # Extraer valores para RYR histórico
                alo_partcod = df_op_zfer_veh['PartCod'].iloc[0]
                alo_zfer = df_op_zfer_veh['ZFER'].iloc[0]
                alo_vehcode = df_op_zfer_veh['VehCode'].iloc[0]
                alo_nivel = df_op_zfer_veh['AGPLevel'].iloc[0]
                alo_txtmat = df_op_zfer_veh['TXT_MATERIAL'].iloc[0]

                # Poner en minúsculas y acortar string
                alo_txtmat = alo_txtmat[7:-2]

                # Queries para RYR histórico
                query_ryr_historico = f"""
                    SELECT ORIGEN, PTO_TRABAJO, TIPO_NOTIF, DEFECTO, COUNT(*) AS QTY FROM [dbo].[VW_CAMBIOESTADO] WHERE
                        TIPO_NOTIF IN ('RECHAZO', 'REPROCESO', 'RETRABAJO', 'RETENIDO') AND
                        ZFER = {alo_zfer}
                    GROUP BY ORIGEN, PTO_TRABAJO, TIPO_NOTIF, DEFECTO ORDER BY PTO_TRABAJO DESC
                """

                query_ryr_historico_sinzfer = f"""
                    SELECT PTO_TRABAJO, TIPO_NOTIF, DEFECTO, COUNT(*) AS QTY FROM [dbo].[VW_CAMBIOESTADO] WHERE
                        YEAR(DATE_NOTIF) = '2025' AND
                        TIPO_NOTIF IN ('RECHAZO', 'REPROCESO', 'RETRABAJO', 'RETENIDO') AND
                        PartCod = '{alo_partcod}' AND VehCode = '{alo_vehcode}'
                        AND AGPLevel = '{alo_nivel}' AND TXT_MATERIAL LIKE '%{alo_txtmat}%'
                    GROUP BY PTO_TRABAJO, TIPO_NOTIF, DEFECTO ORDER BY QTY DESC
                """

                df_ryr_historico = self.db_connector.connect_and_query('comercial', query_ryr_historico)
                df_ryr_historico_sin_zfer = self.db_connector.connect_and_query('comercial', query_ryr_historico_sinzfer)

                # Obtener datos relacionados
                df_bombas_moldes = self.get_bombas_op(var_zfer)
                df_bom_vidrios, df_archivos_dxf = self.get_caracs_op(var_zfer, 'TR')
                df_bom_plasticos_vidrios, _none_ = self.get_caracs_op(var_zfer, None)
                df_ultima_pos_planta = self.get_ultima_pos(var_orden)
                df_rutaPlanos = self.get_plano_op(var_zfer)
                
                # Calcular volumen por fila
                if 'DIMEN_BRUTA_1' in df_bom_vidrios.columns:
                    df_bom_vidrios['VOLUMEN_LITES'] = df_bom_vidrios['DIMEN_BRUTA_1'] * df_bom_vidrios['DIMEN_BRUTA_2'] * df_bom_vidrios['ESPESOR']
                    total_volumen = df_bom_vidrios['VOLUMEN_LITES'].sum()
                    system_logger.info(f"Volumen total: {total_volumen}")
                    system_logger.info(f"Masa total: {round((total_volumen / (10**9)) * 2500, 2)} kg")
                
                # Generar plano
                figure_base64 = self._generate_drawing(df_rutaPlanos, var_orden, var_txtMaterial, var_zfer)

        return SearchResult(
            df_main=df_main,
            df_op_zfer_veh=df_op_zfer_veh,
            df_curv=df_curv,
            df_rch_rpc=df_rch_rpc,
            df_bombas_moldes=df_bombas_moldes,
            df_bom_vidrios=df_bom_vidrios,
            df_bom_plasticos_vidrios=df_bom_plasticos_vidrios,
            df_ultima_pos_planta=df_ultima_pos_planta,
            df_archivos_dxf=df_archivos_dxf,
            df_rutaPlanos=df_rutaPlanos,
            df_ryr_historico=df_ryr_historico,
            df_ryr_historico_sin_zfer=df_ryr_historico_sin_zfer,
            figure_base64=figure_base64
        )
    
    def _generate_drawing(self, df_rutaPlanos: pd.DataFrame, orden: int,
                         txt_material: str, zfer: int) -> Optional[str]:
        """Genera el plano técnico y lo convierte a base64"""
        if not df_rutaPlanos.empty:
            raw_path = df_rutaPlanos['PLANO'].iloc[0]
            if not raw_path.startswith("\\\\"):
                raw_path = "\\" + raw_path
            plano_path = Path(raw_path)

            system_logger.info(f"Ruta del plano: {plano_path}")

            if plano_path.exists():
                try:
                    img = Image.open(plano_path)
                    fig, ax = plt.subplots(figsize=(12, 8))
                    ax.imshow(img)
                    ax.set_title(f"OP:{orden} - {txt_material} - ZFER:{zfer}", fontsize=14, pad=20)
                    ax.axis('off')
                    plt.tight_layout()
                    
                    # Convertir a base64
                    buf = io.BytesIO()
                    fig.savefig(buf, format='png', dpi=100, bbox_inches='tight')
                    buf.seek(0)
                    img_base64 = base64.b64encode(buf.read()).decode('utf-8')
                    plt.close(fig)
                    
                    system_logger.info("Plano convertido a base64 correctamente")
                    return img_base64
                except Exception as e:
                    system_logger.error(f"Error al procesar el plano: {e}")
                    return None
            else:
                system_logger.warning("Archivo de imagen no encontrado en la ruta especificada")
                return None
        return None


class FactorySearchApp:
    """Aplicación principal para búsquedas en fábrica"""
    
    def __init__(self):
        """Inicializa la aplicación"""
        self.data_manager = FactoryDataManager()
        system_logger.info("Sistema de Consulta de Fábrica - Inicializado")
    
    def search(self, value: int, search_type: str = "auto") -> SearchResult:
        """
        Realiza búsqueda por OP o ZFER
        
        Args:
            value: Valor a buscar (OP o ZFER)
            search_type: Tipo de búsqueda ("op", "zfer", "auto")
            
        Returns:
            SearchResult con los datos encontrados
        """
        search_type = search_type.lower()
        
        if search_type == "auto":
            # Determinar automáticamente el tipo basado en el valor
            # Generalmente los ZFER son más largos que las OP
            search_type = "zfer" if len(str(value)) >= 9 else "op"
        
        system_logger.info(f"Iniciando búsqueda por {search_type.upper()}: {value}")
        
        if search_type == "op":
            return self.data_manager.search_by_op(value)
        elif search_type == "zfer":
            return self.data_manager.search_by_zfer(value)
        else:
            raise ValueError("search_type debe ser 'op', 'zfer' o 'auto'")
    
    def get_calendar_summary(self, zfer: int) -> pd.DataFrame:
        """Obtiene resumen del calendario por ZFER"""
        return self.data_manager.get_calendar_by_zfer(zfer)


from backend.utils.json_utils import df_to_json_ready_dict

def get_search_results_dict(resultado: SearchResult) -> Dict[str, Any]:
    """
    Retorna un diccionario con los DataFrames de resultados de búsqueda
    convertidos a formato JSON serializable

    Args:
        resultado: SearchResult con los datos

    Returns:
        dict: Diccionario con nombres descriptivos y DataFrames en JSON
    """
    dfs = {}

    # Función auxiliar para convertir DataFrame a dict
    def df_to_dict(df: pd.DataFrame) -> list:
        return df_to_json_ready_dict(df)

    # DataFrame principal
    if not resultado.df_main.empty:
        dfs['Datos Principales'] = df_to_dict(resultado.df_main)

    # Información OP/ZFER/Vehículo
    if not resultado.df_op_zfer_veh.empty:
        dfs['Info OP/ZFER/Vehículo'] = df_to_dict(resultado.df_op_zfer_veh)

    # Datos de curvado
    if not resultado.df_curv.empty:
        dfs['Datos de Curvado'] = df_to_dict(resultado.df_curv)

    # Rechazos y reprocesos
    if not resultado.df_rch_rpc.empty:
        dfs['Rechazos/Reprocesos'] = df_to_dict(resultado.df_rch_rpc)

    # Bombas y moldes
    if not resultado.df_bombas_moldes.empty:
        dfs['Bombas y Moldes'] = df_to_dict(resultado.df_bombas_moldes)

    # BOM Vidrios
    if not resultado.df_bom_vidrios.empty:
        dfs['BOM Vidrios'] = df_to_dict(resultado.df_bom_vidrios)

    # BOM formula completa
    if not resultado.df_bom_plasticos_vidrios.empty:
        dfs['BOM Plásticos/Vidrios'] = df_to_dict(resultado.df_bom_plasticos_vidrios)

    # Archivos DXF
    if not resultado.df_archivos_dxf.empty:
        dfs['Archivos DXF'] = df_to_dict(resultado.df_archivos_dxf)

    # Última posición en planta
    if not resultado.df_ultima_pos_planta.empty:
        dfs['Última Posición Planta'] = df_to_dict(resultado.df_ultima_pos_planta)

    # Rutas de planos
    if not resultado.df_rutaPlanos.empty:
        dfs['Rutas de Planos'] = df_to_dict(resultado.df_rutaPlanos)

    # RYR Histórico
    if not resultado.df_ryr_historico.empty:
        dfs['RYR Histórico'] = df_to_dict(resultado.df_ryr_historico)

    # RYR Histórico sin ZFER
    if not resultado.df_ryr_historico_sin_zfer.empty:
        dfs['RYR Histórico sin ZFER'] = df_to_dict(resultado.df_ryr_historico_sin_zfer)

    return dfs


# Singleton instance
_factory_app: Optional[FactorySearchApp] = None


def get_factory_app() -> FactorySearchApp:
    """Obtiene la instancia singleton de FactorySearchApp"""
    global _factory_app
    if _factory_app is None:
        _factory_app = FactorySearchApp()
    return _factory_app
