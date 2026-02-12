@echo off
REM Script de inicio para desarrollo en Windows

echo ========================================================================
echo   Sistema Autonomo de Curvado - Modo Desarrollo
echo ========================================================================
echo.

REM Iniciar servicios
echo.
echo ========================================================================
echo   Iniciando servicios...
echo ========================================================================
echo.

REM Ruta al entorno virtual
set VENV=C:\Users\smartapps\AppData\Local\anaconda3\envs\WebSmartBending

REM Obtener la ruta del directorio del proyecto
set PROJECT_DIR=%~dp0

REM Iniciar backend en nueva ventana usando el python del venv
start "SmartBending Backend" cmd /k ^
"cd /d %PROJECT_DIR% && %VENV%\python.exe -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8200"

REM Esperar 3 segundos
timeout /t 3 /nobreak >nul

REM Iniciar frontend en nueva ventana
start "SmartBending Frontend" cmd /k "cd /d %PROJECT_DIR%\frontend && npm install && npm run dev"

echo.
echo ========================================================================
echo   Servicios iniciados!
echo ========================================================================
echo.
echo URLs de acceso:
echo   - Frontend:  http://192.168.2.112:5273
echo   - Backend:   http://192.168.2.112:8200
echo   - API Docs:  http://192.168.2.112:8200/docs
echo.
echo Para detener los servicios, cierra las ventanas de terminal.
echo.
pause
