"""The adapter contract and a polite HTTP client.

Polite by default: it reads robots.txt and honours it, rate-limits itself, and
retries with backoff. The point of this framework is to make correct, considerate
scraping the easy path, so every adapter inherits it.
"""

from __future__ import annotations

import time
import urllib.robotparser as robotparser
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse

import httpx

from channelscrape.models import Availability, Product

DEFAULT_UA = "channelscrape/0.1 (+https://github.com/pandeyvishwas51-oss/channelscrape)"


class RobotsError(RuntimeError):
    """Raised when a fetch is disallowed by the site's robots.txt."""


@dataclass
class ClientConfig:
    user_agent: str = DEFAULT_UA
    min_delay: float = 1.0        # seconds between requests to one client
    timeout: float = 20.0
    respect_robots: bool = True
    max_retries: int = 2
    proxy: Optional[str] = None   # e.g. "http://user:pass@host:port"; you supply it


class PoliteClient:
    """A small synchronous HTTP client that behaves itself."""

    def __init__(self, config: Optional[ClientConfig] = None):
        self.config = config or ClientConfig()
        self._last = 0.0
        self._robots: dict[str, Optional[robotparser.RobotFileParser]] = {}
        self._http = httpx.Client(
            headers={"User-Agent": self.config.user_agent},
            timeout=self.config.timeout,
            follow_redirects=True,
            proxy=self.config.proxy,
        )

    def allowed(self, url: str) -> bool:
        if not self.config.respect_robots:
            return True
        parts = urlparse(url)
        base = f"{parts.scheme}://{parts.netloc}"
        rp = self._robots.get(base, "unset")
        if rp == "unset":
            parser = robotparser.RobotFileParser()
            parser.set_url(base + "/robots.txt")
            try:
                parser.read()
            except Exception:
                parser = None  # unreachable robots.txt: do not assume a ban
            self._robots[base] = parser
            rp = parser
        if rp is None:
            return True
        return rp.can_fetch(self.config.user_agent, url)

    def _throttle(self) -> None:
        gap = time.monotonic() - self._last
        if gap < self.config.min_delay:
            time.sleep(self.config.min_delay - gap)
        self._last = time.monotonic()

    def get(self, url: str) -> str:
        if not self.allowed(url):
            raise RobotsError(f"robots.txt disallows fetching {url}")
        self._throttle()
        last_exc: Optional[Exception] = None
        for attempt in range(self.config.max_retries + 1):
            try:
                resp = self._http.get(url)
                resp.raise_for_status()
                return resp.text
            except httpx.HTTPError as exc:
                last_exc = exc
                time.sleep(self.config.min_delay * (attempt + 1))
        assert last_exc is not None
        raise last_exc

    def close(self) -> None:
        self._http.close()

    def __enter__(self) -> "PoliteClient":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


class BaseAdapter(ABC):
    """Implement one of these per channel.

    Keep parsing in `parse_search` / `parse_product` static methods so it can be
    unit-tested against saved HTML without touching the network.
    """

    channel: str = "base"

    def __init__(self, client: Optional[PoliteClient] = None):
        self.client = client or PoliteClient()

    @abstractmethod
    def search(self, query: str) -> list[Product]:
        """Return products matching a query."""

    @abstractmethod
    def product(self, url_or_id: str) -> Product:
        """Return a single product by its URL or channel id."""

    def availability(self, product: Product) -> Availability:
        in_stock = any(o.in_stock for o in product.offers) if product.offers else False
        return Availability(in_stock=in_stock)

    def close(self) -> None:
        self.client.close()
