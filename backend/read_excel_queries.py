import pandas as pd
import shutil
import os

try:
    original_file = r"backend/smart_buffer/xlsx_db/Control Cargue Herramentales.xlsx"
    temp_file = r"backend/smart_buffer/xlsx_db/temp_copy.xlsx"
    shutil.copy2(original_file, temp_file)
    print("Copied successfully.")
    
    xl = pd.ExcelFile(temp_file)
    print("Sheets found:", xl.sheet_names)
    
    for sheet in xl.sheet_names:
        print(f"\n--- Sheet: {sheet} ---")
        df = pd.read_excel(xl, sheet_name=sheet)
        for col in df.columns:
            for val in df[col].astype(str):
                if "SELECT " in val.upper() or "WITH " in val.upper() or "Sql.Database" in val:
                    print(f"Found something interesting in sheet {sheet}!")
                    print(val[:800])
                    print("-" * 50)
except Exception as e:
    print(f"Error reading Excel: {e}")
finally:
    if os.path.exists(temp_file):
        os.remove(temp_file)
