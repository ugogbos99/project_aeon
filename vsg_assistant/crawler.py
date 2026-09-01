"""Reads the HPE Aruba Networking Validated Solution Guide (VSG) docs site live.

Discovers page URLs via the site's sitemap.xml (falling back to following
in-page links if the sitemap is unavailable) and fetches individual pages
on demand. Nothing is downloaded in bulk or persisted to disk: only the
handful of pages relevant to a given question are fetched, in memory, at
query time.
"""
from __future__ import annotations

import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urljoin, urldefrag

import requests
from bs4 import BeautifulSoup
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://arubanetworking.hpe.com/techdocs/VSG/"
SITEMAP_URL = "https://arubanetworking.hpe.com/techdocs/VSG/sitemap.xml"
ALLOWED_PREFIX = "https://arubanetworking.hpe.com/techdocs/VSG"
# Skip localized copies of the docs (e.g. /docs/ja/...); English content only.
LOCALE_SEGMENT_RE = re.compile(r"/docs/(ja|fr|de|es|zh|zh-cn|ko|pt|it)(/|$)")
SKIP_EXTENSIONS = (".pdf", ".zip", ".png", ".jpg", ".jpeg", ".svg", ".css", ".js")

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


@dataclass
class Page:
    url: str
    title: str
    text: str


def _normalize(url: str) -> str:
    url, _frag = urldefrag(url)
    if url.endswith("/index.html"):
        url = url[: -len("index.html")]
    return url


def _in_scope(url: str) -> bool:
    if not url.startswith(ALLOWED_PREFIX):
        return False
    if LOCALE_SEGMENT_RE.search(url):
        return False
    if any(url.lower().endswith(ext) for ext in SKIP_EXTENSIONS):
        return False
    return True


def discover_urls_from_sitemap(session: requests.Session) -> list[str]:
    resp = session.get(SITEMAP_URL, headers=DEFAULT_HEADERS, timeout=30)
    resp.raise_for_status()
    root = ET.fromstring(resp.content)
    ns = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    urls = [loc.text.strip() for loc in root.findall(".//sm:loc", ns) if loc.text]
    return [u for u in (_normalize(u) for u in urls) if _in_scope(u)]


def discover_urls_by_crawling(session: requests.Session, max_pages: int = 500) -> list[str]:
    """Fallback discovery: breadth-first crawl of in-page links from BASE_URL."""
    seen = {BASE_URL}
    queue = [BASE_URL]
    discovered = []
    while queue and len(discovered) < max_pages:
        url = queue.pop(0)
        try:
            resp = session.get(url, headers=DEFAULT_HEADERS, timeout=30)
            resp.raise_for_status()
        except requests.RequestException:
            continue
        discovered.append(url)
        soup = BeautifulSoup(resp.text, "lxml")
        for a in soup.find_all("a", href=True):
            link = _normalize(urljoin(url, a["href"]))
            if _in_scope(link) and link not in seen:
                seen.add(link)
                queue.append(link)
        time.sleep(0.2)
    return discovered


def extract_page(session: requests.Session, url: str) -> Optional[Page]:
    try:
        resp = session.get(url, headers=DEFAULT_HEADERS, timeout=30)
        resp.raise_for_status()
    except requests.RequestException as exc:
        print(f"  ! failed to fetch {url}: {exc}")
        return None

    soup = BeautifulSoup(resp.text, "lxml")

    title_tag = soup.find("h1") or soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else url

    # Strip obvious non-content chrome before extracting text.
    for selector in ("nav", "header", "footer", "script", "style", "aside",
                      ".sidebar", ".breadcrumbs", ".td-navigation", ".td-toc"):
        for tag in soup.select(selector):
            tag.decompose()

    main = soup.find("main") or soup.find("article") or soup.body
    text = main.get_text("\n", strip=True) if main else soup.get_text("\n", strip=True)
    text = re.sub(r"\n{3,}", "\n\n", text)

    return Page(url=url, title=title, text=text)


def discover_urls(session: requests.Session, max_pages: int = 2000) -> list[str]:
    """Discovers page URLs (not their content) via the sitemap, falling back
    to a link crawl if the sitemap is unavailable."""
    retry = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=(403, 429, 500, 502, 503, 504),
        allowed_methods=frozenset({"GET"}),
        respect_retry_after_header=True,
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))
    try:
        urls = discover_urls_from_sitemap(session)
    except (requests.RequestException, ET.ParseError) as exc:
        print(f"Sitemap unavailable ({exc}); falling back to link crawl")
        urls = discover_urls_by_crawling(session, max_pages=max_pages)
    if not urls:
        raise RuntimeError(
            "No VSG pages could be discovered. The upstream site may be blocking "
            "this network with HTTP 403; retry later or run the assistant from an "
            "allowed network."
        )
    return urls[:max_pages]


def fetch_pages(session: requests.Session, urls: list[str], delay: float = 0.2) -> list[Page]:
    """Fetches a small set of pages live and returns them in memory.

    Nothing is written to disk; callers are expected to pass only the
    handful of URLs relevant to the current question.
    """
    pages: list[Page] = []
    for url in urls:
        page = extract_page(session, url)
        if page is not None and page.text.strip():
            pages.append(page)
        time.sleep(delay)
    return pages
