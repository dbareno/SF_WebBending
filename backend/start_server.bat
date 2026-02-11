@echo off
echo ====================================
echo  SmartBending AI - Backend Server
echo ====================================
echo.

cd /d "%~dp0"
cd ..

echo Instalando dependencias...
pip install fastapi uvicorn pydantic pydantic-settings python-dotenv sqlalchemy pyodbc matplotlib scipy pandas numpy

echo.
echo Iniciando servidor...
python -m backend.main

pause
