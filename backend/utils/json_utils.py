# -*- coding: utf-8 -*-
import pandas as pd
import numpy as np
import math
from typing import Any, Dict, List

def df_to_json_ready_dict(df: pd.DataFrame) -> List[Dict[str, Any]]:
    """
    Converts a Pandas DataFrame to a list of dictionaries that are JSON serializable.
    Handles NaN, Inf, and Datetime objects.
    """
    if df.empty:
        return []
    
    df_copy = df.copy()
    
    # Handle specific types before global replacement
    for col in df_copy.columns:
        # Categorical columns must be converted to strings to handle None/NaN properly
        if isinstance(df_copy[col].dtype, pd.CategoricalDtype):
            df_copy[col] = df_copy[col].astype(str)
        
        # Handle datetime and timedelta
        if pd.api.types.is_datetime64_any_dtype(df_copy[col]):
            df_copy[col] = df_copy[col].astype(str)
        elif pd.api.types.is_timedelta64_dtype(df_copy[col]):
            df_copy[col] = df_copy[col].astype(str)
            
    # Replace NaN, pd.NA, and Inf with None (JSON null)
    # Convert to object type first to ensure we can put None anywhere
    df_copy = df_copy.astype(object)
    df_copy = df_copy.where(pd.notnull(df_copy), None)
    
    # Final check for floats that might still be NaN or Inf
    def final_clean(val):
        if isinstance(val, (float, np.float64, np.float32)):
            if math.isnan(val) or math.isinf(val):
                return None
        return val

    # Apply to all elements
    return df_copy.map(final_clean).to_dict(orient='records')

def clean_float_for_json(val: Any) -> float:
    """
    Ensures a float value is JSON compliant (not NaN or Inf).
    """
    if val is None:
        return 0.0
    try:
        fval = float(val)
        if math.isnan(fval) or math.isinf(fval):
            return 0.0
        return fval
    except:
        return 0.0
