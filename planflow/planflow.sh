#!/bin/bash

# PlanFlow - Comandos Úteis
# Script de atalhos para desenvolvimento

# Cores para output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
RED='\033[0;31m'
NC='\033[0m' # No Color

print_header() {
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
    echo -e "${GREEN}$1${NC}"
    echo -e "${BLUE}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
}

# Função para iniciar backend
start_backend() {
    print_header "🚀 Iniciando Backend"
    cd backend
    source venv/bin/activate
    uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
}

# Função para iniciar frontend
start_frontend() {
    print_header "⚛️ Iniciando Frontend"
    cd frontend
    npm run dev
}

# Função para instalar dependências
install_deps() {
    print_header "📦 Instalando Dependências"

    echo -e "${GREEN}Backend...${NC}"
    cd backend
    source venv/bin/activate
    pip install -r requirements.txt
    cd ..

    echo -e "${GREEN}Frontend...${NC}"
    cd frontend
    npm install
    cd ..

    echo -e "${GREEN}✅ Dependências instaladas!${NC}"
}

# Função para limpar cache e rebuildar
clean() {
    print_header "🧹 Limpando Cache"

    # Backend
    find backend -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
    rm -f backend/*.db

    # Frontend
    rm -rf frontend/node_modules
    rm -rf frontend/dist

    echo -e "${GREEN}✅ Cache limpo!${NC}"
}

# Função para testar API
test_api() {
    print_header "🧪 Testando API"

    echo -e "${GREEN}Health Check:${NC}"
    curl -s http://localhost:8000/ | python3 -m json.tool

    echo -e "\n${GREEN}Listar Tarefas:${NC}"
    curl -s http://localhost:8000/api/tasks/ | python3 -m json.tool
}

# Menu principal
show_menu() {
    clear
    echo -e "${BLUE}"
    echo "╔════════════════════════════════════╗"
    echo "║       🚀 PlanFlow - Menu          ║"
    echo "╚════════════════════════════════════╝"
    echo -e "${NC}"
    echo "1. 🚀 Iniciar Backend"
    echo "2. ⚛️  Iniciar Frontend"
    echo "3. 📦 Instalar Dependências"
    echo "4. 🧹 Limpar Cache"
    echo "5. 🧪 Testar API"
    echo "6. 📚 Ver Documentação"
    echo "7. 🚪 Sair"
    echo ""
    read -p "Escolhe uma opção [1-7]: " choice
}

# Loop do menu
while true; do
    show_menu

    case $choice in
        1)
            start_backend
            ;;
        2)
            start_frontend
            ;;
        3)
            install_deps
            read -p "Pressiona Enter para continuar..."
            ;;
        4)
            clean
            read -p "Pressiona Enter para continuar..."
            ;;
        5)
            test_api
            read -p "Pressiona Enter para continuar..."
            ;;
        6)
            cat README.md
            read -p "Pressiona Enter para continuar..."
            ;;
        7)
            echo -e "${GREEN}Até breve! 👋${NC}"
            exit 0
            ;;
        *)
            echo -e "${RED}Opção inválida!${NC}"
            sleep 2
            ;;
    esac
done
