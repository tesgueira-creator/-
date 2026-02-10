# 🚀 PlanFlow - Guia Rápido de Início

## Início Rápido (3 Passos)

### 1️⃣ Instalar Dependências

**Backend:**
```bash
cd planflow/backend
python3 -m venv venv
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
```

**Frontend:**
```bash
cd planflow/frontend
npm install
```

### 2️⃣ Executar (2 Terminais)

**Terminal 1 - Backend:**
```bash
cd planflow/backend
source venv/bin/activate
uvicorn app.main:app --reload
```

**Terminal 2 - Frontend:**
```bash
cd planflow/frontend
npm run dev
```

### 3️⃣ Aceder

Abre o browser em: **http://localhost:5173**

---

## ✅ Verificar se está a funcionar

1. **Backend**: Abre http://127.0.0.1:8000 - deves ver:
   ```json
   {
     "message": "PlanFlow Backend está a funcionar! 🚀",
     "status": "online",
     "version": "1.0.0"
   }
   ```

2. **API Docs**: Abre http://127.0.0.1:8000/api/docs - deves ver a interface Swagger

3. **Frontend**: Abre http://localhost:5173 - deves ver a interface do PlanFlow

---

## 🎯 Primeiro Uso

1. ➕ Clica em "Nova Tarefa"
2. ✍️ Escreve um título (ex: "Configurar PlanFlow")
3. 📝 (Opcional) Adiciona descrição
4. 🎨 (Opcional) Escolhe prioridade
5. ✅ Clica em "Adicionar Tarefa"
6. 🎉 A tua primeira tarefa foi criada!

---

## 🔍 Testar a API Manualmente

**Criar uma tarefa:**
```bash
curl -X POST "http://127.0.0.1:8000/api/tasks/" \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Teste via CURL",
    "description": "Tarefa criada pela API",
    "priority": "high"
  }'
```

**Listar tarefas:**
```bash
curl http://127.0.0.1:8000/api/tasks/
```

---

## 🛑 Parar os Servidores

- Pressiona `Ctrl + C` em cada terminal

---

## 📱 Instalar como PWA

1. No Chrome/Edge, clica no ícone de instalação (⊕) na barra de endereços
2. Clica em "Instalar"
3. A app aparece como aplicação nativa!

---

## ❓ Problemas Comuns

**"Backend Offline" no frontend?**
- Verifica se o backend está a correr na porta 8000
- Confirma que não há erros no terminal do backend

**Erro ao instalar dependências Python?**
```bash
pip install --upgrade pip
pip install -r requirements.txt --no-cache-dir
```

**Erro ao instalar dependências npm?**
```bash
rm -rf node_modules package-lock.json
npm install
```

---

## 🎓 Próximos Passos

Agora que tens o PlanFlow a funcionar:

1. ✅ Experimenta adicionar várias tarefas
2. ✅ Marca algumas como concluídas
3. ✅ Filtra por "Ativas" e "Concluídas"
4. ✅ Verifica as estatísticas
5. ✅ Edita ou elimina tarefas
6. ✅ Instala como PWA no teu dispositivo

---

**Bom trabalho! 🚀**

Vê o README.md completo para mais informações sobre a arquitetura e funcionalidades avançadas.
