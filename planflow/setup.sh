#!/bin/bash

# PlanFlow Setup Script
# Automated setup for Linux/Mac

set -e

echo "🚀 PlanFlow - Setup Automático"
echo "================================"
echo ""

# Check if Python is installed
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 não está instalado!"
    echo "Por favor, instala o Python 3.8+ primeiro."
    exit 1
fi

echo "✅ Python encontrado: $(python3 --version)"

# Check if Node.js is installed
if ! command -v node &> /dev/null; then
    echo "❌ Node.js não está instalado!"
    echo "Por favor, instala o Node.js 18+ primeiro."
    exit 1
fi

echo "✅ Node.js encontrado: $(node --version)"
echo ""

# Backend setup
echo "📦 A configurar Backend (FastAPI)..."
cd backend

# Create virtual environment
if [ ! -d "venv" ]; then
    python3 -m venv venv
    echo "✅ Ambiente virtual criado"
fi

# Activate virtual environment
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

echo "✅ Backend configurado com sucesso!"
echo ""

# Frontend setup
cd ../frontend

echo "📦 A configurar Frontend (React + Vite)..."
npm install

echo "✅ Frontend configurado com sucesso!"
echo ""

# Final instructions
echo "================================"
echo "✅ Setup Completo!"
echo ""
echo "🎯 Como rodar o PlanFlow:"
echo ""
echo "Terminal 1 (Backend):"
echo "  cd planflow/backend"
echo "  source venv/bin/activate"
echo "  uvicorn app.main:app --reload"
echo ""
echo "Terminal 2 (Frontend):"
echo "  cd planflow/frontend"
echo "  npm run dev"
echo ""
echo "Depois abre: http://localhost:5173"
echo ""
echo "🎉 Bom trabalho!"
