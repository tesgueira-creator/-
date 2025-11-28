# XENODATA Scraper v2.0

**Enterprise-grade web scraper with AI-free text analysis and UFO report parsing.**

## 📁 Project Structure

```
xenodata-scraper/
├── main.py                 # Main CLI entry point
├── config.py               # Configuration settings
├── models.py               # Data models
├── setup_paths.py          # Module path aliases (backward compatibility)
├── sources.json            # Source configurations
├── requirements.txt        # Python dependencies
│
├── src/                    # Source packages
│   ├── core/               # Core scraping modules
│   │   ├── core.py         # URL scraping functions
│   │   ├── crawler.py      # Site crawling logic
│   │   ├── engine.py       # Advanced scraping engine
│   │   ├── image_scraper.py
│   │   ├── intelligent_scraper.py
│   │   └── unified_scraper.py
│   │
│   ├── api/                # Web API modules
│   │   ├── web_server.py   # Flask web server
│   │   ├── api_docs.py     # OpenAPI documentation
│   │   ├── auth.py         # Authentication
│   │   └── realtime.py     # WebSocket events
│   │
│   ├── ui/                 # User interface modules
│   │   ├── terminal_ui.py  # Rich terminal interface
│   │   └── browser_automation.py
│   │
│   ├── analysis/           # Text analysis modules
│   │   ├── text_analyzer.py      # AI-free text analysis
│   │   ├── trend_analysis.py     # Trend detection
│   │   ├── related_articles.py   # Related content finder
│   │   ├── collections_manager.py
│   │   ├── advanced_filters.py
│   │   ├── search_engine.py
│   │   ├── analytics_engine.py
│   │   └── quality.py
│   │
│   └── utils/              # Utility modules
│       ├── storage.py      # Database operations
│       ├── cache.py        # Caching system
│       ├── scheduler.py    # Task scheduling
│       ├── notifications.py
│       ├── adapters.py     # UFO source adapters
│       └── ssl_solutions.py
│
├── templates/              # HTML templates (Jinja2)
├── static/                 # CSS, JS, images
├── tests/                  # Test files
├── scripts/                # Utility scripts
├── docs/                   # Documentation
└── scraped_data/           # Output data directory
```

## 🚀 Quick Start

```bash
# Interactive menu
python main.py

# Start web interface
python main.py --web

# Scrape all sources
python main.py --scrape all

# Start scheduler
python main.py --schedule
```

## 📖 Documentation

See the [docs/](docs/) folder for detailed documentation:
- [README.md](docs/README.md) - Full documentation
- [IMPROVEMENTS.md](docs/IMPROVEMENTS.md) - Recent improvements
- [NEW_FEATURES_IMPLEMENTED.md](docs/NEW_FEATURES_IMPLEMENTED.md) - Feature list

## 🔧 Configuration

Edit `config.py` for:
- Request timeouts and delays
- Database paths
- Web server settings
- Scheduler intervals

## 📊 Web Dashboard

Access at `http://localhost:5000` after running:
```bash
python main.py --web
```

Features:
- Real-time statistics
- Article browsing and search
- Source management
- Smart analysis tools

## 🧪 Testing

```bash
pytest tests/
```

## 📝 License

MIT License
