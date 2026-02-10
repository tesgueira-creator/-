# 🚀 PlanFlow

**A tua vida num só lugar** - Sistema completo de gestão de tarefas com FastAPI + React

![Version](https://img.shields.io/badge/version-1.0.0-blue)
![Python](https://img.shields.io/badge/Python-3.8+-green)
![React](https://img.shields.io/badge/React-18+-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109-green)

**PlanFlow** é uma aplicação moderna de gestão de tarefas (PWA) que combina um backend robusto em FastAPI com um frontend React elegante. Perfeita para organizar a tua vida, projetos e objetivos.

---

## ✨ Características

### Backend (FastAPI)
- ✅ API RESTful completa com FastAPI
- ✅ Base de dados SQLite com SQLAlchemy ORM
- ✅ Validação automática com Pydantic
- ✅ Documentação automática (Swagger/OpenAPI)
- ✅ CORS configurado para desenvolvimento
- ✅ Operações CRUD completas para tarefas

### Frontend (React + Vite)
- ✅ Interface moderna e responsiva
- ✅ TypeScript para type safety
- ✅ Progressive Web App (PWA) ready
- ✅ Sistema de filtros (Todas/Ativas/Concluídas)
- ✅ Estatísticas em tempo real
- ✅ Prioridades de tarefas (Baixa/Média/Alta)
- ✅ Design moderno com gradientes

### Funcionalidades
- ➕ Criar tarefas com título, descrição e prioridade
- ✏️ Editar e atualizar tarefas
- ✅ Marcar tarefas como concluídas/pendentes
- 🗑️ Eliminar tarefas
- 🔍 Filtrar por estado
- 📊 Ver estatísticas e progresso
- 📱 Funciona offline (PWA)

---

## 📋 Requisitos

- **Python 3.8+**
- **Node.js 18+**
- **npm** ou **yarn**

---

## 🚀 Instalação Rápida

### Opção 1: Script Automático (Linux/Mac)

```bash
chmod +x setup.sh
./setup.sh
```

### Opção 2: Manual

#### 1. Backend Setup

```bash
cd planflow/backend

# Criar ambiente virtual
python3 -m venv venv

# Ativar ambiente virtual
source venv/bin/activate  # Linux/Mac
# ou
venv\Scripts\activate  # Windows

# Instalar dependências
pip install -r requirements.txt
```

#### 2. Frontend Setup

```bash
cd planflow/frontend

# Instalar dependências
npm install
```

---

## 🏃 Como Executar

Precisas de **2 terminais** abertos:

### Terminal 1: Backend (FastAPI)

```bash
cd planflow/backend
source venv/bin/activate  # Linux/Mac
# ou venv\Scripts\activate no Windows

uvicorn app.main:app --reload
```

O backend estará disponível em:
- API: http://127.0.0.1:8000
- Documentação: http://127.0.0.1:8000/api/docs
- ReDoc: http://127.0.0.1:8000/api/redoc

### Terminal 2: Frontend (React)

```bash
cd planflow/frontend
npm run dev
```

O frontend estará disponível em:
- App: http://localhost:5173

---

## 📂 Estrutura do Projeto

```
planflow/
├── backend/                 # Backend FastAPI
│   ├── app/
│   │   ├── database/       # Configuração da base de dados
│   │   │   └── database.py
│   │   ├── models/         # Modelos SQLAlchemy e Pydantic
│   │   │   ├── task.py     # Modelo Task (tabela)
│   │   │   └── schemas.py  # Schemas de validação
│   │   ├── routers/        # Endpoints da API
│   │   │   └── tasks.py    # CRUD de tarefas
│   │   └── main.py         # Aplicação principal
│   ├── requirements.txt
│   ├── planflow.db         # Base de dados SQLite (criada automaticamente)
│   └── venv/               # Ambiente virtual
│
└── frontend/               # Frontend React
    ├── src/
    │   ├── components/     # Componentes React
    │   │   ├── AddTask.tsx
    │   │   ├── TaskItem.tsx
    │   │   ├── TaskList.tsx
    │   │   └── FilterButtons.tsx
    │   ├── services/       # Serviços API
    │   │   └── api.ts
    │   ├── types/          # Tipos TypeScript
    │   │   └── task.ts
    │   ├── App.tsx         # Componente principal
    │   ├── App.css         # Estilos
    │   └── main.tsx
    ├── vite.config.ts      # Configuração Vite (Proxy + PWA)
    └── package.json
```

---

## 🔌 API Endpoints

### Tarefas (Tasks)

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/api/tasks/` | Lista todas as tarefas |
| `GET` | `/api/tasks/{id}` | Obtém uma tarefa específica |
| `POST` | `/api/tasks/` | Cria uma nova tarefa |
| `PUT` | `/api/tasks/{id}` | Atualiza uma tarefa |
| `DELETE` | `/api/tasks/{id}` | Elimina uma tarefa |
| `PATCH` | `/api/tasks/{id}/toggle` | Alterna estado de conclusão |

### Health Check

| Método | Endpoint | Descrição |
|--------|----------|-----------|
| `GET` | `/` | Status geral da API |
| `GET` | `/api/health` | Health check detalhado |

**Exemplo de Criar Tarefa:**

```bash
curl -X POST "http://127.0.0.1:8000/api/tasks/" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Aprender FastAPI",
    "description": "Estudar a documentação oficial",
    "priority": "high",
    "completed": false
  }'
```

---

## 🛠️ Tecnologias Utilizadas

### Backend
- **FastAPI** - Framework web moderno e rápido
- **SQLAlchemy** - ORM para base de dados
- **Pydantic** - Validação de dados
- **Uvicorn** - ASGI server

### Frontend
- **React 18** - Biblioteca UI
- **TypeScript** - Type safety
- **Vite** - Build tool ultra-rápido
- **Axios** - Cliente HTTP
- **vite-plugin-pwa** - Progressive Web App

---

## 🎨 Funcionalidades Principais

### 1. Adicionar Tarefas
- Formulário intuitivo
- Campos: título, descrição, prioridade
- Validação em tempo real

### 2. Gestão de Tarefas
- Marcar como concluída com checkbox
- Editar tarefas existentes
- Eliminar tarefas (com confirmação)

### 3. Filtros
- **Todas**: Ver todas as tarefas
- **Ativas**: Apenas tarefas pendentes
- **Concluídas**: Apenas tarefas finalizadas

### 4. Estatísticas
- Total de tarefas
- Tarefas ativas
- Tarefas concluídas
- Percentagem de progresso

### 5. PWA (Progressive Web App)
- Instalável no dispositivo
- Funciona offline
- Cache automático

---

## 🔧 Configuração

### Proxy Frontend → Backend

O proxy está configurado no `vite.config.ts`:

```typescript
server: {
  proxy: {
    '/api': {
      target: 'http://127.0.0.1:8000',
      changeOrigin: true,
      secure: false,
    }
  }
}
```

Todas as chamadas para `/api/*` no frontend são redirecionadas para o backend.

### CORS

O backend permite requisições do frontend (configurado no `main.py`):

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## 📱 PWA - Instalação

1. Acede à aplicação no browser (Chrome/Edge)
2. Clica no ícone de instalação na barra de endereços
3. Confirma a instalação
4. A aplicação aparece como app nativa!

---

## 🐛 Troubleshooting

### Backend não inicia?
- Verifica se o Python 3.8+ está instalado
- Confirma que estás dentro do `venv`
- Reinstala dependências: `pip install -r requirements.txt`

### Frontend não conecta ao backend?
- Verifica se o backend está a correr na porta 8000
- Verifica a configuração do proxy no `vite.config.ts`
- Abre as DevTools do browser e vê erros no console

### Erro de CORS?
- Verifica se o frontend está na porta 5173
- Confirma a configuração do CORS no `backend/app/main.py`

---

## 🚀 Próximos Passos

Possíveis melhorias futuras:

- [ ] Sistema de autenticação (login/register)
- [ ] Múltiplos utilizadores
- [ ] Tags e categorias
- [ ] Data de vencimento
- [ ] Notificações push
- [ ] Modo escuro
- [ ] Exportar tarefas (JSON/CSV)
- [ ] Sincronização em cloud
- [ ] Módulo de notas
- [ ] Módulo de calendário

---

## 📄 Licença

Este projeto é open-source e está disponível para uso pessoal e educacional.

---

## 👨‍💻 Desenvolvimento

Desenvolvido com ❤️ usando FastAPI e React.

**Stack:**
- Backend: FastAPI + SQLAlchemy + SQLite
- Frontend: React + TypeScript + Vite
- Styling: Custom CSS com gradientes modernos
- PWA: Vite Plugin PWA

---

## 🤝 Contribuir

Contribuições são bem-vindas! Sente-te à vontade para:

1. Fazer fork do projeto
2. Criar uma branch (`git checkout -b feature/nova-funcionalidade`)
3. Commit das alterações (`git commit -m 'Adiciona nova funcionalidade'`)
4. Push para a branch (`git push origin feature/nova-funcionalidade`)
5. Abrir um Pull Request

---

## 📞 Suporte

Se tiveres dúvidas ou problemas:
1. Verifica a secção de Troubleshooting
2. Vê a documentação da API em `/api/docs`
3. Abre uma issue no repositório

---

**PlanFlow** - Transforma a forma como organizas a tua vida! 🚀✨
