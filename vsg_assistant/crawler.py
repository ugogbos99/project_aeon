"""Crawls the HPE Aruba Networking Validated Solution Guide (VSG) docs site.

Discovers every page via the site's sitemap.xml (falling back to following
in-page links if the sitemap is unavailable), downloads each page, strips
navigation/boilerplate, and saves the extracted text as JSON documents that
the indexer and QA modules consume.
"""
from __future__ import annotations

import json
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Optional
from urllib.parse import urljoin, urlparse, urldefrag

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

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
PAGES_DIR = DATA_DIR / "pages"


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


def _url_to_filename(url: str) -> str:
    path = urlparse(url).path.strip("/").replace("/", "_")
    return path or "index"


def crawl(max_pages: int = 2000, delay: float = 0.3, refresh: bool = False) -> int:
    """Crawl the VSG site and save each page as JSON under data/pages/.

    Returns the number of pages saved (including already-cached ones).
    """
    PAGES_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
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
        print(f"Discovered {len(urls)} URLs from sitemap.xml")
    except (requests.RequestException, ET.ParseError) as exc:
        print(f"Sitemap unavailable ({exc}); falling back to link crawl")
        urls = discover_urls_by_crawling(session, max_pages=max_pages)
        print(f"Discovered {len(urls)} URLs by crawling links")

    if not urls:
        raise RuntimeError(
            "No VSG pages could be discovered. The upstream site may be blocking "
            "this network with HTTP 403; retry later or run the crawl from an "
            "allowed network."
        )

    urls = urls[:max_pages]
    saved = 0
    for i, url in enumerate(urls, 1):
        out_path = PAGES_DIR / (_url_to_filename(url) + ".json")
        if out_path.exists() and not refresh:
            saved += 1
            continue
        print(f"[{i}/{len(urls)}] fetching {url}")
        page = extract_page(session, url)
        if page is None or not page.text.strip():
            continue
        out_path.write_text(json.dumps(asdict(page), ensure_ascii=False, indent=2), encoding="utf-8")
        saved += 1
        time.sleep(delay)

    print(f"Saved {saved} pages to {PAGES_DIR}")
    return saved


if __name__ == "__main__":
    crawl()
