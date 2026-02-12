#!/bin/bash
# Script de inicio para desarrollo

echo "🔧 Iniciando Sistema Autónomo de Curvado - Modo Desarrollo"
echo "============================================================"

# Verificar dependencias
echo "📦 Verificando dependencias..."

# Backend
if [ ! -d "backend/logs" ]; then
    mkdir -p backend/logs
    echo "✓ Directorio logs creado"
fi

if [ ! -f ".env" ]; then
    echo "⚠️  Archivo .env no encontrado"
    echo "   Copiando .env.example a .env..."
    cp .env.example .env
    echo "   ⚠️  IMPORTANTE: Edita .env con tus credenciales antes de continuar"
    read -p "   Presiona Enter cuando hayas configurado .env..."
fi

# Verificar archivos de configuración SQL
echo ""
echo "📊 Verificando configuración de bases de datos..."
if [ ! -d "backend/config" ]; then
    mkdir -p backend/config
fi

config_files=("datosplanta.env" "productivity.env" "SF_GASP.env" "SmartFactory.env")
missing_configs=()

for file in "${config_files[@]}"; do
    if [ ! -f "backend/config/$file" ]; then
        missing_configs+=("$file")
    fi
done

if [ ${#missing_configs[@]} -gt 0 ]; then
    echo "⚠️  Archivos de configuración SQL faltantes:"
    for file in "${missing_configs[@]}"; do
        echo "   - backend/config/$file"
    done
    echo ""
    echo "   Copia los archivos .env de DataLoader a backend/config/"
    read -p "   Presiona Enter cuando hayas copiado los archivos..."
fi

echo "✓ Configuración de BD verificada"

# Instalar dependencias Python
echo ""
echo "🐍 Instalando dependencias de Python..."
cd backend
pip install -r requirements.txt
cd ..
echo "✓ Dependencias de Python instaladas"

# Instalar dependencias Node.js
echo ""
echo "📦 Instalando dependencias de Node.js..."
cd frontend
npm install
cd ..
echo "✓ Dependencias de Node.js instaladas"

# Iniciar servicios
echo ""
echo "🚀 Iniciando servicios..."
echo ""

# Abrir terminales para backend y frontend
## Cargar .env si existe (exporta variables)
if [ -f .env ]; then
    set -a
    # shellcheck disable=SC1091
    . .env
    set +a
fi

BACKEND_PORT=${BACKEND_PORT:-8200}
VITE_PORT=${VITE_PORT:-5273}

if [ "$OS" = "Windows_NT" ]; then
    # Windows
    start cmd /k "cd backend && python -m uvicorn main:app --reload --host 0.0.0.0 --port ${BACKEND_PORT}"
    start cmd /k "cd frontend && set VITE_PORT=${VITE_PORT} && npm run dev"
else
    # Linux/Mac
    gnome-terminal -- bash -c "cd backend && python -m uvicorn main:app --reload --host 0.0.0.0 --port ${BACKEND_PORT}; exec bash"
    gnome-terminal -- bash -c "cd frontend && VITE_PORT=${VITE_PORT} npm run dev; exec bash"
fi

echo "✅ Servicios iniciados!"
echo ""
echo "📍 URLs de acceso:"
echo "   - Frontend:  http://localhost:${VITE_PORT}"
echo "   - Backend:   http://localhost:${BACKEND_PORT}"
echo "   - API Docs:  http://localhost:${BACKEND_PORT}/docs"
echo ""
echo "Para detener los servicios, cierra las ventanas de terminal."
