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
REM set VENV=C:\Users\PC\AgenteSmartBending
set VENV=C:\Users\jcmartinez\AgenteSmartbending

REM Iniciar backend en nueva ventana usando el python del venv
start "SmartBending Backend" cmd /k ^
"%VENV%\Scripts\python.exe -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8000"

REM Esperar 3 segundos
timeout /t 3 /nobreak >nul

REM Iniciar frontend en nueva ventana
start "SmartBending Frontend" cmd /k "cd frontend && npm run dev"

echo.
echo ========================================================================
echo   Servicios iniciados!
echo ========================================================================
echo.
echo URLs de acceso:
echo   - Frontend:  http://localhost:5173
echo   - Backend:   http://localhost:8000
echo   - API Docs:  http://localhost:8000/docs
echo.
echo Para detener los servicios, cierra las ventanas de terminal.
echo.
pause
