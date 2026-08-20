import channelscrape.monitor as monitor
from channelscrape.models import Offer, Product


class FakeAdapter:
    """Returns a product whose price/stock we control per URL."""

    table: dict[str, tuple[float, bool]] = {}

    def __init__(self, *a, **k):
        pass

    def product(self, url):
        price, in_stock = self.table[url]
        return Product(channel="fake", id=url, title="t", url=url,
                       offers=[Offer(price=price, in_stock=in_stock)])


def _patch(monkeypatch, table):
    FakeAdapter.table = table
    monkeypatch.setattr(monitor, "get_adapter", lambda channel, client=None: FakeAdapter())


def test_first_run_reports_new(monkeypatch):
    _patch(monkeypatch, {"u1": (100.0, True)})
    res = monitor.check([("fake", "u1")], previous={})
    kinds = [e.kind for e in res.events]
    assert kinds == ["new"]
    assert res.state["fake:u1"]["price"] == 100.0


def test_price_and_stock_changes(monkeypatch):
    _patch(monkeypatch, {"u1": (90.0, False)})
    prev = {"fake:u1": {"price": 100.0, "in_stock": True, "title": "t"}}
    res = monitor.check([("fake", "u1")], previous=prev)
    kinds = sorted(e.kind for e in res.events)
    assert kinds == ["price", "stock"]


def test_error_is_reported_not_raised(monkeypatch):
    _patch(monkeypatch, {})  # url missing -> KeyError inside product()
    res = monitor.check([("fake", "missing")], previous={})
    assert res.events[0].kind == "error"
