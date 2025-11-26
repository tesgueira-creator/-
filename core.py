"""
Funções core de scraping: fetch HTML, parse de artigos, extração de conteúdo.
Enhanced with anti-bot detection, rotating user-agents, and advanced headers.
"""

import hashlib
import re
import time
import random
from datetime import datetime
import warnings
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from config import REQUEST_TIMEOUT, REQUEST_DELAY, MAX_RETRIES, USER_AGENT, USER_AGENTS
import config
from requests.exceptions import SSLError


# Anti-bot browser headers pool
BROWSER_HEADERS_POOL = [
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Sec-Ch-Ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Windows"',
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
        "Cache-Control": "max-age=0",
    },
    {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate, br",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
    },
    {
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
    },
    {
        "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Sec-Ch-Ua": '"Not_A Brand";v="8", "Chromium";v="120", "Google Chrome";v="120"',
        "Sec-Ch-Ua-Mobile": "?0",
        "Sec-Ch-Ua-Platform": '"Linux"',
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Upgrade-Insecure-Requests": "1",
    },
]


def get_random_headers(url: str = None) -> dict:
    """Get random browser headers with optional referer."""
    headers = random.choice(BROWSER_HEADERS_POOL).copy()
    if url:
        parsed = urlparse(url)
        headers["Referer"] = f"{parsed.scheme}://{parsed.netloc}/"
    return headers


def generate_id(url: str) -> str:
    """Gera um ID único baseado no URL."""
    return hashlib.md5(url.encode()).hexdigest()[:12]


def fetch_html(
    url: str,
    retries: int = MAX_RETRIES,
    verify: Optional[bool] = None,
    anti_bot: bool = False,
    request_delay: float = None,
) -> str:
    """
    Faz fetch do HTML de um URL com retry e rate limiting.
    Enhanced with anti-bot detection bypass.

    Args:
        url: URL to fetch
        retries: Number of retry attempts
        verify: SSL verification (None uses config default)
        anti_bot: Use enhanced browser headers for WAF bypass
        request_delay: Custom delay between requests
    """
    # Select headers based on anti_bot flag
    if anti_bot:
        headers = get_random_headers(url)
    else:
        headers = {"User-Agent": random.choice(USER_AGENTS)}

    # Se não foi explicitado, usar o valor do ficheiro de config
    if verify is None:
        verify = config.VERIFY_SSL

    # Custom delay or default
    delay = request_delay if request_delay is not None else REQUEST_DELAY

    for attempt in range(retries):
        try:
            # Add random jitter to delay for more human-like behavior
            jitter = random.uniform(0.5, 1.5)
            time.sleep(delay * jitter)

            # Create session for cookie handling (helps with some WAFs)
            session = requests.Session()

            # Suppress urllib3 InsecureRequestWarning when running with verify=False
            if verify is False:
                from urllib3.exceptions import InsecureRequestWarning

                with warnings.catch_warnings():
                    warnings.simplefilter("ignore", InsecureRequestWarning)
                    response = session.get(
                        url, headers=headers, timeout=REQUEST_TIMEOUT, verify=verify
                    )
            else:
                response = session.get(
                    url, headers=headers, timeout=REQUEST_TIMEOUT, verify=verify
                )

            # Handle common blocking responses
            if response.status_code == 403:
                if anti_bot and attempt < retries - 1:
                    # Try with different headers
                    headers = get_random_headers(url)
                    time.sleep(5)  # Longer delay after 403
                    continue
                else:
                    raise Exception(f"403 Forbidden - Possible WAF block: {url}")

            if response.status_code == 429:
                # Rate limited - wait longer
                wait_time = int(response.headers.get("Retry-After", 60))
                time.sleep(min(wait_time, 120))
                continue

            response.raise_for_status()
            return response.text

        except SSLError as e:
            # Tentativa alternativa (insegura) quando configurada
            if verify and config.ALLOW_INSECURE_FALLBACK:
                try:
                    time.sleep(1)
                    # fallback insecure attempt: suppress warnings
                    from urllib3.exceptions import InsecureRequestWarning

                    with warnings.catch_warnings():
                        warnings.simplefilter("ignore", InsecureRequestWarning)
                        response = requests.get(
                            url, headers=headers, timeout=REQUEST_TIMEOUT, verify=False
                        )
                    response.raise_for_status()
                    return response.text
                except Exception:
                    err = e
            else:
                err = e
        except requests.RequestException as e:
            err = e

        if attempt == retries - 1:
            raise Exception(f"Falha ao fazer fetch de {url}: {err}")
        time.sleep(2**attempt)  # Exponential backoff

    return ""


def soup_from_html(html: str) -> BeautifulSoup:
    """Cria um objeto BeautifulSoup a partir de HTML."""
    return BeautifulSoup(html, "html.parser")


def clean_text(text: Optional[str]) -> str:
    """Limpa e normaliza texto."""
    if not text:
        return ""
    # Remove espaços múltiplos e newlines excessivos
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def extract_domain(url: str) -> str:
    """Extrai o domínio de um URL."""
    parsed = urlparse(url)
    return parsed.netloc.replace("www.", "")


def extract_title(soup: BeautifulSoup) -> str:
    """Extrai o título do artigo."""
    # Tentar vários seletores comuns
    selectors = [
        "h1.entry-title",
        "h1.post-title",
        "h1.article-title",
        "article h1",
        ".post h1",
        "h1",
        "title",
    ]

    for sel in selectors:
        elem = soup.select_one(sel)
        if elem and elem.get_text(strip=True):
            return clean_text(elem.get_text())

    return "Sem título"


def extract_content(soup: BeautifulSoup) -> str:
    """Extrai o conteúdo principal do artigo."""
    # Remover elementos indesejados
    for tag in soup.select(
        "script, style, nav, footer, header, aside, .sidebar, .comments, .advertisement, .ad"
    ):
        tag.decompose()

    # Tentar vários seletores comuns para conteúdo
    selectors = [
        "article .entry-content",
        "article .post-content",
        ".article-body",
        ".post-body",
        ".entry-content",
        ".content",
        "article",
        "main",
        ".post",
    ]

    for sel in selectors:
        elem = soup.select_one(sel)
        if elem:
            paragraphs = elem.find_all("p")
            if paragraphs:
                text = "\n\n".join(
                    clean_text(p.get_text())
                    for p in paragraphs
                    if p.get_text(strip=True)
                )
                if len(text) > 100:  # Mínimo de conteúdo
                    return text
            else:
                # Alguns sites (ex: blogger) não usam <p> inside the article container.
                # Se não houver <p>, extrair texto bruto do container e verificar tamanho.
                text = clean_text(elem.get_text(separator="\n\n"))
                if len(text) > 100:
                    return text

    # Fallback: todos os parágrafos da página
    paragraphs = soup.find_all("p")
    text = "\n\n".join(
        clean_text(p.get_text()) for p in paragraphs if len(p.get_text(strip=True)) > 20
    )

    # Heurística extra: se ainda não houver conteúdo relevante, procurar o "container"
    # com mais parágrafos (caso de sites que colocam todo o artigo num <div> customizado)
    if not text or len(text) < 200:
        candidates = []
        for tag in soup.find_all(True):
            ps = tag.find_all("p")
            if len(ps) >= 2:
                txt = "\n\n".join(
                    clean_text(p.get_text())
                    for p in ps
                    if len(p.get_text(strip=True)) > 20
                )
                candidates.append((len(txt), txt))

        if candidates:
            # escolher o bloco com maior texto
            candidates.sort(reverse=True)
            text = candidates[0][1]
    return text


def extract_date(soup: BeautifulSoup) -> Optional[str]:
    """Extrai a data de publicação do artigo."""
    # Tentar meta tags
    meta_selectors = [
        ('meta[property="article:published_time"]', "content"),
        ('meta[name="pubdate"]', "content"),
        ('meta[name="date"]', "content"),
        ("time[datetime]", "datetime"),
    ]

    for sel, attr in meta_selectors:
        elem = soup.select_one(sel)
        if elem and elem.get(attr):
            return elem.get(attr)

    # Tentar elementos de data comuns
    date_selectors = [
        ".entry-date",
        ".post-date",
        ".published",
        ".date",
        "time",
        ".meta-date",
    ]

    for sel in date_selectors:
        elem = soup.select_one(sel)
        if elem:
            date_text = elem.get("datetime") or elem.get_text(strip=True)
            if date_text:
                return date_text

    return None


def extract_author(soup: BeautifulSoup) -> Optional[str]:
    """Extrai o autor do artigo."""
    selectors = [
        ('meta[name="author"]', "content"),
        (".author", None),
        (".byline", None),
        (".entry-author", None),
        ('a[rel="author"]', None),
    ]

    for sel, attr in selectors:
        elem = soup.select_one(sel)
        if elem:
            if attr:
                return elem.get(attr)
            return clean_text(elem.get_text())

    return None


def extract_images(soup: BeautifulSoup, base_url: str) -> list[dict]:
    """Extrai URLs de imagens do artigo."""
    images = []

    # Procurar no conteúdo principal
    content_selectors = [
        "article",
        ".entry-content",
        ".post-content",
        ".content",
        "main",
    ]
    content = None

    for sel in content_selectors:
        content = soup.select_one(sel)
        if content:
            break

    if not content:
        content = soup

    for img in content.find_all("img"):
        src = img.get("src") or img.get("data-src") or img.get("data-lazy-src")
        if src:
            # Ignorar imagens pequenas (ícones, avatares, etc.)
            if any(
                x in src.lower() for x in ["avatar", "icon", "logo", "emoji", "pixel"]
            ):
                continue

            full_url = urljoin(base_url, src)
            alt = img.get("alt", "")

            images.append({"url": full_url, "alt": clean_text(alt)})

    return images


def extract_tags(soup: BeautifulSoup) -> list[str]:
    """Extrai tags/categorias do artigo."""
    tags = []

    selectors = [
        ".tags a",
        ".post-tags a",
        ".entry-tags a",
        ".categories a",
        'a[rel="tag"]',
        ".tag-links a",
    ]

    for sel in selectors:
        for elem in soup.select(sel):
            tag = clean_text(elem.get_text())
            if tag and tag not in tags:
                tags.append(tag)

    return tags


def scrape_url(url: str) -> dict:
    """
    Faz scrape completo de um URL de artigo.
    Retorna um dicionário com todos os dados extraídos.
    """
    html = fetch_html(url)
    soup = soup_from_html(html)

    article = {
        "id": generate_id(url),
        "url": url,
        "domain": extract_domain(url),
        "title": extract_title(soup),
        "content": extract_content(soup),
        "published_date": extract_date(soup),
        "author": extract_author(soup),
        "images": extract_images(soup, url),
        "tags": extract_tags(soup),
        "scraped_at": datetime.utcnow().isoformat(),
    }

    return article
