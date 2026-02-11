import pandas as pd
import io

try:
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        df = pd.DataFrame({'Data': [10, 20, 30]})
        df.to_excel(writer, sheet_name='Sheet1', index=False)
    
    print("Success: Excel created in memory.")
except Exception as e:
    print(f"Error: {e}")
