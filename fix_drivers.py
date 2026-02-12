import os
import glob

config_dir = r'c:\Users\smartapps\Documents\GitHub\Web_SmartBending\backend\config'
files = glob.glob(os.path.join(config_dir, '*.env'))

for file_path in files:
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    # Replace the driver
    new_content = content.replace("DRIVER='SQL Server'", "DRIVER='ODBC Driver 18 for SQL Server'")
    new_content = new_content.replace('DRIVER="SQL Server"', 'DRIVER="ODBC Driver 18 for SQL Server"')
    
    if new_content != content:
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(new_content)
        print(f"Updated {os.path.basename(file_path)}")
    else:
        print(f"No change needed for {os.path.basename(file_path)}")
