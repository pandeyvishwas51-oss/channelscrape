"""Command line: channelscrape channels | search | product | monitor."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from channelscrape.adapters import channels, get_adapter
from channelscrape.monitor import check, load_state, parse_watch_list, save_state


def _nonneg_int(value: str) -> int:
    try:
        parsed = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be an integer, got {value!r}") from None
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be >= 0")
    return parsed


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="channelscrape", description="Scrape product data across channels, politely.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("channels", help="List available channels")

    p_search = sub.add_parser("search", help="Search a channel")
    p_search.add_argument("channel")
    p_search.add_argument("query")
    p_search.add_argument("--limit", type=_nonneg_int, default=20)

    p_product = sub.add_parser("product", help="Fetch one product by URL or id")
    p_product.add_argument("channel")
    p_product.add_argument("url")

    p_monitor = sub.add_parser("monitor", help="Watch products listed in a file (lines: channel<TAB>url)")
    p_monitor.add_argument("file")
    p_monitor.add_argument("--state", default="channelscrape-state.json")

    args = parser.parse_args(argv)

    if args.cmd == "channels":
        print("\n".join(channels()) or "(no channels registered)")
        return 0

    if args.cmd == "search":
        try:
            adapter = get_adapter(args.channel)
        except KeyError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        try:
            items = adapter.search(args.query)[: args.limit]
        finally:
            adapter.close()
        print(json.dumps([p.to_dict() for p in items], indent=2, allow_nan=False))
        return 0

    if args.cmd == "product":
        try:
            adapter = get_adapter(args.channel)
        except KeyError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        try:
            prod = adapter.product(args.url)
        finally:
            adapter.close()
        print(json.dumps(prod.to_dict(), indent=2, allow_nan=False))
        return 0

    if args.cmd == "monitor":
        watch = Path(args.file)
        try:
            text = watch.read_text(encoding="utf-8-sig")
        except OSError as exc:
            print(f"error: cannot read {args.file}: {exc}", file=sys.stderr)
            return 2
        try:
            pairs = parse_watch_list(text)
        except ValueError as exc:
            print(f"error: {args.file}: {exc}", file=sys.stderr)
            return 2
        try:
            previous = load_state(args.state)
        except ValueError as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 2
        result = check(pairs, previous=previous)
        save_state(args.state, result.state)
        for e in result.events:
            print(f"[{e.kind}] {e.channel} {e.url} {e.old or ''} -> {e.new or ''} {e.detail}".rstrip())
        if not result.events:
            print("no changes")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
