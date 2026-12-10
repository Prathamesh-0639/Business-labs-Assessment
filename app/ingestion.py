from __future__ import annotations

import os
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from bs4 import BeautifulSoup

from app.store import KnowledgeStore


SITEMAP_URL = "https://support.brilliantdirectories.com/support/sitemap.xml"
ALLOWED_HOST = "support.brilliantdirectories.com"
USER_AGENT = "KnowledgeBrainMVP/0.1 (polite educational prototype)"


class IngestionError(RuntimeError):
    pass


@dataclass(frozen=True)
class SitemapArticle:
    url: str
    lastmod: str


def _is_article_url(url: str) -> bool:
    parsed = urlparse(url)
    return (
        parsed.scheme == "https"
        and parsed.hostname == ALLOWED_HOST
        and parsed.path.startswith("/support/solutions/articles/")
    )


def parse_sitemap(xml_text: str) -> list[SitemapArticle]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise IngestionError("The help-center sitemap is not valid XML.") from exc

    articles = []
    for entry in root.iter():
        if entry.tag.rsplit("}", 1)[-1] != "url":
            continue
        values = {
            child.tag.rsplit("}", 1)[-1]: (child.text or "").strip()
            for child in entry
        }
        url = values.get("loc", "")
        if _is_article_url(url):
            articles.append(SitemapArticle(url=url, lastmod=values.get("lastmod", "")))
    return articles


def extract_article(html: str, source_url: str) -> tuple[str, str]:
    soup = BeautifulSoup(html, "html.parser")
    title_element = soup.find("h1") or soup.find("title")
    title = title_element.get_text(" ", strip=True) if title_element else source_url

    container = (
        soup.select_one(".article-body, .solution-body, .article-content, article")
        or soup.find("main")
        or soup.body
        or soup
    )
    for element in container.select("script, style, noscript, nav, footer, form"):
        element.decompose()

    image_notes = []
    for image in container.find_all("img"):
        description = image.get("alt") or image.get("title")
        if description:
            image_notes.append(f"Image description: {description.strip()}")

    text = container.get_text(" ", strip=True)
    if image_notes:
        text = f"{text} {' '.join(image_notes)}"
    if len(text) < 40:
        raise IngestionError(f"Article page had too little readable text: {source_url}")
    return title[:300], text


def _fetch_text(url: str, timeout: int = 20) -> str:
    request = Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urlopen(request, timeout=timeout) as response:
            if response.status != 200:
                raise IngestionError(f"HTTP {response.status} while fetching {url}")
            return response.read().decode("utf-8", errors="replace")
    except (URLError, TimeoutError) as exc:
        raise IngestionError(f"Could not fetch {url}: {exc}") from exc


def sync_sitemap(
    store: KnowledgeStore,
    limit: int = 8,
    on_progress=None,
) -> dict:
    try:
        sitemap_xml = _fetch_text(SITEMAP_URL)
    except IngestionError as exc:
        raise IngestionError(f"Could not read the help-center sitemap: {exc}") from exc

    articles = parse_sitemap(sitemap_xml)
    if not articles:
        raise IngestionError("The sitemap contained no eligible support articles.")

    current_urls = {article.url for article in articles}
    removed = store.deactivate_missing_web_documents(current_urls)
    pending = []
    for article in articles:
        existing = store.get_document(article.url)
        if existing is None or not article.lastmod or existing["lastmod"] != article.lastmod:
            pending.append(article)

    selected = pending[:limit]
    updated = 0
    errors = []
    delay = max(0.0, float(os.getenv("KB_SYNC_DELAY_SECONDS", "0.5")))

    for index, article in enumerate(selected, start=1):
        if on_progress:
            on_progress(index, len(selected), article.url)
        try:
            html = _fetch_text(article.url)
            title, content = extract_article(html, article.url)
            store.upsert_document(
                source_url=article.url,
                title=title,
                content=content,
                lastmod=article.lastmod,
                source_type="web",
            )
            updated += 1
        except IngestionError as exc:
            errors.append(str(exc))
        if index < len(selected) and delay:
            time.sleep(delay)

    return {
        "sitemap_articles": len(articles),
        "selected": len(selected),
        "updated": updated,
        "remaining": max(0, len(pending) - len(selected)),
        "removed": removed,
        "errors": errors,
    }
