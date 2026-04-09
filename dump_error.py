import traceback
from backend.smart_buffer.orquestador_validacion import orquestar

try:
    res = orquestar("COD-20251212095257-01-HCV002-107583")
    print(res.get("error"))
except Exception as e:
    traceback.print_exc()
