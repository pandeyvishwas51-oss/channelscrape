import json
import math

import pytest

from channelscrape.base import BaseAdapter
from channelscrape.models import Availability, Offer, Product


def _product(**kwargs):
    base = dict(channel="x", id="1", title="t", url="u")
    base.update(kwargs)
    return Product(**base)


def test_missing_required_fields_fail():
    with pytest.raises(TypeError):
        Product(channel="x", id="1", title="t")


def test_wrong_types_on_product_fields():
    with pytest.raises(TypeError):
        _product(channel=None)
    with pytest.raises(TypeError):
        _product(id=1)
    with pytest.raises(TypeError):
        _product(title=["list"])
    with pytest.raises(TypeError):
        _product(url=b"http://x")
    with pytest.raises(TypeError):
        _product(offers="not-a-list")
    with pytest.raises(TypeError):
        _product(image=123)
    with pytest.raises(TypeError):
        _product(rating="good")


def test_none_offers_treated_as_empty():
    p = _product(offers=None)
    assert p.offers == []
    assert p.best_price() is None
    assert p.buybox() is None


def test_extra_field_rejected():
    with pytest.raises(TypeError):
        Offer(price=1.0, not_a_field=True)
    with pytest.raises(TypeError):
        _product(sku="abc")


def test_offer_rejects_non_finite_and_bool_price():
    with pytest.raises(TypeError):
        Offer(price=float("nan"))
    with pytest.raises(TypeError):
        Offer(price=float("inf"))
    with pytest.raises(TypeError):
        Offer(price=True)
    with pytest.raises(TypeError):
        Offer(price="10.0")
    with pytest.raises(TypeError):
        Offer(currency=None)
    with pytest.raises(TypeError):
        Offer(in_stock=1)
    with pytest.raises(TypeError):
        Offer(is_buybox="yes")
    with pytest.raises(TypeError):
        Offer(seller=12)


def test_offer_zero_and_negative_prices():
    assert Offer(price=0).price == 0.0
    assert Offer(price=-0.01).price == -0.01
    assert Offer(price=10).price == 10.0


def test_best_price_empty_and_all_none():
    assert _product(offers=[]).best_price() is None
    assert _product(offers=[Offer(price=None)]).best_price() is None
    assert _product(offers=[Offer(price=5.0, in_stock=False)]).best_price() is None


def test_best_price_zero_is_a_real_price():
    p = _product(offers=[Offer(price=0.0, in_stock=True)])
    assert p.best_price() == 0.0


def test_best_price_huge_but_finite():
    p = _product(offers=[Offer(price=1e308, in_stock=True)])
    assert p.best_price() == 1e308


def test_buybox_none_and_first_wins():
    a = Offer(price=1.0, is_buybox=True)
    b = Offer(price=2.0, is_buybox=True)
    assert _product(offers=[]).buybox() is None
    assert _product(offers=[Offer(price=1.0), a, b]).buybox() is a


def test_unicode_emoji_control_in_text_fields():
    title = "Café 📚\u2603\x00\x07 mix"
    p = _product(title=title, id="id-日本語", channel="ch-é")
    d = p.to_dict()
    assert d["title"] == title
    assert d["id"] == "id-日本語"
    roundtrip = json.loads(json.dumps(d, ensure_ascii=False))
    assert roundtrip["title"] == title


def test_availability_bounds():
    Availability(in_stock=True)
    Availability(in_stock=False, quantity=0, note="")
    Availability(in_stock=True, quantity=10**9, note="plenty")
    with pytest.raises(ValueError):
        Availability(in_stock=True, quantity=-1)
    with pytest.raises(ValueError):
        Availability(in_stock=True, quantity=True)
    with pytest.raises(TypeError):
        Availability(in_stock=True, note=None)
    with pytest.raises(TypeError):
        Availability(in_stock=1)


def test_adapter_availability_none_and_mixed_stock():
    class Tiny(BaseAdapter):
        channel = "tiny"

        def search(self, query):
            return []

        def product(self, url_or_id):
            return _product()

    tiny = Tiny(client=type("C", (), {"close": lambda self: None})())
    with pytest.raises(TypeError):
        tiny.availability(None)
    assert tiny.availability(_product(offers=[])).in_stock is False
    assert tiny.availability(_product(offers=None)).in_stock is False
    assert tiny.availability(_product(offers=[Offer(in_stock=False)])).in_stock is False
    assert tiny.availability(_product(offers=[Offer(in_stock=False), Offer(in_stock=True)])).in_stock is True


def test_to_dict_does_not_emit_nan():
    p = _product(offers=[Offer(price=1.5)])
    dumped = json.dumps(p.to_dict(), allow_nan=False)
    assert "1.5" in dumped


def test_rating_zero_and_rejects_nan():
    assert _product(rating=0).rating == 0.0
    with pytest.raises(TypeError):
        _product(rating=math.nan)
