"""Typed results every adapter returns. Plain dataclasses, no heavy deps."""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Optional


def _is_finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


@dataclass
class Offer:
    """One price offer for a product. A channel can have several (per seller)."""

    price: Optional[float] = None
    currency: str = "INR"
    seller: Optional[str] = None
    in_stock: bool = True
    is_buybox: bool = False

    def __post_init__(self) -> None:
        if self.price is not None:
            if not _is_finite_number(self.price):
                raise TypeError(f"price must be a finite number or None, got {self.price!r}")
            self.price = float(self.price)
        if not isinstance(self.currency, str):
            raise TypeError("currency must be a str")
        if self.seller is not None and not isinstance(self.seller, str):
            raise TypeError("seller must be a str or None")
        if not isinstance(self.in_stock, bool):
            raise TypeError("in_stock must be a bool")
        if not isinstance(self.is_buybox, bool):
            raise TypeError("is_buybox must be a bool")


@dataclass
class Availability:
    """Whether a product can be bought right now, and how much is on hand."""

    in_stock: bool
    quantity: Optional[int] = None
    note: str = ""

    def __post_init__(self) -> None:
        if not isinstance(self.in_stock, bool):
            raise TypeError("in_stock must be a bool")
        if self.quantity is not None:
            if not isinstance(self.quantity, int) or isinstance(self.quantity, bool) or self.quantity < 0:
                raise ValueError("quantity must be an int >= 0 or None")
        if not isinstance(self.note, str):
            raise TypeError("note must be a str")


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

    def __post_init__(self) -> None:
        for name in ("channel", "id", "title", "url"):
            if not isinstance(getattr(self, name), str):
                raise TypeError(f"{name} must be a str")
        if self.offers is None:
            self.offers = []
        if not isinstance(self.offers, list):
            raise TypeError("offers must be a list")
        if self.rating is not None:
            if not _is_finite_number(self.rating):
                raise TypeError(f"rating must be a finite number or None, got {self.rating!r}")
            self.rating = float(self.rating)
        if self.image is not None and not isinstance(self.image, str):
            raise TypeError("image must be a str or None")

    def best_price(self) -> Optional[float]:
        prices = [
            o.price
            for o in self.offers
            if o.price is not None and _is_finite_number(o.price) and o.in_stock
        ]
        return min(prices) if prices else None

    def buybox(self) -> Optional[Offer]:
        for o in self.offers:
            if o.is_buybox:
                return o
        return None

    def to_dict(self) -> dict:
        return asdict(self)
