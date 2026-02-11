# Sistema Autónomo de Curvado con IA

Sistema de automatización industrial con arquitectura multi-agente para el control autónomo de procesos de curvado de vidrio.

## 🏗 Arquitectura

**Stack Tecnológico:**
- **Backend:** Python 3.11+, FastAPI, SQLAlchemy, OpenCV, Gemini-2.0-Flash
- **Frontend:** React 18, TypeScript, TailwindCSS, Vite
- **Database:** SQL Server Management
- **Comunicación Industrial:** Modbus/TCP, OPC UA (pymodbus)
- **Deployment:** Docker, Docker Compose

**Arquitectura Multi-Agente:**
1. **OrchestratorAgent:** Coordinador principal con state machine
2. **ProductionAgent:** Gestión inteligente de buffer y asignación
3. **ThermalAgent:** Control térmico autónomo del horno
4. **AnalyticsAgent:** Análisis predictivo y alertas

## 📋 Requisitos Previos

- Python 3.11+
- Node.js 18+
- Docker & Docker Compose
- SQL Server ODBC Driver 17
- Acceso a bases de datos SQL Server existentes

## 🚀 Instalación

### 1. Copiar Archivos de Configuración

```bash
# Copiar archivos .env de DataLoader a backend/config/
cp "C:\Users\jcmartinez\OneDrive - AGP GROUP\Escritorio\JUAN MARTINEZ\Hornos_Codes\DataLoader\*.env" backend/config/

# Copiar .env.example a .env y configurar
copy .env.example .env
```

### 2. Configurar Variables de Entorno

Editar `.env` con:
- API keys (Gemini, HuggingFace)
- Credenciales SQL Server
- Configuración PLC Modbus
- Límites de seguridad industrial

### 3. Instalar Dependencias

**Backend:**
```bash
cd backend
pip install -r requirements.txt
```

**Frontend:**
```bash
cd frontend
npm install
```

## 🐳 Despliegue con Docker

### Desarrollo
```bash
docker-compose up --build
```

### Producción
```bash
docker-compose -f docker-compose.prod.yml up -d
```

**Servicios:**
- Backend API: http://localhost:8000
- Frontend: http://localhost:3000
- API Docs: http://localhost:8000/docs

## 🔧 Ejecución Manual (Desarrollo)

**Backend:**
```bash
cd backend
python -m uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

**Frontend:**
```bash
cd frontend
npm run dev
```

## 📊 Integración con Bases de Datos

El sistema se integra con 4 bases de datos SQL Server existentes:

1. **datosplanta.env** - Ciclos térmicos de hornos (H1, H2, H10, HS1, HS2, HS3)
2. **productivity.env** - Mediciones de curvatura y bomba
3. **SF_GASP.env** - Análisis GASP
4. **SmartFactory.env** - Gaps internos

## 🔌 Comunicación con PLCs

**Configuración Modbus/TCP:**
- IP: 172.16.50.190
- Puerto: 502
- Direcciones:
  - M501 (2550): Bandera de anomalía
  - M500 (2548): Señal de pausa

## 📡 API Endpoints

### Health Check
```
GET /health
```

### Buffer Management
```
GET /api/buffer/pieces
POST /api/buffer/assign
GET /api/buffer/validation/{piece_id}
```

### Furnace Control
```
GET /api/furnace/status
POST /api/furnace/recipe
PUT /api/furnace/setpoint
```

### Analytics
```
GET /api/analytics/kpis
GET /api/analytics/thermal-cycles
GET /api/analytics/alerts
```

### WebSocket
```
WS /ws
```

## 🧪 Testing

**Backend Tests:**
```bash
cd backend
pytest tests/ -v --cov=backend
```

**Frontend Tests:**
```bash
cd frontend
npm run test
```

## 📁 Estructura del Proyecto

```
SmartBending - IA/
├── backend/
│   ├── agents/
│   │   ├── orchestrator_agent.py    # Coordinador principal
│   │   ├── production_agent.py      # Gestión de buffer
│   │   ├── thermal_agent.py         # Control térmico
│   │   └── analytics_agent.py       # Análisis predictivo
│   ├── services/
│   │   ├── database_service.py      # Integración SQL Server
│   │   ├── plc_service.py           # Comunicación Modbus/TCP
│   │   ├── gemini_service.py        # Cliente Gemini AI
│   │   ├── thermal_analysis_service.py  # Análisis de ciclos
│   │   └── vision_service.py        # Visión artificial (TBD)
│   ├── api/
│   │   ├── routers/                 # Endpoints REST
│   │   └── websockets.py            # WebSocket manager
│   ├── utils/
│   │   ├── logger.py                # Sistema de logging
│   │   └── security.py              # Autenticación/Autorización
│   ├── config/
│   │   ├── datosplanta.env
│   │   ├── productivity.env
│   │   ├── SF_GASP.env
│   │   └── SmartFactory.env
│   ├── config.py                    # Configuración centralizada
│   ├── main.py                      # FastAPI app
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── dashboard/
│   │   │   ├── buffer/
│   │   │   ├── furnace/
│   │   │   ├── vision/
│   │   │   └── analytics/
│   │   ├── contexts/
│   │   ├── hooks/
│   │   └── utils/
│   ├── package.json
│   └── vite.config.ts
├── logs/                            # Logs del sistema
├── models/                          # Modelos ML
├── .env                             # Variables de entorno
├── .env.example
├── docker-compose.yml
├── Dockerfile.backend
└── README.md
```

## 🔐 Seguridad

- **Autenticación:** JWT con access/refresh tokens
- **Autorización:** RBAC (Operator, Supervisor, Admin)
- **Validación:** Rangos seguros para parámetros industriales
- **Auditoría:** Logging completo de operaciones críticas

## 🚨 Límites de Seguridad

Configurados en `.env`:
- `MAX_FURNACE_TEMP=700` °C
- `MIN_FURNACE_TEMP=0` °C
- `MAX_TEMP_GRADIENT=50` °C/min
- `ALERT_TEMP_DEVIATION=10` °C

## 📈 Monitoreo

- **Logs:** `backend/logs/` (rotación automática)
- **Métricas:** Health checks cada 30s
- **Alertas:** Sistema escalonado (INFO, WARNING, CRITICAL)

## 🛠 Troubleshooting

### Error de Conexión SQL Server
```
Verificar:
1. Archivos .env en backend/config/
2. ODBC Driver 17 instalado
3. Conectividad de red a servidores SQL
```

### Error de Conexión PLC
```
Verificar:
1. IP y puerto correctos en .env
2. PLC encendido y en red
3. Firewall permite puerto 502
```

### Error de Gemini API
```
Verificar:
1. GOOGLE_API_KEY válida en .env
2. Cuota de API disponible
3. Modelo gemini-2.0-flash-exp disponible
```

## 📞 Soporte

Para problemas técnicos, revisar:
1. Logs en `logs/system.log`
2. Logs específicos de agentes
3. Documentación de API: http://localhost:8000/docs

## 📝 Licencia

Propietario - AGP GROUP © 2025

---

**Desarrollado por:** Juan Martínez  
**Fecha:** 2025  
**Versión:** 1.0.0
