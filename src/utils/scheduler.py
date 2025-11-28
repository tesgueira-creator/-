"""
Agendador de tarefas - corre o scraper automaticamente.
"""

import logging
import sys
from datetime import datetime
from pathlib import Path

from apscheduler.schedulers.blocking import BlockingScheduler
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.interval import IntervalTrigger

# Add project root to path
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from config import SCHEDULER_INTERVAL_MINUTES, LOGS_DIR
from src.core.crawler import scrape_standard_sources
from src.utils.storage import save_results, log_scrape_run

# Configurar logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(LOGS_DIR / "scheduler.log", encoding="utf-8"),
    ],
)
logger = logging.getLogger(__name__)


def scheduled_scrape_job():
    """Job de scraping agendado."""
    logger.info("=" * 60)
    logger.info(f"SCRAPE AGENDADO INICIADO - {datetime.now().isoformat()}")
    logger.info("=" * 60)

    try:
        # Executar scrape
        articles = scrape_standard_sources()

        if articles:
            # Guardar resultados
            stats = save_results(articles)

            logger.info("✔ Scrape concluído com sucesso!")
            logger.info(f"  - Artigos encontrados: {len(articles)}")
            logger.info(f"  - Novos em JSON: {stats['json_new']}")
            logger.info(f"  - Novos em SQLite: {stats['db_new']}")

            # Registar no histórico
            log_scrape_run(
                source_name="all_sources",
                articles_found=len(articles),
                articles_new=stats["json_new"],
                status="success",
            )
        else:
            logger.info("Nenhum artigo novo encontrado")
            log_scrape_run("all_sources", 0, 0, "success")

    except Exception as e:
        logger.error(f"✖ Erro no scrape agendado: {e}")
        log_scrape_run("all_sources", 0, 0, "error", str(e))

    logger.info("=" * 60)


def run_scheduler_blocking(interval_minutes: int = None):
    """
    Corre o scheduler em modo blocking (para uso standalone).
    O processo fica a correr até ser interrompido.
    """
    interval = interval_minutes or SCHEDULER_INTERVAL_MINUTES

    scheduler = BlockingScheduler()

    # Adicionar job com intervalo
    scheduler.add_job(
        scheduled_scrape_job,
        IntervalTrigger(minutes=interval),
        id="scrape_job",
        name="Scrape Standard Sources",
        replace_existing=True,
    )

    logger.info(f"Scheduler iniciado - intervalo: {interval} minutos")
    logger.info("Pressiona Ctrl+C para parar")
    logger.info(f"Próxima execução em {interval} minutos")

    # Executar imediatamente na primeira vez
    logger.info("Executando primeira run imediatamente...")
    scheduled_scrape_job()

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler parado pelo utilizador")
        scheduler.shutdown()


def run_scheduler_cron(hour: str = "*", minute: str = "0,30"):
    """
    Corre o scheduler com expressão tipo cron.

    Args:
        hour: Hora (ex: "*" para todas, "9-18" para horário de trabalho)
        minute: Minuto (ex: "0,30" para meia em meia hora, "*/15" para cada 15 min)
    """
    scheduler = BlockingScheduler()

    scheduler.add_job(
        scheduled_scrape_job,
        CronTrigger(hour=hour, minute=minute),
        id="scrape_job_cron",
        name="Scrape Standard Sources (Cron)",
        replace_existing=True,
    )

    logger.info(f"Scheduler cron iniciado - hour='{hour}', minute='{minute}'")
    logger.info("Pressiona Ctrl+C para parar")

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("Scheduler parado")
        scheduler.shutdown()


def get_background_scheduler(interval_minutes: int = None) -> BackgroundScheduler:
    """
    Retorna um scheduler em background (não bloqueia).
    Útil para integrar com outras aplicações.
    """
    interval = interval_minutes or SCHEDULER_INTERVAL_MINUTES

    scheduler = BackgroundScheduler()

    scheduler.add_job(
        scheduled_scrape_job,
        IntervalTrigger(minutes=interval),
        id="scrape_job_bg",
        name="Scrape Standard Sources (Background)",
        replace_existing=True,
    )

    return scheduler


# =============================================================================
# CLI para o scheduler
# =============================================================================

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Scheduler do Scraper")
    parser.add_argument(
        "--interval",
        "-i",
        type=int,
        default=SCHEDULER_INTERVAL_MINUTES,
        help=f"Intervalo em minutos (default: {SCHEDULER_INTERVAL_MINUTES})",
    )
    parser.add_argument(
        "--cron", action="store_true", help="Usar modo cron em vez de intervalo simples"
    )
    parser.add_argument(
        "--hour", type=str, default="*", help="Hora para cron (ex: '9-18', '*')"
    )
    parser.add_argument(
        "--minute",
        type=str,
        default="0,30",
        help="Minuto para cron (ex: '0,30', '*/15')",
    )
    parser.add_argument(
        "--once", action="store_true", help="Executar apenas uma vez e sair"
    )
    parser.add_argument(
        "--insecure",
        action="store_true",
        help="Desativar verificação de TLS/SSL (verify=False) para este run",
    )

    args = parser.parse_args()

    if getattr(args, "insecure", False):
        import config as _cfg

        _cfg.VERIFY_SSL = False
        logger.warning("⚠️  TLS verification disabled (insecure mode)")

    if args.once:
        scheduled_scrape_job()
    elif args.cron:
        run_scheduler_cron(hour=args.hour, minute=args.minute)
    else:
        run_scheduler_blocking(interval_minutes=args.interval)
