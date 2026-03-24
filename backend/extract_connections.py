import zipfile
import shutil

try:
    original_file = r"backend/smart_buffer/xlsx_db/Control Cargue Herramentales.xlsx"
    temp_file = r"backend/smart_buffer/xlsx_db/temp_copy2.xlsx"
    shutil.copy2(original_file, temp_file)
    
    with zipfile.ZipFile(temp_file, 'r') as z:
        if 'xl/connections.xml' in z.namelist():
            with z.open('xl/connections.xml') as f:
                content = f.read().decode('utf-8')
                print("Found connections.xml!")
                # Print the content, but formatted slightly so it's readable
                import xml.dom.minidom
                dom = xml.dom.minidom.parseString(content)
                print(dom.toprettyxml()[:5000]) # Print first 5000 chars
        else:
            print("No xl/connections.xml found in this file.")
            
        if 'customXml/item1.xml' in z.namelist():
            with z.open('customXml/item1.xml') as f:
                content = f.read().decode('utf-8')
                print("\nFound customXml/item1.xml (PowerQuery Mesh)!")
                print(content[:5000])
except Exception as e:
    print(f"Error: {e}")
