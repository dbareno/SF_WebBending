@echo off
echo ========================================================================
echo   Limpiando cache de Python y matando procesos anteriores...
echo ========================================================================
echo.

REM Eliminar todos los __pycache__
for /d /r "backend" %%d in (__pycache__) do @if exist "%%d" rd /s /q "%%d"

timeout /t 2 /nobreak >nul

set VENV=C:\Users\smartapps\AppData\Local\anaconda3\envs\WebSmartBending
set PROJECT_DIR=%~dp0

echo.
echo ========================================================================
echo   Iniciando Backend en entorno DEV (Puerto 3900)...
echo ========================================================================
echo.

start "SmartBending Backend DEV" cmd /k "cd /d %PROJECT_DIR% && %VENV%\python.exe -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 3900"

timeout /t 3 /nobreak >nul

echo.
echo ========================================================================
echo   Iniciando Frontend en entorno DEV (Puerto 8900)...
echo ========================================================================
echo.

REM Las variables de entorno son inyectadas para Vite y Axios
start "SmartBending Frontend DEV" cmd /k "cd /d %PROJECT_DIR%\frontend && set VITE_PORT=8900&& set VITE_API_BASE_URL=http://192.168.2.112:3900&& npm run dev"

echo.
echo ========================================================================
echo   Entorno Developer iniciado correctamente!
echo ========================================================================
echo.
echo URLs de acceso:
echo   - Frontend:  http://localhost:8900  (o http://192.168.2.112:8900)
echo   - Backend:   http://localhost:3900
echo   - API Docs:  http://localhost:3900/docs
echo.
pause
