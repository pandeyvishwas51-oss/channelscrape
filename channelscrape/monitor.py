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


def parse_watch_list(text: str) -> list[tuple[str, str]]:
    """Parse a watch file: one `channel url` pair per line. `#` comments allowed."""
    if text is None:
        raise TypeError("watch list text is required")
    if isinstance(text, bytes):
        text = text.decode("utf-8", errors="replace")
    if not isinstance(text, str):
        raise TypeError(f"watch list text must be a string, got {type(text).__name__}")
    pairs: list[tuple[str, str]] = []
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            raise ValueError(f"line {lineno}: expected 'channel url', got {raw!r}")
        pairs.append((parts[0], parts[1]))
    return pairs


def load_state(path: str | Path) -> dict:
    path = Path(path)
    if not path.exists():
        return {}
    if path.is_dir():
        raise ValueError(f"state path {path} is a directory, not a file")
    try:
        raw = path.read_text(encoding="utf-8-sig")
    except OSError as exc:
        raise ValueError(f"cannot read state file {path}: {exc}") from exc
    if not raw.strip():
        return {}
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"state file {path} is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"state file {path} must contain a JSON object, got {type(data).__name__}")
    return data


def save_state(path: str | Path, state: dict) -> None:
    if not isinstance(state, dict):
        raise TypeError("state must be a dict")
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        payload = json.dumps(state, indent=2, allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"state is not JSON-serializable: {exc}") from exc
    path.write_text(payload, encoding="utf-8")


def check(pairs: Iterable[tuple[str, str]], previous: Optional[dict] = None,
          client: Optional[PoliteClient] = None) -> MonitorResult:
    if pairs is None:
        raise TypeError("pairs is required")
    if previous is None:
        previous = {}
    elif not isinstance(previous, dict):
        raise TypeError("previous must be a dict or None")
    client = client or PoliteClient()
    result = MonitorResult(state=dict(previous))
    for item in pairs:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise TypeError(f"each pair must be (channel, url), got {item!r}")
        channel, url = item
        if not isinstance(channel, str) or not isinstance(url, str):
            raise TypeError(f"channel and url must be strings, got {item!r}")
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
        elif isinstance(old, dict):
            if old.get("in_stock") != snap["in_stock"]:
                result.events.append(ChangeEvent(
                    channel, url, "stock", str(old.get("in_stock")), str(snap["in_stock"])))
            if old.get("price") != snap["price"]:
                result.events.append(ChangeEvent(
                    channel, url, "price", str(old.get("price")), str(snap["price"])))
        else:
            result.events.append(ChangeEvent(
                channel, url, "error", detail=f"corrupt snapshot for {key}: expected an object"))
            result.state[key] = snap
            continue
        result.state[key] = snap
    return result
