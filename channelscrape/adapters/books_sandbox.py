"""Adapter for books.toscrape.com, a site built specifically for scraping
practice. It ships as the working example so the framework has something real to
run against without touching any commercial site's terms.

Parsing lives in static methods so the tests can feed saved HTML with no network.
"""

from __future__ import annotations

from urllib.parse import urljoin

from bs4 import BeautifulSoup

from channelscrape.adapters import register
from channelscrape.base import BaseAdapter
from channelscrape.models import Offer, Product

BASE = "https://books.toscrape.com/"


def _price(text: str) -> float | None:
    cleaned = "".join(c for c in text if c.isdigit() or c == ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


@register
class BooksSandboxAdapter(BaseAdapter):
    channel = "books-sandbox"

    def search(self, query: str) -> list[Product]:
        html = self.client.get(BASE)
        products = self.parse_search(html, BASE)
        q = query.lower().strip()
        if not q:
            return products
        return [p for p in products if q in p.title.lower()]

    def product(self, url_or_id: str) -> Product:
        url = url_or_id if url_or_id.startswith("http") else urljoin(BASE, url_or_id)
        html = self.client.get(url)
        return self.parse_product(html, url)

    @staticmethod
    def parse_search(html: str, base_url: str) -> list[Product]:
        soup = BeautifulSoup(html, "html.parser")
        out: list[Product] = []
        for pod in soup.select("article.product_pod"):
            link = pod.select_one("h3 a")
            if not link:
                continue
            title = link.get("title") or link.get_text(strip=True)
            href = urljoin(base_url, link.get("href", ""))
            price = _price(pod.select_one(".price_color").get_text()) if pod.select_one(".price_color") else None
            in_stock = "in stock" in (pod.select_one(".availability").get_text(strip=True).lower()
                                      if pod.select_one(".availability") else "")
            img = pod.select_one("img")
            image = urljoin(base_url, img.get("src", "")) if img else None
            out.append(Product(
                channel=BooksSandboxAdapter.channel,
                id=href.rstrip("/").split("/")[-2] if "/" in href else href,
                title=title,
                url=href,
                offers=[Offer(price=price, currency="GBP", in_stock=in_stock, is_buybox=True)],
                image=image,
            ))
        return out

    @staticmethod
    def parse_product(html: str, url: str) -> Product:
        soup = BeautifulSoup(html, "html.parser")
        main = soup.select_one(".product_main") or soup
        title_el = main.select_one("h1")
        title = title_el.get_text(strip=True) if title_el else ""
        price_el = main.select_one(".price_color")
        price = _price(price_el.get_text()) if price_el else None
        avail_el = main.select_one(".availability")
        avail_text = avail_el.get_text(" ", strip=True).lower() if avail_el else ""
        in_stock = "in stock" in avail_text
        qty = None
        if "(" in avail_text and "available" in avail_text:
            digits = "".join(c for c in avail_text.split("(")[-1] if c.isdigit())
            qty = int(digits) if digits else None
        return Product(
            channel=BooksSandboxAdapter.channel,
            id=url.rstrip("/").split("/")[-2] if "/" in url else url,
            title=title,
            url=url,
            offers=[Offer(price=price, currency="GBP", in_stock=in_stock, is_buybox=True)],
        )
