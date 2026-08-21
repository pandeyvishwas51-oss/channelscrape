import json
from pathlib import Path

import pytest

from channelscrape.cli import main
from channelscrape.models import Offer, Product


class FakeAdapter:
    def __init__(self, *a, **k):
        pass

    def search(self, query):
        return [
            Product(channel="fake", id=str(i), title=f"t{i}", url=f"https://example.com/{i}",
                    offers=[Offer(price=float(i), in_stock=True)])
            for i in range(10)
        ]

    def product(self, url):
        return Product(channel="fake", id="1", title="one", url=url, offers=[Offer(price=3.5)])

    def close(self):
        pass


def test_cli_channels(capsys):
    assert main(["channels"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert "books-sandbox" in out


def test_cli_unknown_channel(capsys):
    assert main(["search", "no-such-channel", "q"]) == 2
    err = capsys.readouterr().err
    assert "unknown channel" in err
    assert main(["product", "no-such-channel", "https://example.com/p"]) == 2


def test_cli_search_limit_and_zero(monkeypatch, capsys):
    monkeypatch.setattr("channelscrape.cli.get_adapter", lambda channel: FakeAdapter())
    assert main(["search", "fake", "q", "--limit", "3"]) == 0
    items = json.loads(capsys.readouterr().out)
    assert len(items) == 3
    assert main(["search", "fake", "q", "--limit", "0"]) == 0
    assert json.loads(capsys.readouterr().out) == []


def test_cli_negative_limit_exits():
    with pytest.raises(SystemExit) as ei:
        main(["search", "fake", "q", "--limit", "-1"])
    assert ei.value.code == 2


def test_cli_product(monkeypatch, capsys):
    monkeypatch.setattr("channelscrape.cli.get_adapter", lambda channel: FakeAdapter())
    assert main(["product", "fake", "https://example.com/p"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["title"] == "one"
    assert data["offers"][0]["price"] == 3.5


def test_cli_monitor_missing_file(capsys, tmp_path):
    assert main(["monitor", str(tmp_path / "nope.txt")]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_cli_monitor_malformed_line(tmp_path, capsys):
    watch = tmp_path / "watch.txt"
    watch.write_text("books-sandbox\n", encoding="utf-8")
    assert main(["monitor", str(watch), "--state", str(tmp_path / "s.json")]) == 2
    assert "expected 'channel url'" in capsys.readouterr().err


def test_cli_monitor_bad_state(tmp_path, capsys, monkeypatch):
    watch = tmp_path / "watch.txt"
    watch.write_text("fake https://example.com/p\n", encoding="utf-8")
    state = tmp_path / "s.json"
    state.write_text("{", encoding="utf-8")
    monkeypatch.setattr("channelscrape.cli.get_adapter", lambda channel, client=None: FakeAdapter())
    assert main(["monitor", str(watch), "--state", str(state)]) == 2
    assert "not valid JSON" in capsys.readouterr().err


def test_cli_monitor_first_run(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("channelscrape.cli.get_adapter", lambda channel, client=None: FakeAdapter())
    monkeypatch.setattr("channelscrape.monitor.get_adapter", lambda channel, client=None: FakeAdapter())
    watch = tmp_path / "watch.txt"
    watch.write_text("# comment\n\nfake https://example.com/p\n", encoding="utf-8")
    state = tmp_path / "nested" / "s.json"
    assert main(["monitor", str(watch), "--state", str(state)]) == 0
    out = capsys.readouterr().out
    assert "[new]" in out
    saved = json.loads(Path(state).read_text(encoding="utf-8"))
    assert "fake:https://example.com/p" in saved


def test_cli_monitor_no_changes(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("channelscrape.cli.get_adapter", lambda channel, client=None: FakeAdapter())
    monkeypatch.setattr("channelscrape.monitor.get_adapter", lambda channel, client=None: FakeAdapter())
    watch = tmp_path / "watch.txt"
    watch.write_text("fake https://example.com/p\n", encoding="utf-8")
    state = tmp_path / "s.json"
    assert main(["monitor", str(watch), "--state", str(state)]) == 0
    capsys.readouterr()
    assert main(["monitor", str(watch), "--state", str(state)]) == 0
    assert "no changes" in capsys.readouterr().out


def test_cli_no_command_exits():
    with pytest.raises(SystemExit):
        main([])
