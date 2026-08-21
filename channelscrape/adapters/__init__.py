"""Adapter registry. Import an adapter module here to make its channel usable."""

from __future__ import annotations

from typing import Optional, Type

from channelscrape.base import BaseAdapter, PoliteClient

_REGISTRY: dict[str, Type[BaseAdapter]] = {}


def register(cls: Type[BaseAdapter]) -> Type[BaseAdapter]:
    """Class decorator that adds an adapter to the registry by its channel name."""
    name = getattr(cls, "channel", None)
    if not isinstance(name, str) or not name.strip() or name == "base":
        raise ValueError(f"{cls.__name__} must set a unique `channel` name")
    name = name.strip()
    existing = _REGISTRY.get(name)
    if existing is not None and existing is not cls:
        raise ValueError(f"channel {name!r} is already registered by {existing.__name__}")
    cls.channel = name
    _REGISTRY[name] = cls
    return cls


def get_adapter(channel: str, client: Optional[PoliteClient] = None) -> BaseAdapter:
    if not isinstance(channel, str) or not channel.strip():
        raise KeyError(f"unknown channel {channel!r}. known: {_known()}")
    try:
        cls = _REGISTRY[channel.strip()]
    except KeyError:
        raise KeyError(f"unknown channel '{channel}'. known: {_known()}") from None
    return cls(client=client)


def channels() -> list[str]:
    return sorted(_REGISTRY)


def _known() -> str:
    return ", ".join(sorted(_REGISTRY)) or "(none)"


# Register the built-in adapters by importing them.
from channelscrape.adapters import books_sandbox  # noqa: E402,F401
