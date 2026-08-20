"""Command line: channelscrape channels | search | product | monitor."""

from __future__ import annotations

import argparse
import json
import sys

from channelscrape.adapters import channels, get_adapter
from channelscrape.monitor import check, load_state, save_state


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="channelscrape", description="Scrape product data across channels, politely.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("channels", help="List available channels")

    p_search = sub.add_parser("search", help="Search a channel")
    p_search.add_argument("channel")
    p_search.add_argument("query")
    p_search.add_argument("--limit", type=int, default=20)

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
        adapter = get_adapter(args.channel)
        try:
            items = adapter.search(args.query)[: args.limit]
        finally:
            adapter.close()
        print(json.dumps([p.to_dict() for p in items], indent=2))
        return 0

    if args.cmd == "product":
        adapter = get_adapter(args.channel)
        try:
            prod = adapter.product(args.url)
        finally:
            adapter.close()
        print(json.dumps(prod.to_dict(), indent=2))
        return 0

    if args.cmd == "monitor":
        pairs = []
        with open(args.file, encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line or line.startswith("#"):
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    pairs.append((parts[0], parts[1]))
        result = check(pairs, previous=load_state(args.state))
        save_state(args.state, result.state)
        for e in result.events:
            print(f"[{e.kind}] {e.channel} {e.url} {e.old or ''} -> {e.new or ''} {e.detail}".rstrip())
        if not result.events:
            print("no changes")
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
