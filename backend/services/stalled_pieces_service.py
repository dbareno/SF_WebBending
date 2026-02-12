# -*- coding: utf-8 -*-
"""
Service for Stalled Pieces Analysis
====================================
Analyzes pieces that have been waiting in the production queue
for extended periods, identifying bottlenecks and priority issues.
"""

import pandas as pd
from typing import Dict, List, Any

from backend.services.database_service import DatabaseService
from backend.config import db_configs
from backend.utils.logger import api_logger


from backend.utils.json_utils import df_to_json_ready_dict, clean_float_for_json

class StalledPiecesService:
    def __init__(self):
        self.db_service = DatabaseService()
        self.logger = api_logger

    def get_stalled_pieces(self) -> Dict[str, Any]:
        """
        Retrieves stalled pieces from both furnace area and empalme station.
        Returns categorized data for visualization.
        """
        
        # Query for pieces in furnaces (ENTH, CURV)
        query_furnaces = """
        SELECT 
            Orden, 
            CodTipoPieza AS tipoPieza, 
            Vehiculo, 
            NivelAGP AS Nivel,
            KeyModel, 
            HorasQuietas AS Horas, 
            ColorTOC
        FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT] 
        WHERE
            Plancurve = 'CURVE'
            AND HorasQuietas >= 12
            AND KeyModel IN ('ENTH', 'CURV')
        ORDER BY HorasQuietas DESC
        """
        
        # Query for pieces in empalme station
        query_empalme = """
        SELECT 
            Orden, 
            CodTipoPieza AS tipoPieza, 
            Vehiculo, 
            NivelAGP AS Nivel,
            HorasQuietas AS Horas, 
            ColorTOC
        FROM [dbo].[TCAL_CALENDARIO_COLOMBIA_DIRECT] 
        WHERE
            Plancurve = 'CURVE'
            AND HorasQuietas >= 10
            AND Puestodetrabajo = '05EMPAL' 
            AND ColorTOC IN ('Rojo', 'Negro', 'Amarillo')
        ORDER BY HorasQuietas DESC
        """

        try:
            # Execute queries
            df_furnaces = self.db_service.execute_query(query_furnaces, db_configs.calendario)
            df_empalme = self.db_service.execute_query(query_empalme, db_configs.calendario)

            # Process furnaces data
            furnaces_data = []
            if not df_furnaces.empty:
                # Sort by color priority and hours
                color_order = ['Negro', 'Rojo', 'Amarillo', 'Verde', 'Azul']
                df_furnaces['ColorTOC'] = pd.Categorical(
                    df_furnaces['ColorTOC'], 
                    categories=color_order, 
                    ordered=True
                )
                df_furnaces = df_furnaces.sort_values(
                    by=['ColorTOC', 'Horas'], 
                    ascending=[True, False]
                )
                furnaces_data = df_to_json_ready_dict(df_furnaces)

            # Process empalme data
            empalme_data = []
            if not df_empalme.empty:
                # Sort by color priority and hours
                color_order = ['Negro', 'Rojo', 'Amarillo']
                df_empalme['ColorTOC'] = pd.Categorical(
                    df_empalme['ColorTOC'], 
                    categories=color_order, 
                    ordered=True
                )
                df_empalme = df_empalme.sort_values(
                    by=['ColorTOC', 'Horas'], 
                    ascending=[True, False]
                )
                empalme_data = df_to_json_ready_dict(df_empalme)

            # Calculate statistics
            stats = {
                'furnaces': {
                    'total': len(df_furnaces) if not df_furnaces.empty else 0,
                    'critical': len(df_furnaces[df_furnaces['ColorTOC'].isin(['Rojo', 'Negro'])]) if not df_furnaces.empty else 0,
                    'avg_hours': clean_float_for_json(df_furnaces['Horas'].mean()) if not df_furnaces.empty else 0
                },
                'empalme': {
                    'total': len(df_empalme) if not df_empalme.empty else 0,
                    'critical': len(df_empalme[df_empalme['ColorTOC'].isin(['Rojo', 'Negro'])]) if not df_empalme.empty else 0,
                    'avg_hours': clean_float_for_json(df_empalme['Horas'].mean()) if not df_empalme.empty else 0
                }
            }

            # Prepare final result
            final_result = {
                'success': True,
                'furnaces': furnaces_data,
                'empalme': empalme_data,
                'stats': stats
            }

            # Final safety audit for any hidden NaNs/Infs that escaped
            import json
            def ensure_serializable(obj):
                if isinstance(obj, dict):
                    return {k: ensure_serializable(v) for k, v in obj.items()}
                elif isinstance(obj, list):
                    return [ensure_serializable(v) for v in obj]
                elif isinstance(obj, float):
                    if math.isnan(obj) or math.isinf(obj):
                        return None
                return obj

            import math
            return ensure_serializable(final_result)

        except Exception as e:
            self.logger.error(f"Error in stalled pieces analysis: {str(e)}")
            raise e


_stalled_pieces_service = None


def get_stalled_pieces_service() -> StalledPiecesService:
    global _stalled_pieces_service
    if _stalled_pieces_service is None:
        _stalled_pieces_service = StalledPiecesService()
    return _stalled_pieces_service
