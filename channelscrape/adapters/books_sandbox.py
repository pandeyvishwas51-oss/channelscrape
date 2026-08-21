"""Adapter for books.toscrape.com, a site built specifically for scraping
practice. It ships as the working example so the framework has something real to
run against without touching any commercial site's terms.

Parsing lives in static methods so the tests can feed saved HTML with no network.
"""

from __future__ import annotations

import math
import re
import warnings
from urllib.parse import urljoin, urlparse

from bs4 import BeautifulSoup

try:
    from bs4 import MarkupResemblesLocatorWarning
except ImportError:  # older BeautifulSoup
    MarkupResemblesLocatorWarning = UserWarning

from channelscrape.adapters import register
from channelscrape.base import BaseAdapter
from channelscrape.models import Offer, Product

BASE = "https://books.toscrape.com/"

_PRICE_ASCII = re.compile(r"[0-9]+(?:\.[0-9]+)?")


def _as_str(val: object) -> str:
    if val is None:
        return ""
    if isinstance(val, (list, tuple)):
        return _as_str(val[0]) if val else ""
    return val if isinstance(val, str) else str(val)


def _require_html(html: object) -> str:
    if html is None:
        raise TypeError("html must be a string, not None")
    if isinstance(html, bytes):
        return html.decode("utf-8", errors="replace")
    if not isinstance(html, str):
        raise TypeError(f"html must be a string, got {type(html).__name__}")
    return html


def _product_id(url: str) -> str:
    """Last meaningful path segment. Skips trailing slashes and index.html."""
    path = urlparse(url).path if "://" in url else url
    parts = [p for p in path.split("/") if p and p.lower() not in {"index.html", "index.htm"}]
    return parts[-1] if parts else url


def _price(text: object) -> float | None:
    """Parse a storefront price. Returns None when nothing numeric is there."""
    if text is None or isinstance(text, bool):
        return None
    if isinstance(text, (int, float)):
        value = float(text)
        return value if math.isfinite(value) else None
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    if not isinstance(text, str):
        return None
    stripped = text.strip()
    if not stripped:
        return None
    # Keep ASCII number pieces so currency words and unicode digits do not leak in.
    narrowed = "".join(ch for ch in stripped if ch.isascii() and (ch.isdigit() or ch in ".,eE+-"))
    narrowed = narrowed.replace(",", "")
    if not narrowed:
        return None
    if narrowed.lower().count("e") == 0 and narrowed.count(".") > 1:
        return None
    try:
        value = float(narrowed)
        if math.isfinite(value):
            return value
        return None
    except ValueError:
        pass
    match = _PRICE_ASCII.search(stripped)
    if not match:
        return None
    try:
        value = float(match.group(0))
    except ValueError:
        return None
    return value if math.isfinite(value) else None


def _soup(html: str) -> BeautifulSoup:
    with warnings.catch_warnings():
        warnings.filterwarnings("ignore", category=MarkupResemblesLocatorWarning)
        return BeautifulSoup(html, "html.parser")


def _absolute_http(url: str) -> bool:
    parts = urlparse(url)
    return parts.scheme.lower() in ("http", "https") and bool(parts.netloc)


@register
class BooksSandboxAdapter(BaseAdapter):
    channel = "books-sandbox"

    def search(self, query: str) -> list[Product]:
        if query is None:
            query = ""
        if not isinstance(query, str):
            raise TypeError(f"query must be a string, got {type(query).__name__}")
        html = self.client.get(BASE)
        products = self.parse_search(html, BASE)
        q = query.lower().strip()
        if not q:
            return products
        return [p for p in products if q in p.title.lower()]

    def product(self, url_or_id: str) -> Product:
        if not isinstance(url_or_id, str) or not url_or_id.strip():
            raise ValueError(f"url_or_id must be a non-empty string, got {url_or_id!r}")
        url_or_id = url_or_id.strip()
        url = url_or_id if _absolute_http(url_or_id) else urljoin(BASE, url_or_id)
        html = self.client.get(url)
        return self.parse_product(html, url)

    @staticmethod
    def parse_search(html: str, base_url: str) -> list[Product]:
        html = _require_html(html)
        if not isinstance(base_url, str) or not base_url:
            raise ValueError("base_url must be a non-empty string")
        soup = _soup(html)
        out: list[Product] = []
        for pod in soup.select("article.product_pod"):
            link = pod.select_one("h3 a")
            if not link:
                continue
            title = _as_str(link.get("title")) or link.get_text(strip=True) or ""
            href = urljoin(base_url, _as_str(link.get("href")))
            price_el = pod.select_one(".price_color")
            price = _price(price_el.get_text()) if price_el else None
            avail_el = pod.select_one(".availability")
            in_stock = "in stock" in (avail_el.get_text(strip=True).lower() if avail_el else "")
            img = pod.select_one("img")
            image = urljoin(base_url, _as_str(img.get("src"))) if img else None
            out.append(Product(
                channel=BooksSandboxAdapter.channel,
                id=_product_id(href),
                title=title,
                url=href,
                offers=[Offer(price=price, currency="GBP", in_stock=in_stock, is_buybox=True)],
                image=image,
            ))
        return out

    @staticmethod
    def parse_product(html: str, url: str) -> Product:
        html = _require_html(html)
        if not isinstance(url, str) or not url:
            raise ValueError("url must be a non-empty string")
        soup = _soup(html)
        main = soup.select_one(".product_main") or soup
        title_el = main.select_one("h1")
        title = title_el.get_text(strip=True) if title_el else ""
        price_el = main.select_one(".price_color")
        price = _price(price_el.get_text()) if price_el else None
        avail_el = main.select_one(".availability")
        avail_text = avail_el.get_text(" ", strip=True).lower() if avail_el else ""
        in_stock = "in stock" in avail_text
        return Product(
            channel=BooksSandboxAdapter.channel,
            id=_product_id(url),
            title=title,
            url=url,
            offers=[Offer(price=price, currency="GBP", in_stock=in_stock, is_buybox=True)],
        )
