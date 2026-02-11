# -*- coding: utf-8 -*-
"""
Service for Buffer Analysis
==========================
Analyzes the furnace buffer queue, identifying critical pieces,
calculating KPIs, and preparing data for visualization.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from backend.services.database_service import DatabaseService
from backend.config import db_configs
from backend.utils.logger import api_logger

class BufferService:
    def __init__(self):
        self.db_service = DatabaseService()
        self.logger = api_logger

    def get_buffer_analysis(self) -> Dict[str, Any]:
        """
        Retrieves and analyzes buffer data.
        Returns a dictionary with KPIs, chart data, and raw table data.
        """
        query = """
        SELECT 
            Prioridad,
            Orden,
            ZFER,
            ColorTOC,
            HorasQuietas,
            CodTipoPieza,
            Vehiculo,
            Cliente,
            NivelAGP,
            SteelPlus,
            Mercado,
            MoldeCurvado,
            Molde,
            CantHerramental,
            Disponibilidad_Molde,
            TipoPieza,
            Puestodetrabajo,
            KeyModel,
            Alto,
            Largo,
            Area,
            LlegoAlmacen,
            TIPO_NOTIFI,
            FechaCompromisoGenesis,
            Opcion_1,
            Opcion_2,
            Opcion_3,
            Opcion_4,
            Opcion_5,
            Opcion_6,
            Op1_Espacio,
            Op2_Espacio,
            Op3_Espacio,
            Op4_Espacio,
            Op5_Espacio,
            Op6_Espacio
        FROM [dbo].[VW_PRIORIDAD_HORNOS]
        WHERE FechaCompromisoGenesis IS NOT NULL
        ORDER BY Prioridad, HorasQuietas DESC
        """

        try:
            # Execute query using the 'calendario' configuration
            df = self.db_service.execute_query(query, db_configs.calendario)

            if df.empty:
                return {"error": "No data found in buffer view"}

            # --- Data Processing ---
            # Convert dates
            df['FechaCompromisoGenesis'] = pd.to_datetime(df['FechaCompromisoGenesis'])
            
            # Fill NaNs for cleaner frontend handling
            df = df.replace({np.nan: None})

            # Calculate Critical Status
            # Criteria: > 100h wait OR Red Color OR Commitment < 3 days
            three_days_future = datetime.now() + timedelta(days=3)
            
            df['IsCritical'] = (
                (df['HorasQuietas'] > 100) | 
                (df['ColorTOC'] == 'Rojo') | 
                (df['FechaCompromisoGenesis'] < three_days_future)
            )

            # --- KPIs ---
            total_pieces = len(df)
            critical_pieces = df[df['IsCritical']].shape[0]
            avg_wait_time = df['HorasQuietas'].mean() if not df['HorasQuietas'].empty else 0
            max_wait_time = df['HorasQuietas'].max() if not df['HorasQuietas'].empty else 0
            
            # --- Distributions for Charts ---
            
            # 1. TOC Color Distribution
            color_counts = df['ColorTOC'].value_counts().to_dict()
            
            # 2. Wait Time vs Priority (Scatter Plot) with Trendline
            # Sampling for performance if dataset is large, though query is likely manageable
            scatter_data = df[['Prioridad', 'HorasQuietas', 'ColorTOC', 'Orden']].to_dict(orient='records')
            
            # Trendline calculation (Linear Regression: y = mx + b)
            trendline = []
            if len(df) > 1:
                x = df['Prioridad'].values
                y = df['HorasQuietas'].values
                # Filter out NaNs if any
                mask = ~np.isnan(x) & ~np.isnan(y)
                if np.sum(mask) > 1:
                    z = np.polyfit(x[mask], y[mask], 1)
                    p = np.poly1d(z)
                    # Generate points for the line
                    x_range = np.linspace(x.min(), x.max(), 100)
                    trendline = [{'x': float(xi), 'y': float(p(xi))} for xi in x_range]

            # 3. Top Clients
            top_clients = df['Cliente'].value_counts().head(10).to_dict()
            
            # 4. Furnace Load (Option 1)
            op1_counts = df['Opcion_1'].value_counts().head(15).to_dict()

            # 5. Piece Type Distribution
            type_distribution = df['CodTipoPieza'].value_counts().head(8).to_dict()

            # 6. Avg Wait Hours by Piece Type
            avg_wait_by_type = df.groupby('CodTipoPieza')['HorasQuietas'].mean().sort_values(ascending=False).head(8).to_dict()

            # 7. Market Distribution
            market_distribution = df['Mercado'].value_counts().to_dict()
            
            # Prepare result dictionary
            result = {
                "kpis": {
                    "total_pieces": int(total_pieces),
                    "critical_pieces": int(critical_pieces),
                    "avg_wait_hours": float(round(avg_wait_time, 1)),
                    "max_wait_hours": float(round(max_wait_time, 1))
                },
                "charts": {
                    "toc_distribution": color_counts,
                    "scatter_wait_priority": scatter_data,
                    "trendline": trendline,
                    "top_clients": top_clients,
                    "furnace_load_op1": op1_counts,
                    "type_distribution": type_distribution,
                    "avg_wait_by_type": avg_wait_by_type,
                    "market_distribution": market_distribution
                },
                "table_data": df.astype(str).to_dict(orient='records'), # Full data for table, converted to str to avoid serialization issues
                "generated_at": datetime.now().isoformat()
            }
            
            return result

        except Exception as e:
            self.logger.error(f"Error in buffer analysis: {str(e)}")
            raise e

_buffer_service = None

def get_buffer_service() -> BufferService:
    global _buffer_service
    if _buffer_service is None:
        _buffer_service = BufferService()
    return _buffer_service
