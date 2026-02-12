@echo off
echo ========================================================================
echo   Limpiando cache de Python...
echo ========================================================================
echo.

REM Eliminar todos los __pycache__
for /d /r "backend" %%d in (__pycache__) do @if exist "%%d" rd /s /q "%%d"

echo Cache eliminado.
echo.

echo ========================================================================
echo   Matando procesos anteriores...
echo ========================================================================
echo.

taskkill /F /IM python.exe /T 2>nul
taskkill /F /IM node.exe /T 2>nul
timeout /t 2 /nobreak >nul

set VENV=C:\Users\smartapps\AppData\Local\anaconda3\envs\WebSmartBending
set PROJECT_DIR=%~dp0

echo.
echo ========================================================================
echo   Iniciando Backend...
echo ========================================================================
echo.

start "SmartBending Backend" cmd /k "cd /d %PROJECT_DIR% && %VENV%\python.exe -m uvicorn backend.main:app --reload --host 0.0.0.0 --port 8200"

timeout /t 3 /nobreak >nul

echo.
echo ========================================================================
echo   Iniciando Frontend...
echo ========================================================================
echo.

start "SmartBending Frontend" cmd /k "cd /d %PROJECT_DIR%\frontend && npm run dev"

echo.
echo ========================================================================
echo   Sistema iniciado correctamente!
echo ========================================================================
echo.
echo URLs de acceso:
echo   - Frontend:  http://192.168.2.112:5273
echo   - Backend:   http://192.168.2.112:8200
echo   - API Docs:  http://192.168.2.112:8200/docs
echo.
pause
