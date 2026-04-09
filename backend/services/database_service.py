# -*- coding: utf-8 -*-
"""
Database Service - Integración con SQL Server
==============================================
Servicio para consultas a múltiples bases de datos SQL Server existentes:
- Ciclos térmicos (datosplanta)
- Curvatura y bomba (productivity)
- Análisis GASP
- SmartFactory - Gaps internos

Integra las queries existentes del usuario y proporciona una interfaz limpia.
"""

import pandas as pd
from sqlalchemy import create_engine, text, URL
from typing import Optional, List, Dict
from datetime import datetime, timedelta
from contextlib import contextmanager

from backend.config import db_configs, SQLServerConfig
from backend.utils.logger import database_logger


class DatabaseService:
    """Servicio para consultas a bases de datos SQL Server"""
    
    def __init__(self):
        self.logger = database_logger
        self._engines = {}
    
    def _get_engine(self, config: SQLServerConfig):
        """Obtiene o crea engine de SQLAlchemy con pooling"""
        config_key = f"{config.SERVER}_{config.DB}"
        
        if config_key not in self._engines:
            connection_url = config.connection_string
            
            self._engines[config_key] = create_engine(
                connection_url,
                pool_size=5,
                max_overflow=10,
                pool_pre_ping=True,  # Verificar conexión antes de usar
                connect_args={
                    "timeout": 30,
                    "autocommit": True
                }
            )
            self.logger.info(f"Engine creado para {config.DB} en {config.SERVER}")
        
        return self._engines[config_key]
    
    @contextmanager
    def _get_connection(self, config: SQLServerConfig):
        """Context manager para conexiones SQL"""
        engine = self._get_engine(config)
        conn = engine.connect()
        try:
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            self.logger.error(f"Error en conexión SQL: {e}")
            raise
        finally:
            conn.close()
    
    def execute_query(
        self, 
        query: str, 
        config: SQLServerConfig,
        params: Optional[Dict] = None
    ) -> pd.DataFrame:
        """
        Ejecuta query y retorna DataFrame
        
        Args:
            query: SQL query
            config: Configuración de BD
            params: Parámetros para query parametrizada
        
        Returns:
            DataFrame con resultados
        """
        try:
            engine = self._get_engine(config)
            df = pd.read_sql(query, engine, params=params)
            self.logger.info(
                f"Query ejecutado en {config.DB}: {len(df)} filas obtenidas"
            )
            return df
        except Exception as e:
            self.logger.error(f"Error ejecutando query en {config.DB}: {e}")
            raise
    
    def execute_non_query(
        self,
        query: str,
        config: SQLServerConfig,
        params: Optional[Dict] = None
    ) -> int:
        """
        Ejecuta query de modificación (INSERT, UPDATE, DELETE) y retorna filas afectadas
        """
        try:
            with self._get_connection(config) as conn:
                result = conn.execute(text(query), parameters=params) if params else conn.execute(text(query))
                self.logger.info(f"Modificación ejecutada en {config.DB}: {result.rowcount} filas afectadas")
                return result.rowcount
        except Exception as e:
            self.logger.error(f"Error ejecutando modificación en {config.DB}: {e}")
            raise
    
    # ========== CICLOS TÉRMICOS ==========
    
    def get_thermal_cycles(
        self,
        horno: str,
        start_time: str,
        end_time: str
    ) -> pd.DataFrame:
        """
        Obtiene datos de ciclos térmicos para un horno específico
        
        Args:
            horno: Código del horno (ej: '01-HCV001')
            start_time: Inicio (formato: 'YYYY-MM-DD HH:MM:SS')
            end_time: Fin
        
        Returns:
            DataFrame con columnas: tabla, TIEMPO, DATO
        """
        query = self._build_thermal_query(horno, start_time, end_time)
        
        if not query:
            raise ValueError(f"Horno no soportado: {horno}")
        
        df = self.execute_query(query, db_configs.planta)
        
        # Preprocesamiento: reemplazar 0 con NaN e interpolar
        df = df.replace(0, pd.NA)
        numeric_cols = df.select_dtypes(include=['number']).columns
        df[numeric_cols] = df[numeric_cols].interpolate(method='linear')
        
        return df
    
    def _build_thermal_query(
        self, 
        horno: str, 
        start_time: str, 
        end_time: str
    ) -> Optional[str]:
        """
        Construye query de ciclos térmicos según el horno
        (Basado en queries_tab del usuario)
        """
        
        if horno == '01-HCV001':
            return f""" WITH A AS(
            SELECT 'Curvado_TemperaturaControl' AS tabla, * FROM H1_Temp_control_Curvado
            UNION ALL SELECT 'Curvado_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_Curvado
            UNION ALL SELECT 'E1_TemperaturaControl' AS tabla, * FROM H1_Temp_control_E1
            UNION ALL SELECT 'E1_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_E1
            UNION ALL SELECT 'E2_TemperaturaControl' AS tabla, * FROM H1_Temp_control_E2
            UNION ALL SELECT 'E2_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_E2
            UNION ALL SELECT 'E3_TemperaturaControl' AS tabla, * FROM H1_Temp_control_E3
            UNION ALL SELECT 'E3_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_E3
            UNION ALL SELECT 'E4_TemperaturaControl' AS tabla, * FROM H1_Temp_control_E4
            UNION ALL SELECT 'E4_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_E4
            UNION ALL SELECT 'PC1_TemperaturaControl' AS tabla, * FROM H1_Temp_control_PC1
            UNION ALL SELECT 'PC1_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_PC1
            UNION ALL SELECT 'PC2_TemperaturaControl' AS tabla, * FROM H1_Temp_control_PC2
            UNION ALL SELECT 'PC2_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_PC2
            UNION ALL SELECT 'PC3_TemperaturaControl' AS tabla, * FROM H1_Temp_control_PC3
            UNION ALL SELECT 'PC3_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_PC3
            UNION ALL SELECT 'PC4_TemperaturaControl' AS tabla, * FROM H1_Temp_control_PC4
            UNION ALL SELECT 'PC4_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_PC4
            UNION ALL SELECT 'PC5_TemperaturaControl' AS tabla, * FROM H1_Temp_control_PC5
            UNION ALL SELECT 'PC5_TemperaturaSetpoint' AS tabla, * FROM H1_Temp_setpoint_PC5
            ) SELECT * FROM A WHERE (TIEMPO >= '{start_time}' AND TIEMPO <= '{end_time}')
            """
        
        elif horno == '01-HCV10':
            return f""" WITH A AS(
            SELECT 'Zona1_TemperaturaControl' AS tabla, * FROM Hornos_10_Zona1_TemperaturaControl
            UNION ALL SELECT 'Zona1_TemperaturaSetpoint' AS tabla, * FROM Hornos_10_Zona1_TemperaturaSetpoint
            UNION ALL SELECT 'Zona2_TemperaturaControl' AS tabla, * FROM Hornos_10_Zona2_TemperaturaControl
            UNION ALL SELECT 'Zona2_TemperaturaSetpoint' AS tabla, * FROM Hornos_10_Zona2_TemperaturaSetpoint
            UNION ALL SELECT 'Zona3_TemperaturaControl' AS tabla, * FROM Hornos_10_Zona3_TemperaturaControl
            UNION ALL SELECT 'Zona3_TemperaturaSetpoint' AS tabla, * FROM Hornos_10_Zona3_TemperaturaSetpoint
            ) SELECT * FROM A WHERE (TIEMPO >= '{start_time}' AND TIEMPO <= '{end_time}')
            """
        
        elif horno == '01-HCV002':
            return f""" WITH A AS(
            SELECT 'Curvado_TemperaturaControl' AS tabla, * FROM Hornos_2_Curvado_TemperaturaControl
            UNION ALL SELECT 'Curvado_TemperaturaSetpoint' AS tabla, * FROM Hornos_2_Curvado_TemperaturaSetpoint
            UNION ALL SELECT 'E1_TemperaturaControl' AS tabla, * FROM Hornos_2_E1_TemperaturaControl
            UNION ALL SELECT 'E1_TemperaturaSetpoint' AS tabla, * FROM Hornos_2_E1_TemperaturaSetpoint
            UNION ALL SELECT 'E2_TemperaturaControl' AS tabla, * FROM Hornos_2_E2_TemperaturaControl
            UNION ALL SELECT 'E2_TemperaturaSetpoint' AS tabla, * FROM Hornos_2_E2_TemperaturaSetpoint
            UNION ALL SELECT 'E3_TemperaturaControl' AS tabla, * FROM Hornos_2_E3_TemperaturaControl
            UNION ALL SELECT 'E3_TemperaturaSetpoint' AS tabla, * FROM Hornos_2_E3_TemperaturaSetpoint
            UNION ALL SELECT 'E4_TemperaturaControl' AS tabla, * FROM Hornos_2_E4_TemperaturaControl
            UNION ALL SELECT 'PC1_TemperaturaControl' AS tabla, * FROM Hornos_2_PC1_TemperaturaControl
            UNION ALL SELECT 'PC1_TemperaturaSetpoint' AS tabla, * FROM Hornos_2_PC1_TemperaturaSetpoint
            UNION ALL SELECT 'PC2_TemperaturaControl' AS tabla, * FROM Hornos_2_PC2_TemperaturaControl
            UNION ALL SELECT 'PC2_TemperaturaSetpoint' AS tabla, * FROM Hornos_2_PC2_TemperaturaSetpoint
            UNION ALL SELECT 'PC3_TemperaturaControl' AS tabla, * FROM Hornos_2_PC3_TemperaturaControl
            UNION ALL SELECT 'PC3_TemperaturaSetpoint' AS tabla, * FROM Hornos_2_PC3_TemperaturaSetpoint
            ) SELECT * FROM A WHERE (TIEMPO >= '{start_time}' AND TIEMPO <= '{end_time}')
            """
        
        elif horno == '01-HCS01':
            return f""" WITH A AS(
            SELECT 'FondoDerecho_TemperaturaControl' AS tabla, * FROM Hornos_S1_FondoDerecho_TemperaturaControl
            UNION ALL SELECT 'FondoIzquierdo_TemperaturaControl' AS tabla, * FROM Hornos_S1_FondoIzquierdo_TemperaturaControl
            UNION ALL SELECT 'FrenteDerecho_TemperaturaControl' AS tabla, * FROM Hornos_S1_FrenteDerecho_TemperaturaControl
            UNION ALL SELECT 'FrenteIzquierdo_TemperaturaControl' AS tabla, * FROM Hornos_S1_FrenteIzquierdo_TemperaturaControl
            UNION ALL SELECT 'TechoCentro_TemperaturaControl' AS tabla, * FROM Hornos_S1_TechoCentro_TemperaturaControl
            UNION ALL SELECT 'TechoCentro_TemperaturaSetpoint' AS tabla, * FROM Hornos_S1_TechoCentro_TemperaturaSetpoint
            UNION ALL SELECT 'TechoFondo_TemperaturaControl' AS tabla, * FROM Hornos_S1_TechoFondo_TemperaturaControl
            UNION ALL SELECT 'TechoFondo_TemperaturaSetpoint' AS tabla, * FROM Hornos_S1_TechoFondo_TemperaturaSetpoint
            UNION ALL SELECT 'TechoFrente_TemperaturaControl' AS tabla, * FROM Hornos_S1_TechoFrente_TemperaturaControl
            UNION ALL SELECT 'TechoFrente_TemperaturaSetpoint' AS tabla, * FROM Hornos_S1_TechoFrente_TemperaturaSetpoint
            ) SELECT * FROM A WHERE (TIEMPO >= '{start_time}' AND TIEMPO <= '{end_time}')
            """
        
        elif horno == '01-HCS02':
            return f""" WITH A AS(
            SELECT 'Zona1_TemperaturaControl' AS tabla, * FROM Hornos_S2_Zona1_TemperaturaControl
            UNION ALL SELECT 'Zona1_TemperaturaSetpoint' AS tabla, * FROM Hornos_S2_Zona1_TemperaturaSetpoint
            UNION ALL SELECT 'Zona2_TemperaturaControl' AS tabla, * FROM Hornos_S2_Zona2_TemperaturaControl
            UNION ALL SELECT 'Zona2_TemperaturaSetpoint' AS tabla, * FROM Hornos_S2_Zona2_TemperaturaSetpoint
            ) SELECT * FROM A WHERE (TIEMPO >= '{start_time}' AND TIEMPO <= '{end_time}')
            """
        
        elif horno == '01-HCS03':
            return f""" WITH A AS(
            SELECT 'Zona1_TemperaturaControl' AS tabla, * FROM Hornos_S3_Zona1_TemperaturaControl
            UNION ALL SELECT 'Zona1_TemperaturaSetpoint' AS tabla, * FROM Hornos_S3_Zona1_TemperaturaSetpoint
            UNION ALL SELECT 'Zona2_TemperaturaControl' AS tabla, * FROM Hornos_S3_Zona2_TemperaturaControl
            UNION ALL SELECT 'Zona2_TemperaturaSetpoint' AS tabla, * FROM Hornos_S3_Zona2_TemperaturaSetpoint
            ) SELECT * FROM A WHERE (TIEMPO >= '{start_time}' AND TIEMPO <= '{end_time}')
            """
        
        elif horno == '01-HCV09':
            return f""" WITH A AS(
            SELECT 'Curvado_TemperaturaControl' AS tabla, * FROM Hornos_9_Curvado_TemperaturaControl
            UNION ALL SELECT 'Curvado_TemperaturaSetpoint' AS tabla, * FROM Hornos_9_Curvado_TemperaturaSetpoint
            UNION ALL SELECT 'E1_TemperaturaControl' AS tabla, * FROM Hornos_9_E1_TemperaturaControl
            UNION ALL SELECT 'E1_TemperaturaSetpoint' AS tabla, * FROM Hornos_9_E1_TemperaturaSetpoint
            UNION ALL SELECT 'E2_TemperaturaControl' AS tabla, * FROM Hornos_9_E2_TemperaturaControl
            UNION ALL SELECT 'E2_TemperaturaSetpoint' AS tabla, * FROM Hornos_9_E2_TemperaturaSetpoint
            UNION ALL SELECT 'E3_TemperaturaControl' AS tabla, * FROM Hornos_9_E3_TemperaturaControl
            UNION ALL SELECT 'E3_TemperaturaSetpoint' AS tabla, * FROM Hornos_9_E3_TemperaturaSetpoint
            UNION ALL SELECT 'PC1_TemperaturaControl' AS tabla, * FROM Hornos_9_PC1_TemperaturaControl
            UNION ALL SELECT 'PC1_TemperaturaSetpoint' AS tabla, * FROM Hornos_9_PC1_TemperaturaSetpoint
            UNION ALL SELECT 'PC2_TemperaturaControl' AS tabla, * FROM Hornos_9_PC2_TemperaturaControl
            UNION ALL SELECT 'PC2_TemperaturaSetpoint' AS tabla, * FROM Hornos_9_PC2_TemperaturaSetpoint
            ) SELECT * FROM A WHERE (TIEMPO >= '{start_time}' AND TIEMPO <= '{end_time}')
            """
        
        return None
    
    def get_signals_for_horno(self, horno: str) -> List[str]:
        """
        Retorna la lista de señales (tablas) disponibles para un horno,
        basándose en el mapeo hardcodeado del SQL. Respuesta instantánea sin query a BD.
        
        Args:
            horno: Código del horno (ej: '01-HCV001')
            
        Returns:
            Lista de nombres de señales disponibles para el horno
        """
        HORNO_SIGNALS = {
            '01-HCV001': [
                'Curvado_TemperaturaControl', 'Curvado_TemperaturaSetpoint',
                'E1_TemperaturaControl', 'E1_TemperaturaSetpoint',
                'E2_TemperaturaControl', 'E2_TemperaturaSetpoint',
                'E3_TemperaturaControl', 'E3_TemperaturaSetpoint',
                'E4_TemperaturaControl', 'E4_TemperaturaSetpoint',
                'PC1_TemperaturaControl', 'PC1_TemperaturaSetpoint',
                'PC2_TemperaturaControl', 'PC2_TemperaturaSetpoint',
                'PC3_TemperaturaControl', 'PC3_TemperaturaSetpoint',
                'PC4_TemperaturaControl', 'PC4_TemperaturaSetpoint',
                'PC5_TemperaturaControl', 'PC5_TemperaturaSetpoint',
            ],
            '01-HCV002': [
                'Curvado_TemperaturaControl', 'Curvado_TemperaturaSetpoint',
                'E1_TemperaturaControl', 'E1_TemperaturaSetpoint',
                'E2_TemperaturaControl', 'E2_TemperaturaSetpoint',
                'E3_TemperaturaControl', 'E3_TemperaturaSetpoint',
                'E4_TemperaturaControl',
                'PC1_TemperaturaControl', 'PC1_TemperaturaSetpoint',
                'PC2_TemperaturaControl', 'PC2_TemperaturaSetpoint',
                'PC3_TemperaturaControl', 'PC3_TemperaturaSetpoint',
            ],
            '01-HCV10': [
                'Zona1_TemperaturaControl', 'Zona1_TemperaturaSetpoint',
                'Zona2_TemperaturaControl', 'Zona2_TemperaturaSetpoint',
                'Zona3_TemperaturaControl', 'Zona3_TemperaturaSetpoint',
            ],
            '01-HCS01': [
                'FondoDerecho_TemperaturaControl',
                'FondoIzquierdo_TemperaturaControl',
                'FrenteDerecho_TemperaturaControl',
                'FrenteIzquierdo_TemperaturaControl',
                'TechoCentro_TemperaturaControl', 'TechoCentro_TemperaturaSetpoint',
                'TechoFondo_TemperaturaControl', 'TechoFondo_TemperaturaSetpoint',
                'TechoFrente_TemperaturaControl', 'TechoFrente_TemperaturaSetpoint',
            ],
            '01-HCS02': [
                'Zona1_TemperaturaControl', 'Zona1_TemperaturaSetpoint',
                'Zona2_TemperaturaControl', 'Zona2_TemperaturaSetpoint',
            ],
            '01-HCS03': [
                'Zona1_TemperaturaControl', 'Zona1_TemperaturaSetpoint',
                'Zona2_TemperaturaControl', 'Zona2_TemperaturaSetpoint',
            ],
            '01-HCV09': [
                'Curvado_TemperaturaControl', 'Curvado_TemperaturaSetpoint',
                'E1_TemperaturaControl', 'E1_TemperaturaSetpoint',
                'E2_TemperaturaControl', 'E2_TemperaturaSetpoint',
                'E3_TemperaturaControl', 'E3_TemperaturaSetpoint',
                'PC1_TemperaturaControl', 'PC1_TemperaturaSetpoint',
                'PC2_TemperaturaControl', 'PC2_TemperaturaSetpoint',
            ],
        }
        return HORNO_SIGNALS.get(horno, [])
    
    # ========== CURVATURA Y BOMBA ==========
    
    def get_curvature_measurements(
        self,
        fecha_inicio: Optional[str] = None,
        fecha_fin: Optional[str] = None,
        op: Optional[str] = None,
        limit: int = 1000
    ) -> pd.DataFrame:
        """
        Obtiene mediciones de curvatura y bomba
        
        Args:
            fecha_inicio: Fecha inicio (opcional)
            fecha_fin: Fecha fin (opcional)
            op: Orden de producción (opcional)
            limit: Límite de registros
        
        Returns:
            DataFrame con mediciones
        """
        query = f"""
        SELECT TOP ({limit})
            ID, FechaRegistro, OP, Pieza, Estado, Autoriza, Defecto, Comentarios,
            A, B, C, D, E, F, G, H, I, J, K, L, M, N, O, P, Q, R, S, T,
            BombaArriba, BombaAbajo, BombaA, BombaBCentral, BombaC, BombaDCentral,
            NumHerramental
        FROM [dbo].[AppLiberacionSalidaHornos_Registro]
        WHERE 1=1
        """
        
        if fecha_inicio:
            query += f" AND FechaRegistro >= '{fecha_inicio}'"
        if fecha_fin:
            query += f" AND FechaRegistro <= '{fecha_fin}'"
        if op:
            query += f" AND OP = '{op}'"
        
        query += " ORDER BY FechaRegistro DESC"
        
        return self.execute_query(query, db_configs.productivity)
    
    # ========== GASP ==========
    
    def get_gasp_values(self, limit: int = 100) -> pd.DataFrame:
        """Obtiene últimos valores de GASP"""
        query = f"""
        SELECT TOP {limit} Date, Orden, Zona_A, Zona_B, Zona_C, Zona_D, 
               Zona_E, Zona_F, Zona_G, Zona_H, Zona_Extra
        FROM [dbo].[SF_Esfuerzos_GASP]
        ORDER BY Date DESC
        """
        
        return self.execute_query(query, db_configs.gasp)
    
    # ========== GAPS INTERNOS (SmartFactory) ==========
    
    def get_gaps_data(
        self,
        fecha_inicio: Optional[str] = None,
        limit: int = 1000
    ) -> pd.DataFrame:
        """Obtiene datos de gaps internos"""
        query = f"""
        SELECT TOP ({limit})
            ID, Date, Orden, ClaveModelo,
            Zona_A, Zona_B, Zona_C, Zona_D, Zona_E, Zona_F, Zona_G, Zona_H,
            Nota, Plano_Curvo, Zona_Extra
        FROM [SmartFactory].[dbo].[SF_Esfuerzos_GASP]
        WHERE 1=1
        """
        
        if fecha_inicio:
            query += f" AND Date >= '{fecha_inicio}'"
        
        query += " ORDER BY Date DESC"
        
        return self.execute_query(query, db_configs.smartfactory)
    
    # ========== ANÁLISIS ESTADÍSTICO ==========
    
    def get_temperature_statistics(
        self,
        horno: str,
        hours_back: int = 24
    ) -> Dict:
        """
        Calcula estadísticas de temperatura recientes
        
        Args:
            horno: Código del horno
            hours_back: Horas hacia atrás
        
        Returns:
            Dict con estadísticas (mean, std, min, max)
        """
        end_time = datetime.now()
        start_time = end_time - timedelta(hours=hours_back)
        
        df = self.get_thermal_cycles(
            horno=horno,
            start_time=start_time.strftime('%Y-%m-%d %H:%M:%S'),
            end_time=end_time.strftime('%Y-%m-%d %H:%M:%S')
        )
        
        # Filtrar solo temperaturas control
        df_control = df[df['tabla'].str.contains('Control', case=False)]
        
        if df_control.empty:
            return {}
        
        return {
            'mean': float(df_control['DATO'].mean()),
            'std': float(df_control['DATO'].std()),
            'min': float(df_control['DATO'].min()),
            'max': float(df_control['DATO'].max()),
            'count': len(df_control)
        }


# Singleton
_db_service: Optional[DatabaseService] = None

def get_database_service() -> DatabaseService:
    """Obtiene instancia singleton del servicio"""
    global _db_service
    if _db_service is None:
        _db_service = DatabaseService()
    return _db_service


if __name__ == "__main__":
    # Test del servicio
    service = get_database_service()
    
    print("=== Test Database Service ===\n")
    
    # Test 1: Ciclos térmicos
    print("1. Obteniendo ciclos térmicos...")
    df_thermal = service.get_thermal_cycles(
        horno='01-HCV001',
        start_time='2024-11-25 00:00:00',
        end_time='2024-11-25 23:59:59'
    )
    print(f"   ✓ {len(df_thermal)} registros obtenidos")
    print(f"   Tablas: {df_thermal['tabla'].unique()[:3]}...")
    
    # Test 2: Curvatura
    print("\n2. Obteniendo mediciones de curvatura...")
    df_curv = service.get_curvature_measurements(limit=10)
    print(f"   ✓ {len(df_curv)} registros obtenidos")
    
    # Test 3: GASP
    print("\n3. Obteniendo valores GASP...")
    df_gasp = service.get_gasp_values(limit=10)
    print(f"   ✓ {len(df_gasp)} registros obtenidos")
    
    # Test 4: Estadísticas
    print("\n4. Calculando estadísticas de temperatura...")
    stats = service.get_temperature_statistics('01-HCV001', hours_back=24)
    print(f"   ✓ Media: {stats.get('mean', 0):.1f}°C")
    print(f"   ✓ Std: {stats.get('std', 0):.1f}°C")
