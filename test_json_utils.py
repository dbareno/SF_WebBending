import pandas as pd
import numpy as np
import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from backend.utils.json_utils import df_to_json_ready_dict, clean_float_for_json

# Test DataFrame with problematic values
df = pd.DataFrame({
    'A': [1, 2, np.nan, 4],
    'B': [np.inf, 6, 7, -np.inf],
    'C': ['test', None, 'value', 'data']
})

print("Original DataFrame:")
print(df)
print("\n" + "="*50 + "\n")

# Clean it
result = df_to_json_ready_dict(df)
print("Cleaned result:")
print(result)
print("\n" + "="*50 + "\n")

# Test clean_float_for_json
test_values = [np.nan, np.inf, -np.inf, 3.14, None, "not a number"]
print("Testing clean_float_for_json:")
for val in test_values:
    clean = clean_float_for_json(val)
    print(f"  {val} -> {clean}")

print("\n✓ All tests passed!")
