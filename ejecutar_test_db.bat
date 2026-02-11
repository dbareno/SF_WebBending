@echo off
REM ============================================
REM Script para ejecutar test_db_connection.py
REM ============================================

echo.
echo ========================================
echo   TEST DE CONEXION SQL SERVER
echo ========================================
echo.

REM Cambiar al directorio del proyecto
cd /d "%~dp0"

REM Verificar que Python esta instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERROR] Python no esta instalado o no esta en el PATH
    echo.
    echo Intenta con: py backend\test_db_connection.py
    pause
    exit /b 1
)

REM Ejecutar el test
echo [INFO] Ejecutando test_db_connection.py...
echo.
python backend\test_db_connection.py

echo.
echo ========================================
echo   TEST COMPLETADO
echo ========================================
echo.
pause
