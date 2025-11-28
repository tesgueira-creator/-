"""
Crawler para news sections - recolhe links de artigos das páginas de listagem.
Enhanced with anti-bot detection, link filtering, and pattern matching.
"""

import json
import logging
import re
import sys
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin

# Add project root to path for imports
_project_root = Path(__file__).parent.parent.parent
if str(_project_root) not in sys.path:
    sys.path.insert(0, str(_project_root))

from src.core.core import fetch_html, soup_from_html, scrape_url, extract_domain
from config import SOURCES_FILE

logger = logging.getLogger(__name__)


def collect_article_links(
    list_url: str,
    link_selector: str,
    next_page_selector: Optional[str] = None,
    max_pages: int = 1,
    article_pattern: Optional[str] = None,
    link_filter_pattern: Optional[str] = None,
    link_filter_exclude: bool = False,
    allow_external_links: bool = False,
    anti_bot: bool = False,
    request_delay: float = None,
    verify_ssl: bool = True,
) -> list[str]:
    """
    Recolhe links de artigos de uma ou mais páginas de listagem.

    Args:
        list_url: URL da página de listagem inicial
        link_selector: Seletor CSS para os links de artigos
        next_page_selector: Seletor CSS para o link "próxima página"
        max_pages: Número máximo de páginas a percorrer
        article_pattern: Regex pattern that article URLs should match
        link_filter_pattern: Regex pattern for filtering links
        link_filter_exclude: If True, exclude links matching pattern
        allow_external_links: If True, allow links to external domains
        anti_bot: Use enhanced browser headers for WAF bypass
        request_delay: Custom delay between requests
        verify_ssl: Whether to verify SSL certificates

    Returns:
        Lista de URLs de artigos (sem duplicados)
    """
    urls = []
    current = list_url

    for page_num in range(max_pages):
        logger.info(f"  Página {page_num + 1}/{max_pages}: {current}")

        try:
            html = fetch_html(
                current,
                anti_bot=anti_bot,
                request_delay=request_delay,
                verify=verify_ssl,
            )
            soup = soup_from_html(html)
        except Exception as e:
            logger.error(f"  Erro ao carregar página: {e}")
            break

        # Extrair links de artigos
        page_links = 0
        for a in soup.select(link_selector):
            href = a.get("href")
            if href:
                full_url = urljoin(current, href)

                # Apply article pattern filter if specified
                if article_pattern:
                    if not re.search(article_pattern, full_url):
                        continue

                # Apply link filter pattern if specified
                if link_filter_pattern:
                    matches = bool(
                        re.search(link_filter_pattern, full_url, re.IGNORECASE)
                    )
                    if link_filter_exclude and matches:
                        continue  # Exclude matching links
                    elif not link_filter_exclude and not matches:
                        continue  # Include only matching links

                # Standard article URL validation
                if is_article_url(
                    full_url, current, allow_external=allow_external_links
                ):
                    urls.append(full_url)
                    page_links += 1

        logger.info(f"    → {page_links} links encontrados")

        # Procurar próxima página
        if page_num < max_pages - 1 and next_page_selector:
            next_link = soup.select_one(next_page_selector)
            if next_link and next_link.get("href"):
                current = urljoin(current, next_link.get("href"))
            else:
                logger.info("    → Sem mais páginas")
                break
        else:
            break

    # Remover duplicados mantendo ordem
    seen = set()
    unique_urls = []
    for u in urls:
        if u not in seen:
            seen.add(u)
            unique_urls.append(u)

    return unique_urls


def is_article_url(url: str, base_url: str, allow_external: bool = False) -> bool:
    """
    Verifica se um URL parece ser de um artigo (não de categoria, tag, etc.)

    Args:
        url: URL to check
        base_url: Base URL of the source
        allow_external: Allow external domain links (for aggregator sites)
    """
    url_lower = url.lower()

    # Ignorar links que claramente não são artigos
    ignore_patterns = [
        "/tag/",
        "/tags/",
        "/category/",
        "/categories/",
        "/author/",
        "/authors/",
        "/page/",
        "/search",
        "/contact",
        "/about",
        "/privacy",
        "/terms",
        "/login",
        "/register",
        "/subscribe",
        "/shop",
        "/store",
        "#",
        "javascript:",
        ".jpg",
        ".png",
        ".gif",
        ".pdf",
        "facebook.com",
        "twitter.com",
        "instagram.com",
        "youtube.com",
        "linkedin.com",
        "pinterest.com",
        "mailto:",
        "tel:",
    ]

    for pattern in ignore_patterns:
        if pattern in url_lower:
            return False

    # If external links are allowed, skip domain check
    if allow_external:
        return True

    # O URL deve ser do mesmo domínio
    base_domain = extract_domain(base_url)
    url_domain = extract_domain(url)

    if base_domain not in url_domain and url_domain not in base_domain:
        return False

    return True


def load_sources(sources_path: Optional[Path] = None) -> list[dict]:
    """Carrega as fontes do ficheiro de configuração."""
    path = sources_path or SOURCES_FILE

    if not path.exists():
        logger.warning(f"Ficheiro de fontes não encontrado: {path}")
        return []

    with open(path, "r", encoding="utf-8") as f:
        sources = json.load(f)

    # Filtrar apenas fontes ativas
    return [s for s in sources if s.get("enabled", True)]


def scrape_source(source: dict) -> list[dict]:
    """
    Faz scrape completo de uma fonte.

    Args:
        source: Configuração da fonte (do sources.json)

    Returns:
        Lista de artigos extraídos
    """
    articles = []

    logger.info(f"== {source['name']} ==")

    # Extract source configuration options
    anti_bot = source.get("anti_bot", False)
    request_delay = source.get("request_delay")
    article_pattern = source.get("article_pattern")
    link_filter_pattern = source.get("link_filter_pattern")
    link_filter_exclude = source.get("link_filter_exclude", False)
    allow_external_links = source.get("allow_external_links", False)
    verify_ssl = source.get("verify_ssl", True)

    # Recolher links de artigos
    links = collect_article_links(
        list_url=source["list_url"],
        link_selector=source["article_link_selector"],
        next_page_selector=source.get("next_page_selector"),
        max_pages=source.get("max_pages", 1),
        article_pattern=article_pattern,
        link_filter_pattern=link_filter_pattern,
        link_filter_exclude=link_filter_exclude,
        allow_external_links=allow_external_links,
        anti_bot=anti_bot,
        request_delay=request_delay,
        verify_ssl=verify_ssl,
    )

    logger.info(f"  Total: {len(links)} links únicos")

    # Fazer scrape de cada artigo
    for i, url in enumerate(links, 1):
        try:
            logger.info(f"  [{i}/{len(links)}] {url[:60]}...")
            article = scrape_url(url)
            article["source_name"] = source["name"]
            article["category"] = source.get("category", "general")
            articles.append(article)
            logger.info(f"    ✔ {article['title'][:50]}...")
        except Exception as e:
            logger.error(f"    ✖ Erro: {e}")

    return articles

    return articles

    return articles


def scrape_standard_sources(
    sources_path: Optional[Path] = None, source_names: Optional[list[str]] = None
) -> list[dict]:
    """
    Faz scrape de todas as fontes standard (ou de fontes específicas).

    Args:
        sources_path: Caminho para o ficheiro de fontes (opcional)
        source_names: Lista de nomes de fontes para processar (opcional, todas se None)

    Returns:
        Lista de todos os artigos extraídos
    """
    sources = load_sources(sources_path)

    if source_names:
        sources = [s for s in sources if s["name"] in source_names]

    if not sources:
        logger.warning("Nenhuma fonte encontrada!")
        return []

    logger.info(f"Iniciando scrape de {len(sources)} fonte(s)...")

    all_articles = []

    for source in sources:
        try:
            articles = scrape_source(source)
            all_articles.extend(articles)
        except Exception as e:
            logger.error(f"Erro ao processar {source['name']}: {e}")

    logger.info(f"\nTotal de artigos recolhidos: {len(all_articles)}")

    return all_articles
