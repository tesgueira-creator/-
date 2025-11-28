# 🛸 XENODATA - Advanced Multi-Source Web Scraper v2.0

<div align="center">

```
  ██╗  ██╗███████╗███╗   ██╗ ██████╗ ██████╗  █████╗ ████████╗ █████╗ 
  ╚██╗██╔╝██╔════╝████╗  ██║██╔═══██╗██╔══██╗██╔══██╗╚══██╔══╝██╔══██╗
   ╚███╔╝ █████╗  ██╔██╗ ██║██║   ██║██║  ██║███████║   ██║   ███████║
   ██╔██╗ ██╔══╝  ██║╚██╗██║██║   ██║██║  ██║██╔══██║   ██║   ██╔══██║
  ██╔╝ ██╗███████╗██║ ╚████║╚██████╔╝██████╔╝██║  ██║   ██║   ██║  ██║
  ╚═╝  ╚═╝╚══════╝╚═╝  ╚═══╝ ╚═════╝ ╚═════╝ ╚═╝  ╚═╝   ╚═╝   ╚═╝  ╚═╝
```

**Enterprise-grade data collection platform for UFO reports and paranormal news**

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

</div>

---

## ✨ Features

### 🔧 Intelligent Scraping Engine
- **Async Operations** - Concurrent requests with configurable limits
- **Circuit Breaker Pattern** - Automatic failure recovery
- **Rate Limiting** - Per-domain request throttling
- **User-Agent Rotation** - Reduced detection
- **Retry Logic** - Exponential backoff on failures

### 🛸 UFO Report Parsing
- **MUFON Integration** - Case numbers, locations, descriptions
- **NUFORC Database** - Sighting reports with shapes, durations
- **Automatic Categorization** - Shape, date, location extraction

### 🖥️ Multiple Interfaces
- **Advanced CMD Menu** - 6-section hierarchical menu system
- **DeepShell Terminal** - Command-line interface with real-time feedback
- **Web Dashboard** - Professional Bootstrap 5 dark theme UI
- **REST API** - Programmatic access to all features

### 📊 Data Management
- **Multiple Storage Formats** - JSON, SQLite, daily files
- **Full-text Search** - Find articles across all sources
- **Export Options** - JSON, CSV, filtered exports
- **Organized Structure** - By source, by date

---

## 🚀 Quick Start

### Installation

```bash
# Clone or download the project
cd scraper

# Install dependencies
pip install -r requirements.txt
```

### Run Interactive Menu

```bash
python main.py
```

### Start Web Dashboard

```bash
python main.py --web
# Opens http://localhost:5000
```

### DeepShell Terminal

```bash
python main.py --terminal
```

---

## 📖 Usage

### Command Line Options

```bash
python main.py                     # Interactive menu
python main.py --web               # Start web interface
python main.py --terminal          # DeepShell terminal mode
python main.py --scrape all        # Scrape all sources
python main.py --scrape ufo        # Scrape UFO sources only
python main.py --scrape news       # Scrape news sources only
python main.py --schedule          # Start scheduler (30 min default)
python main.py --schedule -i 60    # Scheduler every 60 minutes
python main.py --url <url>         # Scrape specific URL
python main.py --stats             # Show statistics
python main.py --insecure          # Disable SSL verification
```

### Interactive Menu Structure

```
╭──────────────────────────────────────╮
│             MAIN MENU                │
╰──────────────────────────────────────╯

  [1] Quick Scrape Operations
      → Scrape All, UFO Only, News Only, Specific Source, Custom URL

  [2] Scheduled & Automated Tasks
      → Start Scheduler, Configure, Status, One-time Run

  [3] Data Management
      → Recent Articles, Search, Browse by Source, UFO Reports, Export

  [4] Configuration & Settings
      → View/Add/Edit Sources, Toggle, Scraping Settings

  [5] Monitoring & Logs
      → Live Stats, View Logs, Error Log, Session History

  [6] Advanced Tools
      → Web Interface, DeepShell Terminal, Database Ops, Test Connection

  [0] Exit
```

### DeepShell Commands

```
xenodata@shell:~$ help

Commands:
  scrape all      - Scrape all sources
  scrape ufo      - Scrape UFO sources
  status          - Show system status
  stats           - Show statistics
  sources         - List sources
  clear           - Clear screen
  exit            - Return to menu
```

---

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    XENODATA v2.0                            │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │   main.py   │  │ web_server  │  │ terminal_ui │         │
│  │  CMD Menu   │  │  Dashboard  │  │  DeepShell  │         │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘         │
│         │                │                │                 │
│  ┌──────┴────────────────┴────────────────┴──────┐         │
│  │                 engine.py                      │         │
│  │  • Async Scraping    • Circuit Breaker        │         │
│  │  • Rate Limiting     • User-Agent Rotation    │         │
│  └──────────────────────┬────────────────────────┘         │
│                         │                                   │
│  ┌──────────────────────┴────────────────────────┐         │
│  │                adapters.py                     │         │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐       │         │
│  │  │  MUFON  │  │ NUFORC  │  │  News   │       │         │
│  │  │ Adapter │  │ Adapter │  │ Adapter │       │         │
│  │  └─────────┘  └─────────┘  └─────────┘       │         │
│  └───────────────────────────────────────────────┘         │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │  models.py  │  │  config.py  │  │ storage.py  │         │
│  │ Data Types  │  │  Settings   │  │  Database   │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

---

## 📁 Project Structure

```
scraper/
├── main.py              # Main entry point with CLI & menu
├── config.py            # Configuration settings
├── models.py            # Data classes & type definitions
├── engine.py            # Async scraping engine
├── adapters.py          # Source-specific adapters
├── terminal_ui.py       # Rich terminal interface
├── web_server.py        # Flask web server
├── core.py              # Article extraction logic
├── crawler.py           # Multi-source crawler
├── storage.py           # Data persistence
├── scheduler.py         # Task scheduling
├── sources.json         # Source configurations
├── requirements.txt     # Python dependencies
├── README.md            # This file
├── REPORT.md            # Test reports
│
├── templates/           # Web templates
│   ├── base.html        # Bootstrap 5 dark theme
│   ├── dashboard.html   # Real-time statistics
│   ├── sources.html     # Source management
│   ├── logs.html        # Log viewer
│   ├── reports.html     # UFO reports browser
│   └── terminal.html    # Web-based terminal
│
└── data/                # Data storage
    ├── output.json      # Combined articles
    ├── articles.db      # SQLite database
    ├── json/            # Daily JSON files
    │   └── <domain>/
    │       └── <date>.json
    ├── images/          # Downloaded images
    └── logs/            # Log files
```

---

## ⚙️ Configuration

### Key Settings (config.py)

```python
# Scraping
REQUEST_TIMEOUT = 30
MIN_DELAY_BETWEEN_REQUESTS = 1
MAX_DELAY_BETWEEN_REQUESTS = 3
MAX_RETRIES = 3

# Async Engine
ASYNC_ENABLED = True
MAX_CONCURRENT_REQUESTS = 10

# Circuit Breaker
CIRCUIT_BREAKER_THRESHOLD = 5
CIRCUIT_BREAKER_TIMEOUT = 300

# Web Server
WEB_SERVER_HOST = "127.0.0.1"
WEB_SERVER_PORT = 5000
```

### Adding Sources (sources.json)

```json
{
  "name": "Example Source",
  "enabled": true,
  "list_url": "https://example.com/news",
  "article_link_selector": "h2 a, .post-title a",
  "max_pages": 3,
  "pagination_pattern": "?page={page}"
}
```

---

## 🛸 UFO Sources

### MUFON (Mutual UFO Network)
- Latest sighting reports
- Case numbers and descriptions
- Location data (city, state, country)
- Shape classifications

### NUFORC (National UFO Reporting Center)
- Historical database access
- Date/time of sightings
- Duration and shape data
- Witness descriptions

---

## 📊 Web Dashboard

The web interface includes:

- **Dashboard**: Real-time statistics with Chart.js visualizations
- **Sources**: Manage scraping sources (add, edit, toggle)
- **Logs**: View system logs with filtering
- **Reports**: Browse UFO reports with search/filter
- **Terminal**: Web-based DeepShell access

Access at: `http://localhost:5000`

---

## 🔒 Security

- SSL/TLS verification (with fallback option)
- Rate limiting prevents abuse
- Input sanitization
- No sensitive data stored in plain text

---

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

---

## 📝 License

MIT License - See LICENSE file for details.

---

## 🙏 Acknowledgments

- MUFON for UFO sighting data
- NUFORC for their public database
- The paranormal news community

---

<div align="center">

**XENODATA v2.0** - *"Data from Beyond"* 🛸

</div>
