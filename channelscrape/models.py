"""Typed results every adapter returns. Plain dataclasses, no heavy deps."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional


@dataclass
class Offer:
    """One price offer for a product. A channel can have several (per seller)."""

    price: Optional[float] = None
    currency: str = "INR"
    seller: Optional[str] = None
    in_stock: bool = True
    is_buybox: bool = False


@dataclass
class Availability:
    """Whether a product can be bought right now, and how much is on hand."""

    in_stock: bool
    quantity: Optional[int] = None
    note: str = ""


@dataclass
class Product:
    """A product on one channel, with its offers."""

    channel: str
    id: str
    title: str
    url: str
    offers: list[Offer] = field(default_factory=list)
    rating: Optional[float] = None
    image: Optional[str] = None

    def best_price(self) -> Optional[float]:
        prices = [o.price for o in self.offers if o.price is not None and o.in_stock]
        return min(prices) if prices else None

    def buybox(self) -> Optional[Offer]:
        for o in self.offers:
            if o.is_buybox:
                return o
        return None

    def to_dict(self) -> dict:
        return asdict(self)
