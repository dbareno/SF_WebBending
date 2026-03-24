import numpy as np
import pandas as pd
from datetime import date, timedelta
import logging
from typing import List, Optional, Dict, Any
from backend.services.database_service import get_database_service
from backend.config import db_configs

logger = logging.getLogger(__name__)

class ProductionService:
    def __init__(self):
        self.db = get_database_service()
        self.config = db_configs.comercial
        self.TIPOS_RECH_REPRO = {"ANALISIS", "APROVADO", "RECHAZO", "REPROCESO", "RETRABAJO"}
        self.PTO_EXCLUIDOS = {"01CORTE", "02CNC", "03SERIG", "04SER_VT", "05EMPAL"}
        self.MODELOS = ("ENTH", "ENTHAL")

    def get_production_dashboard(self, start_date: str, end_date: str, cv_rep_filters: Optional[List[str]] = None) -> Dict[str, Any]:
        """
        Calcula y devuelve métricas de producción para el dashboard.
        
        Args:
            start_date: Fecha de inicio (YYYY-MM-DD o ISO)
            end_date: Fecha fin
            cv_rep_filters: Lista de clasificaciones permitidas, e.g. ["Regular", "Reprocesos"]. 
                            Si es None o vacía, asume todos.
        """
        logger.info(f"Generando Production Dashboard: {start_date} -> {end_date} | Filtros: {cv_rep_filters}")
        
        if not cv_rep_filters:
            cv_rep_filters = ["Regular", "Reprocesos", "Duplicados"]

        # Parsear fechas para query
        start_dt = pd.to_datetime(start_date)
        end_dt = pd.to_datetime(end_date)
        
        start_str = start_dt.strftime('%Y%m%d')
        end_str = end_dt.strftime('%Y%m%d %H:%M:%S')
        
        modelos_sql = "', '".join(self.MODELOS)
        
        # ── 1. Cargar Vista Principal (TIPO_NOTIF = APROBADO, 06CURVAD) ──
        query_vista = f"""
            SELECT DISTINCT
                 [NOTIFICACION], [CONTADOR], [HRA_NOTIF], [DATE_NOTIF],
                 [CENTRO], [CTD_BUENA], [RECHAZO], [ORDEN], [TIPO_NOTIF],
                 [CLV_MODEL], [LOTE_CORTE], [TXT_MATERIAL], [PTO_TRABAJO],
                 [EMPLEADO], [AREA_SET], [ANULADO], [COD_DEFECTO], [DEFECTO],
                 [CAUSA], [MERCADO], [DESC_CLIENTE], [ID_CLIENTE], [PEDIDO],
                 [ZFER], [ID_OPERARIO], [OPERARIO], [TIPO_RECHAZO], [ID_EMPLEADO],
                 [ORIGEN], [HORNO], [AGPLevel], [PartCod], [PartName]
            FROM [dbo].[VW_CAMBIOESTADO] WITH (NOLOCK)
            WHERE
                TIPO_NOTIF = 'APROBADO'
                AND PTO_TRABAJO = '06CURVAD'
                AND CLV_MODEL IN ('{modelos_sql}')
                AND (ORDEN LIKE '1%' OR ORDEN LIKE '5%')
                AND DATE_NOTIF >= '{start_str}' 
                AND DATE_NOTIF <= '{end_str}'
        """
        df_vista = self.db.execute_query(query_vista, self.config)
        
        if df_vista.empty:
            return self._empty_response()
            
        # ── 2. Cargar Support Tables para clasificar duplicados/reprocesos ──
        ordenes_unicas = df_vista['ORDEN'].astype(str).unique().tolist()
        buffer_date = (start_dt - timedelta(weeks=2)).strftime('%Y%m%d')
        
        df_sup_vw = self._cargar_support_vw(ordenes_unicas, buffer_date)
        df_sup_bi = self._cargar_support_bi(ordenes_unicas)
        df_support = self._combinar_support(df_sup_vw, df_sup_bi)
        
        # ── 3. Preprocesamiento ──
        df_vista['Date'] = pd.to_datetime(df_vista['DATE_NOTIF'].astype(str) + ' ' + df_vista['HRA_NOTIF'].astype(str))
        df_vista['Date_Only'] = df_vista['Date'].dt.date.astype(str)
        df_vista['AREA_SET'] = pd.to_numeric(df_vista['AREA_SET'], errors='coerce').fillna(0)
        
        df_vista = self._asignar_turno(df_vista)
        
        # ── 4. Clasificación CV_REP ──
        df_vista = self._calcular_cv_rep(df_vista, df_support)
        
        # ── 5. Filtrar por CV_REP ──
        df_filtrado = df_vista[df_vista['CV_REP'].isin(cv_rep_filters)].copy()
        
        if df_filtrado.empty:
            return self._empty_response()
            
        # ── 6. Generar Aggregations ──
        totals = {
            'piezas': int(len(df_filtrado)),
            'area_m2': float(df_filtrado['AREA_SET'].sum())
        }
        
        # Agrupar diario
        diario = df_filtrado.groupby('Date_Only').agg(
            piezas=('ORDEN', 'count'),
            area_m2=('AREA_SET', 'sum')
        ).reset_index()
        
        # Agrupar por turno
        turno = df_filtrado.groupby('Turno').agg(
            piezas=('ORDEN', 'count'),
            area_m2=('AREA_SET', 'sum')
        ).reset_index()
        
        # Agrupar por horno
        df_filtrado['HORNO'] = df_filtrado['HORNO'].fillna('Desconocido')
        horno = df_filtrado.groupby('HORNO').agg(
            piezas=('ORDEN', 'count'),
            area_m2=('AREA_SET', 'sum')
        ).reset_index().sort_values('area_m2', ascending=False)
        
        return {
            'success': True,
            'totals': totals,
            'daily': diario.to_dict('records'),
            'turnos': turno.to_dict('records'),
            'hornos': horno.to_dict('records')
        }

    def _empty_response(self) -> Dict[str, Any]:
        return {
            'success': True,
            'totals': {'piezas': 0, 'area_m2': 0},
            'daily': [],
            'turnos': [],
            'hornos': []
        }

    def _asignar_turno(self, df: pd.DataFrame) -> pd.DataFrame:
        """Asigna T1, T2, T3 basado en la hora."""
        hour = df['Date'].dt.hour
        df['Turno'] = np.select(
            [hour >= 21, hour < 5, (hour >= 5) & (hour < 13), (hour >= 13) & (hour < 21)],
            ['T1', 'T1', 'T2', 'T3'],
            default=''
        )
        return df

    def _cargar_support_vw(self, ordenes: List[str], fecha_desde: str) -> pd.DataFrame:
        chunk_size = 1000
        chunks = [ordenes[i:i+chunk_size] for i in range(0, len(ordenes), chunk_size)]
        dfs = []
        for chunk in chunks:
            ordenes_str = "', '".join(str(o) for o in chunk)
            q = f"""
                SELECT DISTINCT ORDEN, DATE_NOTIF, HRA_NOTIF, TIPO_NOTIF, PTO_TRABAJO, CLV_MODEL, DEFECTO
                FROM [dbo].[VW_CAMBIOESTADO] WITH (NOLOCK)
                WHERE ORDEN IN ('{ordenes_str}') AND DATE_NOTIF >= '{fecha_desde}'
                  AND PTO_TRABAJO IN ('01CORTE','02CNC','03SERIG','04SER_VT','05EMPAL','06CURVAD','07RECORT','08PULIDO','14ENSAM','15EMBOL','18INSFIN','16ACV')
            """
            res = self.db.execute_query(q, self.config)
            if not res.empty: dfs.append(res)
        return pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()

    def _cargar_support_bi(self, ordenes: List[str]) -> pd.DataFrame:
        chunk_size = 1000
        chunks = [ordenes[i:i+chunk_size] for i in range(0, len(ordenes), chunk_size)]
        dfs = []
        for chunk in chunks:
            ordenes_str = "', '".join(str(o) for o in chunk)
            q = f"""
                SELECT ORDEN, DATE_NOTIF, HRA_NOTIF, TIPO_NOTIF, PTO_TRABAJO, CLV_MODEL, DEFECTO
                FROM [dbo].[BI_TAB_FIN_TURNO_SAP] WITH (NOLOCK)
                WHERE ORDEN IN ('{ordenes_str}') AND DATE_NOTIF >= '2024-01-01'
            """
            res = self.db.execute_query(q, self.config)
            if not res.empty: dfs.append(res)
        return pd.concat(dfs, ignore_index=True) if dfs else pd.DataFrame()

    def _combinar_support(self, df_vw: pd.DataFrame, df_bi: pd.DataFrame) -> pd.DataFrame:
        cols = ['ORDEN', 'DATE_NOTIF', 'HRA_NOTIF', 'TIPO_NOTIF', 'PTO_TRABAJO', 'CLV_MODEL', 'DEFECTO']
        # Usar intersection para evitar key errors si faltan columnas
        df_vw = df_vw[[c for c in cols if c in df_vw.columns]].copy() if not df_vw.empty else pd.DataFrame(columns=cols)
        df_bi = df_bi[[c for c in cols if c in df_bi.columns]].copy() if not df_bi.empty else pd.DataFrame(columns=cols)
        for c in cols:
            if c not in df_vw.columns: df_vw[c] = None
            if c not in df_bi.columns: df_bi[c] = None

        combined = pd.concat([df_vw[cols], df_bi[cols]], ignore_index=True)
        dedup_cols = ['ORDEN', 'DATE_NOTIF', 'HRA_NOTIF', 'TIPO_NOTIF', 'PTO_TRABAJO', 'CLV_MODEL']
        return combined.drop_duplicates(subset=dedup_cols).reset_index(drop=True)

    def _calcular_cv_rep(self, df_vista: pd.DataFrame, df_support: pd.DataFrame) -> pd.DataFrame:
        sup = df_support.copy()
        sup['Date_Hora'] = pd.to_datetime(sup['DATE_NOTIF'].astype(str) + ' ' + sup['HRA_NOTIF'].astype(str), errors='coerce')
        sup['ORDEN'] = sup['ORDEN'].astype(str)

        df_vista = df_vista.copy().reset_index(drop=True)
        df_vista['_row_id'] = df_vista.index
        df_vista['ORDEN'] = df_vista['ORDEN'].astype(str)

        vista_key = df_vista[['_row_id', 'ORDEN', 'CLV_MODEL', 'Date']].copy()

        # CV_NOT_ANTERIOR
        sup_ant = sup[sup['CLV_MODEL'].isin(self.MODELOS)][['ORDEN', 'CLV_MODEL', 'Date_Hora']].copy()
        ant = vista_key.merge(sup_ant, on=['ORDEN', 'CLV_MODEL'], how='left')
        ant = ant[ant['Date_Hora'] < ant['Date']]
        ant = ant.groupby('_row_id', as_index=False)['Date_Hora'].max().rename(columns={'Date_Hora': 'CV_NOT_ANTERIOR'})

        # CV_NOT_RECH_REPRO + CV_NOT_TIPO
        sup_rech = sup[sup['TIPO_NOTIF'].isin(self.TIPOS_RECH_REPRO) & ~sup['PTO_TRABAJO'].isin(self.PTO_EXCLUIDOS)][['ORDEN', 'Date_Hora', 'TIPO_NOTIF']].copy()
        rech = vista_key.merge(sup_rech, on='ORDEN', how='left')
        rech = rech[rech['Date_Hora'] < rech['Date']]
        # Use idxmax safely
        if not rech.empty:
            idx_max = rech.groupby('_row_id')['Date_Hora'].idxmax()
            rech = rech.loc[idx_max][['_row_id', 'Date_Hora', 'TIPO_NOTIF']].rename(columns={'Date_Hora': 'CV_NOT_RECH_REPRO', 'TIPO_NOTIF': 'CV_NOT_TIPO'})
        else:
            rech = pd.DataFrame(columns=['_row_id', 'CV_NOT_RECH_REPRO', 'CV_NOT_TIPO'])

        df_out = df_vista.merge(ant, on='_row_id', how='left')
        df_out = df_out.merge(rech, on='_row_id', how='left')

        condicion_temporal = (
            df_out['CV_NOT_RECH_REPRO'].notna() &
            (df_out['CV_NOT_RECH_REPRO'] < df_out['Date']) &
            (df_out['CV_NOT_RECH_REPRO'] > df_out['CV_NOT_ANTERIOR'])
        )

        df_out['CV_REP'] = np.where(
            df_out['CV_NOT_ANTERIOR'].isna(),
            "Regular",
            np.where(
                condicion_temporal,
                np.where(df_out['CV_NOT_TIPO'] == "REPROCESO", "Reprocesos", "Regular"),
                "Duplicados"
            )
        )

        return df_out.drop(columns=['_row_id'])
