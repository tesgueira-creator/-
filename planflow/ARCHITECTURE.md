# 🏗️ PlanFlow - Arquitetura Técnica

## Visão Geral

**PlanFlow** é uma aplicação full-stack moderna construída com:
- **Backend**: FastAPI (Python)
- **Frontend**: React + TypeScript + Vite
- **Base de Dados**: SQLite (SQLAlchemy ORM)
- **PWA**: Progressive Web App capabilities

---

## 📊 Fluxo de Dados

```
┌─────────────┐          ┌─────────────┐          ┌─────────────┐
│   React     │  HTTP    │   FastAPI   │  ORM     │   SQLite    │
│  Frontend   │ ────────>│   Backend   │ ────────>│  Database   │
│ (Port 5173) │  Proxy   │ (Port 8000) │          │ (planflow.db)│
└─────────────┘          └─────────────┘          └─────────────┘
```

### Comunicação Frontend ↔ Backend

1. **React** faz chamada HTTP via Axios: `/api/tasks/`
2. **Vite Proxy** redireciona para: `http://localhost:8000/api/tasks/`
3. **FastAPI** recebe a request e valida com Pydantic
4. **SQLAlchemy** executa query na base de dados
5. **Resposta** volta em JSON através do mesmo caminho

---

## 🔧 Backend (FastAPI)

### Estrutura

```
backend/app/
├── database/
│   └── database.py       # Configuração SQLAlchemy
├── models/
│   ├── task.py           # Modelo da tabela Task
│   └── schemas.py        # Schemas Pydantic de validação
├── routers/
│   └── tasks.py          # Endpoints CRUD
└── main.py               # App FastAPI principal
```

### Camadas

1. **Main (main.py)**
   - Inicializa aplicação FastAPI
   - Configura CORS
   - Inclui routers
   - Cria tabelas no startup

2. **Database Layer (database/)**
   - Engine SQLAlchemy
   - SessionLocal para conexões
   - Dependency `get_db()` para injeção de sessão

3. **Models (models/)**
   - **task.py**: Modelo SQLAlchemy (tabela)
   - **schemas.py**: Schemas Pydantic (validação)

4. **Routers (routers/)**
   - Endpoints REST
   - Business logic
   - Validação automática via Pydantic

### Endpoints

| Método | URL | Função |
|--------|-----|--------|
| GET | `/api/tasks/` | Lista todas as tarefas |
| GET | `/api/tasks/{id}` | Obtém tarefa específica |
| POST | `/api/tasks/` | Cria nova tarefa |
| PUT | `/api/tasks/{id}` | Atualiza tarefa completa |
| PATCH | `/api/tasks/{id}/toggle` | Alterna estado completed |
| DELETE | `/api/tasks/{id}` | Elimina tarefa |

### Validação Automática

```python
class TaskCreate(BaseModel):
    title: str = Field(..., min_length=1, max_length=200)
    description: Optional[str] = None
    priority: str = Field(default="medium", pattern="^(low|medium|high)$")
```

FastAPI valida automaticamente:
- Tipos de dados
- Campos obrigatórios
- Padrões regex
- Limites de tamanho

---

## ⚛️ Frontend (React)

### Estrutura

```
frontend/src/
├── components/          # Componentes React
│   ├── AddTask.tsx      # Formulário de criação
│   ├── TaskItem.tsx     # Item individual
│   ├── TaskList.tsx     # Lista de tarefas
│   └── FilterButtons.tsx # Botões de filtro
├── services/
│   └── api.ts           # Cliente HTTP (Axios)
├── types/
│   └── task.ts          # Interfaces TypeScript
├── App.tsx              # Componente principal
└── App.css              # Estilos
```

### Componentes

#### 1. App.tsx (Container Principal)
- Gere estado global das tarefas
- Comunica com API
- Orquestra componentes filho
- Gere estados de loading/error

#### 2. AddTask.tsx
- Formulário controlado
- Validação no cliente
- Campos expandíveis (título, descrição, prioridade)

#### 3. TaskList.tsx
- Recebe array de tarefas
- Filtra por estado (all/active/completed)
- Ordena por prioridade
- Renderiza TaskItem para cada tarefa

#### 4. TaskItem.tsx
- Display de tarefa individual
- Checkbox para marcar como concluída
- Botões de ação (editar, eliminar)
- Visual diferente para tarefas concluídas

#### 5. FilterButtons.tsx
- Botões de filtro (Todas/Ativas/Concluídas)
- Mostra contagem de tarefas
- Destaque do filtro ativo

### Estado (State Management)

```typescript
const [tasks, setTasks] = useState<Task[]>([]);        // Lista de tarefas
const [loading, setLoading] = useState(true);          // Estado de carregamento
const [error, setError] = useState<string | null>(null); // Erros
const [filter, setFilter] = useState<TaskFilter>('all'); // Filtro ativo
const [isOnline, setIsOnline] = useState(true);        // Status backend
```

### API Service (services/api.ts)

Cliente Axios centralizado:

```typescript
export const taskAPI = {
  getAll: async (): Promise<Task[]> => { ... },
  getById: async (id: number): Promise<Task> => { ... },
  create: async (task: TaskCreate): Promise<Task> => { ... },
  update: async (id: number, task: TaskUpdate): Promise<Task> => { ... },
  delete: async (id: number): Promise<void> => { ... },
  toggleComplete: async (id: number): Promise<Task> => { ... },
};
```

---

## 🔄 Ciclo de Vida Típico

### 1. Carregar Tarefas (Startup)

```
React Component Mount
    ↓
useEffect(() => loadTasks())
    ↓
api.get('/api/tasks/')
    ↓
Vite Proxy → http://localhost:8000/api/tasks/
    ↓
FastAPI router recebe GET request
    ↓
SQLAlchemy query: db.query(Task).all()
    ↓
Resposta JSON → React
    ↓
setTasks(data)
    ↓
Re-render com tarefas
```

### 2. Criar Tarefa

```
User preenche formulário
    ↓
handleSubmit() → onAdd(taskData)
    ↓
api.post('/api/tasks/', taskData)
    ↓
FastAPI valida com Pydantic Schema
    ↓
SQLAlchemy insere na BD
    ↓
Resposta com tarefa criada
    ↓
setTasks([newTask, ...tasks])
    ↓
Re-render com nova tarefa
```

### 3. Marcar como Concluída

```
User clica checkbox
    ↓
onToggle(taskId)
    ↓
api.patch(`/api/tasks/${id}/toggle`)
    ↓
FastAPI inverte campo completed
    ↓
SQLAlchemy update + commit
    ↓
Resposta com tarefa atualizada
    ↓
setTasks(tasks.map(...))
    ↓
Re-render com estado atualizado
```

---

## 🌐 Proxy Configuration

### Problema
Frontend (port 5173) precisa comunicar com Backend (port 8000)
→ Diferentes origens causam erro CORS

### Solução 1: Proxy no Frontend (vite.config.ts)

```typescript
server: {
  proxy: {
    '/api': {
      target: 'http://127.0.0.1:8000',
      changeOrigin: true
    }
  }
}
```

Agora: `/api/tasks/` → automaticamente redireciona para `http://localhost:8000/api/tasks/`

### Solução 2: CORS no Backend (main.py)

```python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
```

---

## 💾 Base de Dados

### Schema SQLite

```sql
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title VARCHAR NOT NULL,
    description VARCHAR,
    completed BOOLEAN DEFAULT FALSE,
    priority VARCHAR DEFAULT 'medium',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP
);
```

### Modelo SQLAlchemy

```python
class Task(Base):
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String, nullable=False)
    description = Column(String, nullable=True)
    completed = Column(Boolean, default=False)
    priority = Column(String, default="medium")
    created_at = Column(DateTime, server_default=func.now())
    updated_at = Column(DateTime, onupdate=func.now())
```

### ORM vs SQL Direto

**Com SQLAlchemy (ORM):**
```python
# Criar
task = Task(title="Nova tarefa", priority="high")
db.add(task)
db.commit()

# Ler
tasks = db.query(Task).filter(Task.completed == False).all()

# Atualizar
task.completed = True
db.commit()

# Eliminar
db.delete(task)
db.commit()
```

**SQL Direto equivalente:**
```sql
-- Criar
INSERT INTO tasks (title, priority) VALUES ('Nova tarefa', 'high');

-- Ler
SELECT * FROM tasks WHERE completed = 0;

-- Atualizar
UPDATE tasks SET completed = 1 WHERE id = 1;

-- Eliminar
DELETE FROM tasks WHERE id = 1;
```

---

## 📱 PWA (Progressive Web App)

### Configuração (vite.config.ts)

```typescript
VitePWA({
  registerType: 'autoUpdate',
  manifest: {
    name: 'PlanFlow',
    short_name: 'PlanFlow',
    theme_color: '#ffffff',
    icons: [/* ... */]
  },
  workbox: {
    runtimeCaching: [/* cache strategies */]
  }
})
```

### Funcionalidades PWA

1. **Instalável**: Pode ser instalado como app nativa
2. **Offline**: Cache automático de assets
3. **Updates Automáticos**: Service Worker atualiza em background
4. **Performance**: Assets em cache = carregamento instantâneo

---

## 🚀 Performance

### Backend
- **FastAPI**: Um dos frameworks Python mais rápidos
- **Async I/O**: Suporta operações assíncronas
- **Pydantic**: Validação em C (rápida)
- **SQLite**: Local, sem latência de rede

### Frontend
- **Vite**: Build ultra-rápido com ESBuild
- **Code Splitting**: Carrega apenas código necessário
- **HMR**: Hot Module Replacement (desenvolvimento)
- **Tree Shaking**: Remove código não usado

---

## 🔐 Segurança

### Backend
- ✅ Validação automática de inputs (Pydantic)
- ✅ SQL Injection protection (SQLAlchemy ORM)
- ✅ CORS configurado
- ⚠️ Falta: Autenticação/Autorização (próxima versão)

### Frontend
- ✅ TypeScript (type safety)
- ✅ Input validation
- ✅ XSS protection (React escapa por padrão)

---

## 🧪 Testing

### Backend (Recomendado)
```bash
pytest tests/
```

### Frontend (Recomendado)
```bash
npm run test
```

### Manual Testing
```bash
# Backend
curl http://localhost:8000/api/tasks/

# Frontend
# Abre http://localhost:5173 no browser
```

---

## 📈 Escalabilidade

### Atual (MVP)
- SQLite (single file)
- Sem autenticação
- Single server

### Próximos Passos
1. **Base de Dados**: SQLite → PostgreSQL/MySQL
2. **Autenticação**: JWT tokens
3. **Cache**: Redis
4. **Deploy**: Docker + Nginx
5. **CI/CD**: GitHub Actions

---

## 🎓 Conceitos Principais

### REST API
- **GET**: Ler recursos
- **POST**: Criar novos recursos
- **PUT**: Atualizar recurso completo
- **PATCH**: Atualizar parcialmente
- **DELETE**: Eliminar recurso

### HTTP Status Codes
- `200 OK`: Sucesso
- `201 Created`: Recurso criado
- `204 No Content`: Sucesso sem conteúdo
- `404 Not Found`: Recurso não encontrado
- `422 Unprocessable Entity`: Validação falhou

### TypeScript Types
- `interface`: Define estrutura de objetos
- `type`: Alias para tipos
- `enum`: Valores constantes
- `Promise<T>`: Operação assíncrona

---

## 🛠️ Debugging

### Backend
```python
import logging
logging.basicConfig(level=logging.DEBUG)
```

### Frontend
```typescript
console.log('Tasks:', tasks);
console.error('Error:', error);
```

### DevTools
- **Network Tab**: Ver requests HTTP
- **Console**: Logs e erros
- **React DevTools**: Inspecionar componentes

---

## 📚 Resources

### Backend
- [FastAPI Docs](https://fastapi.tiangolo.com/)
- [SQLAlchemy Docs](https://docs.sqlalchemy.org/)
- [Pydantic Docs](https://docs.pydantic.dev/)

### Frontend
- [React Docs](https://react.dev/)
- [TypeScript Handbook](https://www.typescriptlang.org/docs/)
- [Vite Docs](https://vitejs.dev/)

---

**Happy Coding! 🚀**
