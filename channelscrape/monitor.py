"""Watch a list of products across channels and report what changed.

Generic on purpose: you give it (channel, url) pairs, it fetches each, and it
compares price and stock against the last run. No seller-specific rules.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Optional

from channelscrape.adapters import get_adapter
from channelscrape.base import PoliteClient
from channelscrape.models import Product


@dataclass
class ChangeEvent:
    channel: str
    url: str
    kind: str            # "price", "stock", "new", "error"
    old: Optional[str] = None
    new: Optional[str] = None
    detail: str = ""


@dataclass
class MonitorResult:
    events: list[ChangeEvent] = field(default_factory=list)
    state: dict = field(default_factory=dict)


def _snapshot(p: Product) -> dict:
    return {"price": p.best_price(), "in_stock": any(o.in_stock for o in p.offers), "title": p.title}


def load_state(path: str | Path) -> dict:
    path = Path(path)
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_state(path: str | Path, state: dict) -> None:
    Path(path).write_text(json.dumps(state, indent=2), encoding="utf-8")


def check(pairs: Iterable[tuple[str, str]], previous: Optional[dict] = None,
          client: Optional[PoliteClient] = None) -> MonitorResult:
    previous = previous or {}
    client = client or PoliteClient()
    result = MonitorResult(state=dict(previous))
    for channel, url in pairs:
        key = f"{channel}:{url}"
        try:
            adapter = get_adapter(channel, client=client)
            snap = _snapshot(adapter.product(url))
        except Exception as exc:  # keep the run going; report the failure
            result.events.append(ChangeEvent(channel, url, "error", detail=str(exc)[:200]))
            continue
        old = previous.get(key)
        if old is None:
            result.events.append(ChangeEvent(channel, url, "new", new=str(snap["price"])))
        else:
            if old.get("in_stock") != snap["in_stock"]:
                result.events.append(ChangeEvent(
                    channel, url, "stock", str(old.get("in_stock")), str(snap["in_stock"])))
            if old.get("price") != snap["price"]:
                result.events.append(ChangeEvent(
                    channel, url, "price", str(old.get("price")), str(snap["price"])))
        result.state[key] = snap
    return result
