# 👽 Paranormal News Scraper 👻

Scraper automático de notícias de sites de mistérios, fenómenos paranormais e UFOs.

## 🚀 Funcionalidades

- ✅ **Fontes configuráveis** via `sources.json`
- ✅ **Crawl automático** de news sections
- ✅ **Parser inteligente** de artigos
- ✅ **Agendamento** com APScheduler
- ✅ **Armazenamento duplo**: JSON + SQLite
- ✅ **Deduplicação** automática
- ✅ **Ficheiros diários** por fonte
- ✅ **Menu interativo** ou CLI

## 📦 Instalação

```bash
# Criar ambiente virtual
python -m venv venv

# Ativar (Windows)
.\venv\Scripts\activate

# Ativar (Linux/Mac)
source venv/bin/activate

# Instalar dependências
pip install -r requirements.txt
```

## 🎮 Uso

### Menu Interativo

```bash
python main.py
```

### Linha de Comando

```bash
# Scrape todas as fontes uma vez
python main.py --standard

# Scrape URL específico
python main.py --url "https://exemplo.com/artigo"

# Iniciar scheduler (default: 30 min)
python main.py --schedule

# Scheduler com intervalo custom
python main.py --schedule --interval 60

# Ver estatísticas
python main.py --stats
```

### Scheduler Standalone

```bash
# Intervalo simples
python scheduler.py --interval 30

# Modo cron (meia em meia hora)
python scheduler.py --cron --minute "0,30"

# Executar uma vez
python scheduler.py --once
```

## ⚙️ Configuração

### sources.json

Define as fontes de notícias:

```json
[
  {
    "name": "Nome da Fonte",
    "domain": "exemplo.com",
    "list_url": "https://exemplo.com/news",
    "article_link_selector": ".article a",
    "next_page_selector": "a.next",
    "max_pages": 3,
    "enabled": true
  }
]
```

### config.py

Configurações globais:

- `REQUEST_DELAY`: Delay entre requests (rate limiting)
- `SCHEDULER_INTERVAL_MINUTES`: Intervalo default do scheduler
- `DOWNLOAD_IMAGES`: Se deve fazer download de imagens

## 📁 Estrutura de Dados

```
data/
├── output.json          # Base de dados JSON principal
├── articles.db          # Base de dados SQLite
├── json/
│   ├── unexplained-mysteries_com/
│   │   ├── 2025-11-25.json
│   │   └── 2025-11-26.json
│   └── coasttocoastam_com/
│       └── 2025-11-25.json
├── images/
│   └── {article_id}/
└── logs/
    ├── scraper.log
    └── scheduler.log
```

## 🔧 API Programática

```python
from crawler import scrape_standard_sources
from storage import save_results, search_articles
from core import scrape_url

# Scrape todas as fontes
articles = scrape_standard_sources()
save_results(articles)

# Scrape URL específico
article = scrape_url("https://exemplo.com/artigo")

# Pesquisar
results = search_articles("UFO")
```

## 📊 Estrutura de um Artigo

```json
{
  "id": "abc123def456",
  "url": "https://...",
  "domain": "exemplo.com",
  "source_name": "Nome da Fonte",
  "title": "Título do Artigo",
  "content": "Conteúdo completo...",
  "published_date": "2025-11-25",
  "author": "Nome do Autor",
  "images": [
    {"url": "https://...", "alt": "descrição"}
  ],
  "tags": ["UFO", "Paranormal"],
  "scraped_at": "2025-11-25T10:30:00"
}
```

## 🐧 Produção (Linux)

Para correr em produção, podes usar:

### Crontab

```bash
# Editar crontab
crontab -e

# Adicionar (a cada 30 min)
*/30 * * * * cd /path/to/scraper && /path/to/venv/bin/python main.py --standard >> /var/log/scraper.log 2>&1
```

### Systemd Service

```ini
# /etc/systemd/system/scraper.service
[Unit]
Description=Paranormal News Scraper
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/path/to/scraper
ExecStart=/path/to/venv/bin/python scheduler.py
Restart=always

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl enable scraper
sudo systemctl start scraper
```

## 📝 Licença

MIT
