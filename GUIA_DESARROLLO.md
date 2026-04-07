# 🧭 Guía de Desarrollo — Web_SmartBending

> **Propósito**: Documento de referencia para cualquier desarrollador que necesite añadir nuevas funcionalidades al proyecto. Garantiza que cada nueva feature se integre de manera armoniosa con la arquitectura existente.
>
> **Última actualización**: 2026-04-07 — Basado en auditoría arquitectónica completa del proyecto.

---

## Índice

1. [Arquitectura en 30 Segundos](#1-arquitectura-en-30-segundos)
2. [Convenciones de Código](#2-convenciones-de-código)
3. [Cómo Agregar un Nuevo Módulo Completo](#3-cómo-agregar-un-nuevo-módulo-completo)
4. [Backend — Reglas y Patrones](#4-backend--reglas-y-patrones)
5. [Frontend — Reglas y Patrones](#5-frontend--reglas-y-patrones)
6. [Base de Datos — Reglas de Conexión](#6-base-de-datos--reglas-de-conexión)
7. [Serialización y Tipos de Datos](#7-serialización-y-tipos-de-datos)
8. [Logging](#8-logging)
9. [Turnos y Fechas](#9-turnos-y-fechas)
10. [Errores Comunes a Evitar](#10-errores-comunes-a-evitar)
11. [Checklist Pre-Commit](#11-checklist-pre-commit)
12. [Referencia Rápida de Archivos Clave](#12-referencia-rápida-de-archivos-clave)

---

## 1. Arquitectura en 30 Segundos

```
Frontend (React + TS + Vite)     →  /api/*  →   Backend (FastAPI)
         puerto 5273 (dev)                        puerto 8200
         puerto 3200 (docker)                     ↕
                                              SQL Server (6 DBs)
                                              + Excel files (xlsx_db/)
```

- **Frontend** consume la API vía Axios (`src/lib/api.ts`) — todas las llamadas usan el prefijo `/api/`
- **Backend** expone routers en `backend/api/routers/` que delegan a servicios en `backend/services/`
- **Datos** vienen de 6 bases SQL Server configuradas en `backend/config.py`
- **Proxy** en desarrollo lo maneja Vite (`vite.config.ts` → `target: localhost:8200`)

---

## 2. Convenciones de Código

### Nombres de archivos

| Capa | Convención | Ejemplo |
|------|-----------|---------|
| Backend service | `snake_case.py` | `mi_nuevo_service.py` |
| Backend router | `snake_case.py` | `mi_nuevo_router.py` |
| Frontend page | `PascalCase.tsx` | `MiNuevaPagina.tsx` |
| Frontend component | `PascalCase.tsx` | `MiComponente.tsx` |

### Nombres de variables y funciones

| Capa | Estilo | Ejemplo |
|------|--------|---------|
| Python | `snake_case` | `get_buffer_analysis()` |
| TypeScript | `camelCase` | `fetchBufferData()` |
| Componentes React | `PascalCase` | `<BufferPanel />` |
| Endpoints API | `kebab-case` | `/api/buffer/smart/shift-detail` |

### Idioma

- **Código**: Inglés para nombres de funciones/variables
- **Comentarios y docstrings**: Español (el equipo trabaja en español)
- **UI labels**: Español
- **Logs**: Español

---

## 3. Cómo Agregar un Nuevo Módulo Completo

Sigue estos pasos en orden. Cada paso tiene dependencia del anterior.

### Paso 1: Crear el Service (Backend)

```
📁 backend/services/mi_feature_service.py
```

```python
# -*- coding: utf-8 -*-
"""
Mi Feature Service
==================
Descripción de lo que hace este servicio.
"""
from typing import Dict, Any, Optional
from backend.utils.logger import system_logger  # o crear logger propio

# ─── Singleton ────────────────────────────────────
_service = None

class MiFeatureService:
    """Servicio singleton para Mi Feature."""

    def __init__(self):
        # Inicialización de estado
        pass

    def mi_operacion(self) -> Dict[str, Any]:
        """Descripción de la operación."""
        try:
            # Lógica de negocio aquí
            return {"success": True, "data": {}}
        except Exception as e:
            system_logger.error(f"Error en mi_operacion: {e}")
            raise

def get_mi_feature_service() -> MiFeatureService:
    """Obtiene la instancia singleton del servicio."""
    global _service
    if _service is None:
        _service = MiFeatureService()
    return _service
```

**Puntos clave:**
- ✅ Siempre usar patrón **singleton** con `_service = None` + `get_*_service()`
- ✅ Encapsular **toda** la lógica de negocio aquí, no en el router
- ✅ Usar `try/except` y loggear errores
- ✅ Retornar diccionarios JSON-serializables

### Paso 2: Crear el Router (Backend)

```
📁 backend/api/routers/mi_feature.py
```

```python
# -*- coding: utf-8 -*-
from fastapi import APIRouter, HTTPException, Depends
from typing import Dict, Any
from pydantic import BaseModel

from backend.services.mi_feature_service import get_mi_feature_service, MiFeatureService
from backend.utils.logger import api_logger

router = APIRouter(
    tags=["mi-feature"],
    responses={404: {"description": "Not found"}},
)

# ── Request/Response Models ───────────────────────
class MiRequest(BaseModel):
    parametro: str
    # Campos opcionales con defaults
    filtro: str | None = None

# ── Endpoints ─────────────────────────────────────
@router.get("/datos")
async def get_datos(
    service: MiFeatureService = Depends(get_mi_feature_service)
) -> Dict[str, Any]:
    """Descripción del endpoint."""
    try:
        api_logger.info("Consultando datos de Mi Feature")
        return service.mi_operacion()
    except Exception as e:
        api_logger.error(f"Error en /mi-feature/datos: {e}")
        raise HTTPException(status_code=500, detail=str(e))
```

**Puntos clave:**
- ✅ Usar `Depends(get_*_service)` para inyección de dependencias
- ✅ Definir request bodies con `Pydantic BaseModel`
- ✅ Usar `api_logger` para logs de endpoints
- ✅ Atrapar excepciones y lanzar `HTTPException(status_code=500)`

### Paso 3: Registrar el Router en main.py

```python
# En backend/main.py, agregar:
from backend.api.routers import mi_feature

app.include_router(
    mi_feature.router,
    prefix="/api/mi-feature"
)
```

> ⚠️ **IMPORTANTE**: El prefijo SIEMPRE debe empezar con `/api/`. El frontend está configurado para solo proxear rutas `/api/*`.

### Paso 4: Crear la Página (Frontend)

```
📁 frontend/src/pages/MiFeature.tsx
```

```tsx
import { useState } from 'react'
import { useQuery, useMutation } from '@tanstack/react-query'
import api from '../lib/api'

export default function MiFeature() {
    // Fetch de datos
    const { data, isLoading, error } = useQuery({
        queryKey: ['mi-feature-datos'],
        queryFn: () => api.get('/mi-feature/datos').then(r => r.data),
    })

    if (isLoading) return <div className="p-6">Cargando...</div>
    if (error) return <div className="p-6 text-red-500">Error al cargar datos</div>

    return (
        <div className="p-6 space-y-6">
            <h2 className="text-2xl font-bold text-[hsl(var(--color-text-primary))]">
                Mi Feature
            </h2>
            {/* Contenido aquí */}
        </div>
    )
}
```

**Puntos clave:**
- ✅ Usar `useQuery` para GET, `useMutation` para POST/PUT/DELETE
- ✅ Importar `api` de `../lib/api` (JAMÁS crear nueva instancia de axios)
- ✅ Manejar estados `isLoading` y `error`
- ✅ Usar las CSS variables del design system: `hsl(var(--color-*))`

### Paso 5: Agregar la Ruta en App.tsx

```tsx
// En frontend/src/App.tsx
import MiFeature from './pages/MiFeature'

// Dentro de <Routes>:
<Route path="mi-feature" element={<MiFeature />} />
```

### Paso 6: Agregar al Sidebar

```tsx
// En frontend/src/components/Sidebar.tsx
import { Wrench } from 'lucide-react'  // Elegir ícono apropiado

// En el array navigation:
{ name: 'Mi Feature', href: '/mi-feature', icon: Wrench },
```

---

## 4. Backend — Reglas y Patrones

### 4.1 Patrón Singleton (OBLIGATORIO)

Todos los servicios deben implementar el patrón singleton:

```python
_service: Optional[MiService] = None

def get_mi_service() -> MiService:
    global _service
    if _service is None:
        _service = MiService()
    return _service
```

**¿Por qué?** Los servicios mantienen estado en memoria (caché, sesiones, conexiones). Múltiples instancias = datos inconsistentes.

### 4.2 Dependency Injection con FastAPI

```python
# ✅ CORRECTO — Inyección via Depends
@router.get("/datos")
async def get_datos(service: MiService = Depends(get_mi_service)):
    return service.operacion()

# ❌ INCORRECTO — Instanciación directa
@router.get("/datos")
async def get_datos():
    service = MiService()  # NO hacer esto
    return service.operacion()
```

### 4.3 Manejo de Errores

```python
# Patrón estándar en routers:
try:
    result = service.operacion()
    return result
except RuntimeError as e:
    # Errores de negocio conocidos
    raise HTTPException(status_code=400, detail=str(e))
except Exception as e:
    # Errores inesperados
    api_logger.error(f"Error en /mi-endpoint: {e}")
    raise HTTPException(status_code=500, detail=str(e))
```

### 4.4 Background Tasks

Para operaciones no-críticas que no deben bloquear la respuesta:

```python
from fastapi import BackgroundTasks

@router.post("/run")
async def run_algo(background_tasks: BackgroundTasks):
    result = service.ejecutar()
    # Refrescar caché en segundo plano
    background_tasks.add_task(refresh_cache)
    return result
```

### 4.5 Pydantic Models para Requests

```python
from pydantic import BaseModel
from typing import Optional, List

class MiRequest(BaseModel):
    campo_requerido: str
    campo_opcional: Optional[str] = None
    lista: List[str] = []
    numero: int = 0
```

> **Regla**: Todos los endpoints POST/PUT deben tener un `BaseModel` para el body. Los GET usan query parameters.

---

## 5. Frontend — Reglas y Patrones

### 5.1 API Client — SIEMPRE usar `lib/api.ts`

```tsx
import api from '../lib/api'

// GET
const { data } = useQuery({
    queryKey: ['mi-key'],
    queryFn: () => api.get('/mi-feature/datos').then(r => r.data)
})

// POST
const mutation = useMutation({
    mutationFn: (payload: MiPayload) => api.post('/mi-feature/accion', payload),
    onSuccess: () => { /* refrescar datos */ }
})
```

**¿Por qué?** El `api.ts` centraliza:
- Base URL (`/api`)
- Inyección automática de JWT token
- Manejo de 401 Unauthorized (redirect a login)

### 5.2 TanStack Query (React Query) — Estado del Servidor

```tsx
// Fetch con cache automático y refetch
const { data, isLoading, error, refetch } = useQuery({
    queryKey: ['feature', parametro],  // Cache key
    queryFn: () => api.get(`/endpoint?param=${parametro}`).then(r => r.data),
    staleTime: 30_000,  // 30 seg antes de considerar "stale"
    refetchInterval: 60_000,  // Refetch automático cada minuto (opcional)
})
```

### 5.3 Design System — CSS Variables

El proyecto usa CSS variables HSL definidas en `index.css`. **Nunca hardcodear colores:**

```tsx
// ✅ CORRECTO
<div className="text-[hsl(var(--color-text-primary))]">
<div className="bg-[hsl(var(--color-bg-secondary))]">
<div className="border-[hsl(var(--color-border))]">

// ❌ INCORRECTO
<div className="text-gray-800">
<div className="bg-white">
<div className="border-gray-200">
```

**Variables disponibles:**
- `--color-primary` — Azul principal
- `--color-text-primary`, `--color-text-secondary`, `--color-text-muted`
- `--color-bg-primary`, `--color-bg-secondary`, `--color-bg-tertiary`
- `--color-border`
- `--color-success`, `--color-warning`, `--color-danger`

### 5.4 Componentes — Mantener Tamaño Razonable

> ⚠️ **Lección aprendida**: `Buffer.tsx` tiene 175KB y `Auditor.tsx` tiene 163KB. Esto dificulta enormemente el mantenimiento.

**Regla**: Si una página supera **~500 líneas**, extraer secciones en componentes independientes:

```
📁 frontend/src/components/MiFeature/
   ├── MiFeatureFilters.tsx     (filtros y controles)
   ├── MiFeatureTable.tsx       (tabla de datos)
   ├── MiFeatureChart.tsx       (gráficos)
   └── MiFeatureModal.tsx       (modales)
```

### 5.5 Tipos TypeScript

Definir interfaces para los datos del backend:

```tsx
interface MiDato {
    id: string
    nombre: string
    valor: number
    fecha: string  // ISO format desde backend
    estado: 'activo' | 'inactivo'
}

// Respuesta del endpoint
interface MiFeatureResponse {
    success: boolean
    data: MiDato[]
    total: number
}
```

---

## 6. Base de Datos — Reglas de Conexión

### 6.1 Bases de datos disponibles

| Alias en Config | Nombre Real | Uso Típico |
|----------------|-------------|------------|
| `db_configs.planta` | datosplanta | Señales térmicas, ciclos de hornos |
| `db_configs.productivity` | productivity | Mediciones de curvatura, inventario herramentales |
| `db_configs.gasp` | SF_GASP | Análisis GASP |
| `db_configs.smartfactory` | SmartFactory | Cargues SAP, gaps internos |
| `db_configs.comercial` | *(comercial)* | VW_CAMBIOESTADO, producción, rechazos |
| `db_configs.calendario` | *(calendario)* | CalendarioAGP, prioridades hornos |
| `db_configs.zfer` | *(SAP ZFER)* | BOMs, materiales, fórmulas |

### 6.2 Cómo ejecutar queries

**Opción A — Via DatabaseService (recomendado para queries simples):**

```python
from backend.services.database_service import get_database_service

db = get_database_service()
df = db.execute_query("SELECT * FROM MiTabla WHERE ...", db_configs.comercial)
```

**Opción B — Via SQLAlchemy directa (queries complejas):**

```python
from sqlalchemy import create_engine
from backend.config import db_configs

engine = create_engine(db_configs.comercial.connection_string)
with engine.connect() as conn:
    df = pd.read_sql("SELECT ...", conn)
```

**Opción C — Via pyodbc directa (writes/inserts):**

```python
import pyodbc
conn_str = (
    f"Driver={{{db_configs.smartfactory.DRIVER}}};"
    f"Server={db_configs.smartfactory.SERVER};"
    f"Database={db_configs.smartfactory.DB};"
    f"UID={db_configs.smartfactory.USER};"
    f"PWD={db_configs.smartfactory.PASSWORD};"
    "TrustServerCertificate=yes;"
)
with pyodbc.connect(conn_str) as conn:
    cursor = conn.cursor()
    cursor.execute("INSERT INTO ...")
    conn.commit()
```

### 6.3 Compatibilidad Docker/Windows

```python
# IMPORTANTE: El driver ODBC cambia entre Windows y Docker (Linux)
import platform
driver = db_configs.smartfactory.DRIVER
if platform.system() != 'Windows' and driver == 'SQL Server':
    driver = 'ODBC Driver 18 for SQL Server'
```

### 6.4 Reglas de Seguridad SQL

```python
# ❌ PELIGROSO — SQL Injection
query = f"SELECT * FROM tabla WHERE orden = '{user_input}'"

# ✅ SEGURO — Parámetros preparados
cursor.execute("SELECT * FROM tabla WHERE orden = ?", (user_input,))

# ✅ ACEPTABLE — Si la lista viene del backend (no del usuario)
placeholders = ", ".join(f"'{z}'" for z in zfers_internos)
query = f"SELECT * FROM tabla WHERE material IN ({placeholders})"
```

---

## 7. Serialización y Tipos de Datos

### El problema: Pandas → JSON

Pandas genera tipos de datos que **no son JSON-serializables** directamente:
- `NaN` / `Inf` → no existen en JSON
- `numpy.int64` → no es `int` de Python
- `pandas.Timestamp` → no es `str`

### La solución: Usar las utilidades existentes

```python
from backend.utils.json_utils import df_to_json_ready_dict, clean_float_for_json

# Convertir DataFrame completo
data = df_to_json_ready_dict(df)  # → List[Dict] limpio

# Limpiar un float individual
valor = clean_float_for_json(alguna_variable)  # NaN → None, Inf → None
```

### Regla: Nunca retornar DataFrames directamente

```python
# ❌ INCORRECTO
return df.to_dict(orient='records')  # Puede explotar con NaN

# ✅ CORRECTO
from backend.utils.json_utils import df_to_json_ready_dict
return df_to_json_ready_dict(df)
```

---

## 8. Logging

### Loggers disponibles

| Logger | Uso |
|--------|-----|
| `system_logger` | General / inicialización |
| `api_logger` | Dentro de routers |
| `database_logger` | Operaciones de BD |
| `thermal_logger` | Análisis térmico |
| `production_logger` | Agente de producción |
| `orchestrator_logger` | Agente orquestador |

### Crear un logger nuevo (si tu módulo lo requiere)

```python
from backend.utils.logger import setup_logger

mi_logger = setup_logger("mi_modulo", "mi_modulo.log")

mi_logger.info("Operación iniciada")
mi_logger.warning("Algo no esperado pero no fatal")
mi_logger.error(f"Error: {e}", exc_info=True)  # Con stack trace
```

### Reglas de logging

- `INFO` → Inicio/fin de operaciones, resultados resumidos
- `WARNING` → Situaciones inesperadas pero manejadas
- `ERROR` → Fallos que requieren atención
- **Nunca loggear** datos sensibles (passwords, tokens, datos personales)

---

## 9. Turnos y Fechas

### Zona horaria: Colombia UTC-5

```python
from backend.utils.time_utils import get_colombia_now

ahora = get_colombia_now()  # datetime naive en hora Colombia
```

### Sistema de turnos (Día Lógico)

El sistema opera con "Días Lógicos" que **no coinciden con el día calendario**:

| Turno | Lunes-Viernes | Sábado | Domingo |
|-------|--------------|--------|---------|
| **T1** | 22:00 → 06:00 (+1 día) | 22:00 → 06:00 | — |
| **T2** | 06:00 → 14:00 | 06:00 → 14:00 | 06:00 → 18:00 |
| **T3** | 14:00 → 22:00 | 14:00 → 22:00 | — |

> ⚠️ **T1 cruza la medianoche**, lo que hace que el "Día Lógico" del martes empiece el lunes a las 22:00.

### Usar el servicio de turnos

```python
from backend.services.shifts_service import get_current_shifts

turnos = get_current_shifts()  # Lista de {"turno", "inicio", "fin"}
```

### Formato de fechas en la API

- **Request**: ISO format string `"2026-04-07"` o `"2026-04-07 14:30:00"`
- **Response**: ISO format string `"2026-04-07T14:30:00"`
- **SQL Server**: `"20260407 14:30:00"` (format `YYYYMMDD HH:MM:SS`)

---

## 10. Errores Comunes a Evitar

### ❌ 1. Crear una nueva instancia de Axios

```tsx
// MAL — no tiene los interceptors (JWT, error handling)
const myApi = axios.create({ baseURL: 'http://localhost:8200' })

// BIEN — usar la instancia centralizada
import api from '../lib/api'
```

### ❌ 2. Olvidar el prefijo `/api/` en el router

```python
# MAL — el frontend no llegará a este endpoint
app.include_router(router, prefix="/mi-feature")

# BIEN
app.include_router(router, prefix="/api/mi-feature")
```

### ❌ 3. Retornar `NaN` o `Infinity` en JSON

```python
# MAL — FastAPI explotará
return {"valor": float('nan')}

# BIEN
from backend.utils.json_utils import clean_float_for_json
return {"valor": clean_float_for_json(mi_valor)}
```

### ❌ 4. No manejar la compatibilidad de driver ODBC

```python
# MAL — solo funciona en Windows
driver = 'SQL Server'

# BIEN — funciona en Windows y Docker
import platform
driver = db_config.DRIVER
if platform.system() != 'Windows' and driver == 'SQL Server':
    driver = 'ODBC Driver 18 for SQL Server'
```

### ❌ 5. Hardcodear colores en el frontend

```tsx
// MAL
<div className="text-blue-600 bg-gray-100">

// BIEN
<div className="text-[hsl(var(--color-primary))] bg-[hsl(var(--color-bg-secondary))]">
```

### ❌ 6. Crear páginas monolíticas

```tsx
// MAL — Un archivo de 3000+ líneas
export default function MiPagina() {
    // 3000 líneas de JSX, lógica, y estados...
}

// BIEN — Componentes separados
export default function MiPagina() {
    return (
        <div>
            <MiPaginaFilters />
            <MiPaginaTable />
            <MiPaginaChart />
        </div>
    )
}
```

### ❌ 7. No deduplicar órdenes en el flujo de Buffer

Si tu feature interactúa con el buffer/cargues:

```python
# Siempre considerar las órdenes ya procesadas
from backend.services.pending_cargues_service import get_ordenes_pendientes
pendientes = get_ordenes_pendientes(incluir_db=True)
# Excluirlas de cualquier listado
```

---

## 11. Checklist Pre-Commit

Antes de hacer push de una nueva funcionalidad, verificar:

### Backend
- [ ] El servicio usa patrón singleton
- [ ] El router está registrado en `main.py` con prefijo `/api/`
- [ ] Los request bodies usan `Pydantic BaseModel`
- [ ] Las queries SQL NO tienen interpolación de input de usuario (SQL injection)
- [ ] Los DataFrames se serializan con `df_to_json_ready_dict()`
- [ ] Los errores se loggean Y se retornan como `HTTPException`
- [ ] El código funciona tanto en Windows como en Docker (driver ODBC)
- [ ] Se actualizó `requirements.txt` si se agregó una dependencia nueva

### Frontend
- [ ] Se usa `api` de `lib/api.ts` (no axios directo)
- [ ] Se usa `useQuery`/`useMutation` de TanStack Query
- [ ] Se manejan estados `isLoading` y `error` en la UI
- [ ] Los colores usan CSS variables (`--color-*`)
- [ ] La página no supera ~500 líneas (extraer componentes)
- [ ] Se agregó la ruta en `App.tsx`
- [ ] Se agregó la navegación en `Sidebar.tsx`

### General
- [ ] El `.env` tiene las variables necesarias (documentar en README si hay nuevas)
- [ ] No se incluyeron archivos de datos/logs en git (verificar `.gitignore`)
- [ ] Se actualizó el `README.md` si hay nuevos endpoints o variables de entorno

---

## 12. Referencia Rápida de Archivos Clave

| Archivo | Qué contiene | Cuándo tocarlo |
|---------|-------------|----------------|
| `backend/main.py` | Registro de routers, lifespan | Al agregar nuevo router |
| `backend/config.py` | Conexiones a BD, safety limits | Al agregar nueva BD o variable |
| `backend/utils/logger.py` | 12 loggers configurados | Al crear logger nuevo |
| `backend/utils/json_utils.py` | Sanitización NaN/Inf | Rara vez (ya funciona) |
| `backend/utils/time_utils.py` | `get_colombia_now()` | Rara vez |
| `frontend/src/App.tsx` | Rutas de la SPA | Al agregar nueva página |
| `frontend/src/components/Sidebar.tsx` | Navegación | Al agregar nueva página |
| `frontend/src/lib/api.ts` | Axios con JWT | Rara vez (ya funciona) |
| `frontend/src/index.css` | Design system CSS vars | Al agregar nuevos tokens |
| `frontend/vite.config.ts` | Proxy dev server | Rara vez |
| `docker-compose.yml` | Containers | Al cambiar puertos o servicios |

---

> **Nota final**: Esta guía es un documento vivo. Si descubres un patrón nuevo que debería documentarse o un error común que otros podrían cometer, actualiza este archivo.
