import json
from pathlib import Path

import pytest

import channelscrape.monitor as monitor
from channelscrape.models import Offer, Product
from channelscrape.monitor import load_state, parse_watch_list, save_state


class FakeAdapter:
    table: dict[str, tuple[float | None, bool]] = {}

    def __init__(self, *a, **k):
        pass

    def product(self, url):
        price, in_stock = self.table[url]
        return Product(
            channel="fake",
            id=url,
            title="t",
            url=url,
            offers=[Offer(price=price, in_stock=in_stock)],
        )


def _patch(monkeypatch, table):
    FakeAdapter.table = table
    monkeypatch.setattr(monitor, "get_adapter", lambda channel, client=None: FakeAdapter())


def test_parse_watch_list_skips_blank_and_comments():
    text = "\n# ignore\n\nbooks-sandbox  https://example.com/a\n"
    assert parse_watch_list(text) == [("books-sandbox", "https://example.com/a")]


def test_parse_watch_list_tab_and_extra_columns():
    text = "ch\thttps://example.com/x extra leftover"
    assert parse_watch_list(text) == [("ch", "https://example.com/x")]


def test_parse_watch_list_missing_field_fails():
    with pytest.raises(ValueError, match="line 2"):
        parse_watch_list("ok https://example.com/a\norphan-channel\n")


def test_parse_watch_list_none_and_wrong_type():
    with pytest.raises(TypeError):
        parse_watch_list(None)
    with pytest.raises(TypeError):
        parse_watch_list(123)
    assert parse_watch_list(b"ch https://example.com/a\n") == [("ch", "https://example.com/a")]


def test_parse_watch_list_unicode_and_control():
    text = "ch https://example.com/café/📚\n"
    assert parse_watch_list(text)[0][1] == "https://example.com/café/📚"


def test_parse_watch_list_mixed_csv_columns_fail():
    with pytest.raises(ValueError):
        parse_watch_list("channel,url,extra\n")


def test_load_state_missing_and_empty(tmp_path):
    missing = tmp_path / "nope.json"
    assert load_state(missing) == {}
    empty = tmp_path / "empty.json"
    empty.write_text("", encoding="utf-8")
    assert load_state(empty) == {}
    empty.write_text(" \n", encoding="utf-8")
    assert load_state(empty) == {}


def test_load_state_malformed_and_wrong_schema(tmp_path):
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_state(broken)
    truncated = tmp_path / "trunc.json"
    truncated.write_text('{"a":', encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_state(truncated)
    as_list = tmp_path / "list.json"
    as_list.write_text("[1, 2]", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        load_state(as_list)
    as_null = tmp_path / "null.json"
    as_null.write_text("null", encoding="utf-8")
    with pytest.raises(ValueError, match="JSON object"):
        load_state(as_null)


def test_load_state_directory_and_duplicate_keys(tmp_path):
    with pytest.raises(ValueError, match="directory"):
        load_state(tmp_path)
    dup = tmp_path / "dup.json"
    dup.write_text('{"a": 1, "a": 2}', encoding="utf-8")
    assert load_state(dup) == {"a": 2}


def test_load_state_bom_and_unicode(tmp_path):
    path = tmp_path / "bom.json"
    path.write_bytes(b"\xef\xbb\xbf" + json.dumps({"t": "Café 📚"}).encode("utf-8"))
    assert load_state(path) == {"t": "Café 📚"}


def test_save_state_creates_parents_and_rejects_bad_values(tmp_path):
    path = tmp_path / "nested" / "state.json"
    save_state(path, {"k": {"price": 1.5, "title": "t"}})
    assert load_state(path)["k"]["price"] == 1.5
    with pytest.raises(TypeError):
        save_state(path, ["not", "a", "dict"])
    with pytest.raises(ValueError):
        save_state(path, {"n": float("nan")})
    with pytest.raises(ValueError):
        save_state(path, {"n": float("inf")})


def test_check_rejects_bad_inputs():
    with pytest.raises(TypeError):
        monitor.check(None)
    with pytest.raises(TypeError):
        monitor.check([("only",)])
    with pytest.raises(TypeError):
        monitor.check([("a", "b", "c")])
    with pytest.raises(TypeError):
        monitor.check([("a", 1)])
    with pytest.raises(TypeError):
        monitor.check([], previous=[1, 2, 3])
    with pytest.raises(TypeError):
        monitor.check([], previous="nope")


def test_check_no_change_and_empty_pairs(monkeypatch):
    _patch(monkeypatch, {"u1": (100.0, True)})
    prev = {"fake:u1": {"price": 100.0, "in_stock": True, "title": "t"}}
    res = monitor.check([("fake", "u1")], previous=prev)
    assert res.events == []
    assert monitor.check([], previous={}).events == []


def test_check_corrupt_snapshot_is_reported(monkeypatch):
    _patch(monkeypatch, {"u1": (100.0, True)})
    prev = {"fake:u1": "not-an-object"}
    res = monitor.check([("fake", "u1")], previous=prev)
    assert res.events[0].kind == "error"
    assert res.state["fake:u1"]["price"] == 100.0


def test_check_missing_old_fields_count_as_change(monkeypatch):
    _patch(monkeypatch, {"u1": (90.0, True)})
    prev = {"fake:u1": {}}
    res = monitor.check([("fake", "u1")], previous=prev)
    kinds = sorted(e.kind for e in res.events)
    assert kinds == ["price", "stock"]


def test_check_unicode_title_roundtrip(monkeypatch, tmp_path):
    class TitleAdapter:
        def __init__(self, *a, **k):
            pass

        def product(self, url):
            return Product(
                channel="fake",
                id="1",
                title="日本語 🔥",
                url=url,
                offers=[Offer(price=1.0, in_stock=True)],
            )

    monkeypatch.setattr(monitor, "get_adapter", lambda channel, client=None: TitleAdapter())
    res = monitor.check([("fake", "https://example.com/p")], previous={})
    path = tmp_path / "state.json"
    save_state(path, res.state)
    loaded = load_state(path)
    key = "fake:https://example.com/p"
    assert loaded[key]["title"] == "日本語 🔥"


def test_check_thousands_of_pairs(monkeypatch):
    FakeAdapter.table = {f"u{i}": (float(i), True) for i in range(2500)}
    monkeypatch.setattr(monitor, "get_adapter", lambda channel, client=None: FakeAdapter())
    pairs = [("fake", f"u{i}") for i in range(2500)]
    res = monitor.check(pairs, previous={})
    assert len(res.events) == 2500
    assert all(e.kind == "new" for e in res.events)
    assert res.state["fake:u2499"]["price"] == 2499.0


def test_error_detail_is_capped(monkeypatch):
    class Boom:
        def __init__(self, *a, **k):
            pass

        def product(self, url):
            raise RuntimeError("x" * 500)

    monkeypatch.setattr(monitor, "get_adapter", lambda channel, client=None: Boom())
    res = monitor.check([("fake", "u")], previous={})
    assert res.events[0].kind == "error"
    assert len(res.events[0].detail) == 200
