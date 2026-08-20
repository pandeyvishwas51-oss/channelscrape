"""Adapter registry. Import an adapter module here to make its channel usable."""

from __future__ import annotations

from typing import Optional, Type

from channelscrape.base import BaseAdapter, PoliteClient

_REGISTRY: dict[str, Type[BaseAdapter]] = {}


def register(cls: Type[BaseAdapter]) -> Type[BaseAdapter]:
    """Class decorator that adds an adapter to the registry by its channel name."""
    if not getattr(cls, "channel", None) or cls.channel == "base":
        raise ValueError(f"{cls.__name__} must set a unique `channel` name")
    _REGISTRY[cls.channel] = cls
    return cls


def get_adapter(channel: str, client: Optional[PoliteClient] = None) -> BaseAdapter:
    try:
        cls = _REGISTRY[channel]
    except KeyError:
        known = ", ".join(sorted(_REGISTRY)) or "(none)"
        raise KeyError(f"unknown channel '{channel}'. known: {known}")
    return cls(client=client)


def channels() -> list[str]:
    return sorted(_REGISTRY)


# Register the built-in adapters by importing them.
from channelscrape.adapters import books_sandbox  # noqa: E402,F401
