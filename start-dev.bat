@echo off
REM Script de inicio para desarrollo en Windows

echo ========================================================================
echo   Sistema Autonomo de Curvado - Modo Desarrollo
echo ========================================================================
echo.

REM Verificar .env
if not exist ".env" (
    echo [!] Archivo .env no encontrado
    echo     Copiando .env.example a .env...
    copy .env.example .env
    echo.
    echo [!] IMPORTANTE: Edita .env con tus credenciales antes de continuar
    pause
)

REM Verificar directorio de logs
if not exist "backend\logs" (
    mkdir "backend\logs"
    echo [OK] Directorio logs creado
)

REM Verificar archivos de configuracion SQL
echo.
echo Verificando configuracion de bases de datos...
if not exist "backend\config" (
    mkdir "backend\config"
)

set MISSING=0
if not exist "backend\config\datosplanta.env" set MISSING=1
if not exist "backend\config\productivity.env" set MISSING=1
if not exist "backend\config\SF_GASP.env" set MISSING=1
if not exist "backend\config\SmartFactory.env" set MISSING=1

if %MISSING%==1 (
    echo.
    echo [!] Archivos de configuracion SQL faltantes en backend\config\
    echo     Copia los archivos .env de DataLoader a backend\config\
    pause
) else (
    echo [OK] Configuracion de BD verificada
)

REM Instalar dependencias Python
echo.
echo Instalando dependencias de Python...
cd backend
pip install -r requirements.txt
cd ..
echo [OK] Dependencias de Python instaladas

REM Instalar dependencias Node.js
echo.
echo Instalando dependencias de Node.js...
cd frontend
call npm install
cd ..
echo [OK] Dependencias de Node.js instaladas

REM Iniciar servicios
echo.
echo ========================================================================
echo   Iniciando servicios...
echo ========================================================================
echo.

REM Iniciar backend en nueva ventana
REM Cargar variables desde .env (si existen)
if exist ".env" (
    for /f "usebackq tokens=1* delims==" %%a in (".env") do (
        if /I "%%a"=="BACKEND_PORT" set "BACKEND_PORT=%%b"
        if /I "%%a"=="VITE_PORT" set "VITE_PORT=%%b"
    )
)

if "%BACKEND_PORT%"=="" set "BACKEND_PORT=8200"
if "%VITE_PORT%"=="" set "VITE_PORT=5273"

start "SmartBending Backend" cmd /k "python -m uvicorn backend.main:app --reload --host 0.0.0.0 --port %BACKEND_PORT%"

REM Esperar 3 segundos
timeout /t 3 /nobreak >nul

REM Iniciar frontend en nueva ventana (usa VITE_PORT si está definido)
start "SmartBending Frontend" cmd /k "cd frontend && set VITE_PORT=%VITE_PORT% && npm run dev"

echo.
echo ========================================================================
echo   Servicios iniciados!
echo ========================================================================
echo.
echo URLs de acceso:
echo   - Frontend:  http://localhost:%VITE_PORT%
echo   - Backend:   http://localhost:%BACKEND_PORT%
echo   - API Docs:  http://localhost:%BACKEND_PORT%/docs
echo.
echo Para detener los servicios, cierra las ventanas de terminal.
echo.
pause
