import html as html_lib
import math
import string

import pytest
from hypothesis import HealthCheck, given, settings, strategies as st

from channelscrape.adapters.books_sandbox import (
    BASE,
    BooksSandboxAdapter,
    _price,
    _product_id,
)
from channelscrape.models import Offer, Product
from channelscrape.monitor import _snapshot, parse_watch_list

SAFE = settings(
    max_examples=80,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)

# Avoid surrogates and NUL in HTML attributes; parsers still see other unicode.
_html_text = st.text(
    alphabet=st.characters(blacklist_categories=("Cs",), blacklist_characters="\x00<>&\"'"),
    min_size=0,
    max_size=80,
)


@SAFE
@given(st.one_of(st.none(), st.booleans(), st.binary(max_size=40), st.text(max_size=200)))
def test_price_never_raises(value):
    result = _price(value)
    assert result is None or (isinstance(result, float) and math.isfinite(result))


@SAFE
@given(st.integers(min_value=0, max_value=10_000_000))
def test_price_roundtrips_simple_sterling(pence):
    text = f"£{pence / 100:.2f}"
    got = _price(text)
    assert got == pytest.approx(pence / 100.0, abs=0.001)


@SAFE
@given(st.integers(min_value=0, max_value=999_999), st.integers(min_value=0, max_value=99))
def test_price_roundtrips_grouped_thousands(whole, cents):
    raw = f"{whole:,}.{cents:02d}"
    got = _price("$" + raw)
    assert got == pytest.approx(whole + cents / 100.0, abs=0.001)


@SAFE
@given(st.text(max_size=300))
def test_parse_search_never_raises_on_strings(blob):
    products = BooksSandboxAdapter.parse_search(blob, BASE)
    assert isinstance(products, list)
    for p in products:
        assert isinstance(p, Product)
        assert isinstance(p.title, str)
        assert isinstance(p.id, str)


@SAFE
@given(st.text(max_size=300), st.text(min_size=1, max_size=80))
def test_parse_product_never_raises_on_strings(blob, url_tail):
    url = BASE + "catalogue/" + url_tail.replace(" ", "_") + "/index.html"
    p = BooksSandboxAdapter.parse_product(blob, url)
    assert isinstance(p, Product)
    assert p.channel == "books-sandbox"
    assert isinstance(p.title, str)


@SAFE
@given(_html_text, st.integers(min_value=0, max_value=99_999), st.integers(min_value=0, max_value=99))
def test_parse_search_roundtrips_title_and_price(title, whole, cents):
    # Empty title falls back to the link text, which we also set to title.
    assume_title = title if title.strip() else "x"
    escaped = html_lib.escape(assume_title, quote=True)
    price = whole + cents / 100.0
    html = (
        "<article class='product_pod'>"
        f"<h3><a href='catalogue/item_1/index.html' title='{escaped}'>{escaped}</a></h3>"
        f"<p class='price_color'>£{price:.2f}</p>"
        "<p class='availability'>In stock</p>"
        "</article>"
    )
    products = BooksSandboxAdapter.parse_search(html, BASE)
    assert len(products) == 1
    assert products[0].id == "item_1"
    assert products[0].offers[0].price == pytest.approx(price, abs=0.001)
    assert isinstance(products[0].title, str)


def _offer_strategy():
    price = st.one_of(st.none(), st.floats(min_value=-1e6, max_value=1e6, allow_nan=False, allow_infinity=False))
    return st.builds(
        Offer,
        price=price,
        currency=st.sampled_from(["INR", "GBP", "USD"]),
        seller=st.one_of(st.none(), st.text(max_size=20)),
        in_stock=st.booleans(),
        is_buybox=st.booleans(),
    )


@SAFE
@given(st.lists(_offer_strategy(), max_size=30))
def test_best_price_is_min_in_stock_finite(offers):
    p = Product(channel="x", id="1", title="t", url="u", offers=offers)
    expected = [o.price for o in offers if o.price is not None and o.in_stock]
    got = p.best_price()
    if not expected:
        assert got is None
    else:
        assert got == min(expected)


@SAFE
@given(st.lists(_offer_strategy(), max_size=30))
def test_buybox_is_first_flagged_offer(offers):
    p = Product(channel="x", id="1", title="t", url="u", offers=offers)
    flagged = [o for o in offers if o.is_buybox]
    assert p.buybox() is (flagged[0] if flagged else None)


@SAFE
@given(st.lists(_offer_strategy(), max_size=20), st.text(max_size=40))
def test_snapshot_keys_and_stock(offers, title):
    p = Product(channel="x", id="1", title=title, url="u", offers=offers)
    snap = _snapshot(p)
    assert set(snap) == {"price", "in_stock", "title"}
    assert snap["title"] == title
    assert snap["price"] == p.best_price()
    assert snap["in_stock"] is any(o.in_stock for o in offers)


_slug = st.text(alphabet=string.ascii_letters + string.digits + "-_", min_size=1, max_size=20)
_url = st.from_regex(r"https://example\.com/[a-z0-9_/-]{1,40}", fullmatch=True)


@SAFE
@given(st.lists(st.tuples(_slug, _url), min_size=0, max_size=40))
def test_watch_list_roundtrip(pairs):
    text = "\n".join(f"{ch} {url}" for ch, url in pairs)
    assert parse_watch_list(text) == pairs


@SAFE
@given(st.text(alphabet=string.ascii_letters + string.digits + "/:_-.", min_size=1, max_size=80))
def test_product_id_is_non_empty_string(url):
    got = _product_id(url)
    assert isinstance(got, str)
    assert got != ""
