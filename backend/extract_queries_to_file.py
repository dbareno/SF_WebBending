import zipfile
import base64
import xml.etree.ElementTree as ET

temp_file = "backend/smart_buffer/xlsx_db/temp_copy2.xlsx"

try:
    with zipfile.ZipFile(temp_file, 'r') as z:
        if 'customXml/item1.xml' in z.namelist():
            content = z.read('customXml/item1.xml')
            try:
                root = ET.fromstring(content)
                # The node is usually <Data> or something similar inside the CustomXML
                for el in root.iter():
                    if el.text and len(el.text) > 100:
                        try:
                            decoded = base64.b64decode(el.text)
                            print("DECODED MASHUP/POWER QUERY DATA:")
                            # the base64 binary is actually a zip file itself or text!
                            print(decoded[:2000].decode('utf-8', errors='replace'))
                            print("\n\nWriting full decoded to raw_mashup.bin")
                            with open('backend/raw_mashup.bin', 'wb') as f:
                                f.write(decoded)
                        except Exception as e:
                            pass
            except Exception as e:
                print("ET parse error block 1:", e)
        
        # Power query queries can also be stored in xl/queryTables/queryTable*.xml
        for n in z.namelist():
            if 'queryTable' in n:
                print(f"--- {n} ---")
                print(z.read(n).decode('utf-8', errors='replace')[:500])
except Exception as e:
    print(f"Error: {e}")
