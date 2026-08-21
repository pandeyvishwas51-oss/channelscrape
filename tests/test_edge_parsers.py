from pathlib import Path

import pytest

from channelscrape.adapters.books_sandbox import (
    BASE,
    BooksSandboxAdapter,
    _price,
    _product_id,
)
from channelscrape.adapters.marketplace_template import MarketplaceTemplateAdapter

FIX = Path(__file__).parent / "fixtures"


def test_price_none_empty_and_wrong_type():
    assert _price(None) is None
    assert _price("") is None
    assert _price("   ") is None
    assert _price(".") is None
    assert _price("..") is None
    assert _price("abc") is None
    assert _price(True) is None
    assert _price([]) is None
    assert _price({}) is None


def test_price_currency_and_commas():
    assert _price("£51.77") == 51.77
    assert _price("$1,234.56") == 1234.56
    assert _price("INR 99") == 99.0
    assert _price(0) == 0.0
    assert _price(51.77) == 51.77
    assert _price(b"12.50") == 12.5


def test_price_does_not_glue_letters_into_a_number():
    # Previously "1e10" lost the 'e' and became 110. Scientific notation is 1e10.
    assert _price("1e10") == 1e10
    assert _price("12.34.56") is None
    assert _price("£51.77 leftover") == 51.77


def test_price_unicode_digits_do_not_crash():
    assert _price("５１.７７") is None or isinstance(_price("５１.７７"), float)
    assert _price("\x00") is None
    assert _price("🔥") is None
    assert _price("–") is None


def test_price_huge_digit_string_is_not_inf():
    assert _price("1" * 5000) is None
    assert _price("inf") is None
    assert _price("NaN") is None
    assert _price("-") is None


def test_price_negative_keeps_the_sign():
    assert _price("-10.5") == -10.5


def test_product_id_skips_index_and_trailing_slash():
    assert _product_id("https://books.toscrape.com/catalogue/foo_1/index.html") == "foo_1"
    assert _product_id("https://books.toscrape.com/catalogue/foo_1/") == "foo_1"
    assert _product_id("https://books.toscrape.com/catalogue/foo_1") == "foo_1"
    assert _product_id("catalogue/foo_1/index.html") == "foo_1"
    assert _product_id("https://books.toscrape.com") == "https://books.toscrape.com"


def test_parse_search_none_and_wrong_type():
    with pytest.raises(TypeError):
        BooksSandboxAdapter.parse_search(None, BASE)
    with pytest.raises(TypeError):
        BooksSandboxAdapter.parse_search(123, BASE)
    with pytest.raises(ValueError):
        BooksSandboxAdapter.parse_search("<html></html>", "")
    with pytest.raises(ValueError):
        BooksSandboxAdapter.parse_search("<html></html>", None)


def test_parse_search_empty_truncated_wrong_schema():
    assert BooksSandboxAdapter.parse_search("", BASE) == []
    assert BooksSandboxAdapter.parse_search("<html><body>", BASE) == []
    assert BooksSandboxAdapter.parse_search("not html at all", BASE) == []
    assert BooksSandboxAdapter.parse_search("<div class='card'><a href='x'>t</a></div>", BASE) == []
    assert BooksSandboxAdapter.parse_search("<article class='product_pod'></article>", BASE) == []


def test_parse_search_bytes_and_control_chars():
    html = (FIX / "books_search.html").read_text(encoding="utf-8")
    from_bytes = BooksSandboxAdapter.parse_search(html.encode("utf-8"), BASE)
    assert len(from_bytes) == 2
    messy = "<article class='product_pod'><h3><a href='c/x_1/index.html' title='A\x00B'>x</a></h3></article>"
    products = BooksSandboxAdapter.parse_search(messy, BASE)
    assert len(products) == 1
    assert isinstance(products[0].title, str)


def test_parse_search_unicode_emoji_titles():
    html = (
        "<article class='product_pod'>"
        "<h3><a href='catalogue/snow_1/index.html' title='Café 📚 snowman \u2603'>x</a></h3>"
        "<p class='price_color'>£3.50</p>"
        "<p class='availability'>In stock</p>"
        "</article>"
    )
    products = BooksSandboxAdapter.parse_search(html, BASE)
    assert products[0].title == "Café 📚 snowman \u2603"
    assert products[0].offers[0].price == 3.50
    assert products[0].id == "snow_1"


def test_parse_search_missing_price_and_out_of_stock():
    html = (
        "<article class='product_pod'>"
        "<h3><a href='catalogue/gone_1/index.html' title='Gone'>Gone</a></h3>"
        "<p class='availability'>Out of stock</p>"
        "</article>"
    )
    products = BooksSandboxAdapter.parse_search(html, BASE)
    assert products[0].offers[0].price is None
    assert products[0].offers[0].in_stock is False


def test_parse_search_trailing_slash_id_is_not_catalogue():
    html = (
        "<article class='product_pod'>"
        "<h3><a href='catalogue/foo_1/' title='Foo'>Foo</a></h3>"
        "<p class='price_color'>£1.00</p>"
        "<p class='availability'>In stock</p>"
        "</article>"
    )
    products = BooksSandboxAdapter.parse_search(html, BASE)
    assert products[0].id == "foo_1"


def test_parse_product_none_empty_truncated():
    with pytest.raises(TypeError):
        BooksSandboxAdapter.parse_product(None, BASE)
    with pytest.raises(ValueError):
        BooksSandboxAdapter.parse_product("<html></html>", "")
    empty = BooksSandboxAdapter.parse_product("", BASE + "catalogue/x_1/index.html")
    assert empty.title == ""
    assert empty.best_price() is None
    assert empty.offers[0].in_stock is False
    truncated = BooksSandboxAdapter.parse_product("<div class='product_main'><h1>Half", BASE + "x/index.html")
    assert isinstance(truncated.title, str)


def test_parse_product_out_of_stock_and_no_main():
    html = "<p class='price_color'>£9.99</p><p class='availability'>Out of stock</p>"
    p = BooksSandboxAdapter.parse_product(html, BASE + "catalogue/x_1/index.html")
    assert p.offers[0].in_stock is False
    assert p.best_price() is None
    assert p.offers[0].price == 9.99


def test_parse_product_unicode_title():
    html = "<div class='product_main'><h1>日本語 🔥</h1><p class='price_color'>£1.00</p></div>"
    p = BooksSandboxAdapter.parse_product(html, BASE + "catalogue/jp_1/index.html")
    assert p.title == "日本語 🔥"


def test_parse_search_stress_thousands_of_items():
    n = 3000
    cards = []
    for i in range(n):
        cards.append(
            "<article class='product_pod'>"
            f"<h3><a href='catalogue/item_{i}/index.html' title='Item {i}'>Item {i}</a></h3>"
            f"<p class='price_color'>£{(i % 50) + 0.5:.2f}</p>"
            "<p class='availability'>In stock</p>"
            "</article>"
        )
    html = "<html><body>" + "".join(cards) + "</body></html>"
    products = BooksSandboxAdapter.parse_search(html, BASE)
    assert len(products) == n
    assert products[0].id == "item_0"
    assert products[-1].id == f"item_{n - 1}"
    assert products[10].offers[0].price == 10.5


def test_parse_search_very_long_title():
    title = "A" * 80_000 + " 📚"
    html = (
        "<article class='product_pod'>"
        f"<h3><a href='catalogue/long_1/index.html' title='{title}'>x</a></h3>"
        "<p class='price_color'>£1.00</p>"
        "</article>"
    )
    products = BooksSandboxAdapter.parse_search(html, BASE)
    assert products[0].title == title
    assert len(products[0].title) == 80_002


def test_search_query_none_empty_wrong_type_and_unicode():
    html = (FIX / "books_search.html").read_text(encoding="utf-8")

    class FakeClient:
        def get(self, url):
            return html

        def close(self):
            pass

    adapter = BooksSandboxAdapter(client=FakeClient())
    assert len(adapter.search(None)) == 2
    assert len(adapter.search("")) == 2
    assert len(adapter.search("   ")) == 2
    assert len(adapter.search("  LIGHT  ")) == 1
    assert adapter.search("no-such-title-xyz") == []
    assert adapter.search("📚") == []
    with pytest.raises(TypeError):
        adapter.search(123)


def test_product_rejects_empty_and_none():
    class FakeClient:
        def get(self, url):
            raise AssertionError("should not fetch")

        def close(self):
            pass

    adapter = BooksSandboxAdapter(client=FakeClient())
    with pytest.raises(ValueError):
        adapter.product(None)
    with pytest.raises(ValueError):
        adapter.product("")
    with pytest.raises(ValueError):
        adapter.product("   ")


def test_product_fetches_relative_id_and_absolute_url():
    seen = []

    class FakeClient:
        def get(self, url):
            seen.append(url)
            return "<div class='product_main'><h1>T</h1><p class='price_color'>£2.00</p></div>"

        def close(self):
            pass

    adapter = BooksSandboxAdapter(client=FakeClient())
    p = adapter.product("catalogue/foo_1/index.html")
    assert p.title == "T"
    assert seen[0].startswith(BASE)
    p2 = adapter.product("https://books.toscrape.com/catalogue/foo_1/index.html")
    assert p2.url.startswith("https://")


def test_marketplace_template_empty_html():
    assert MarketplaceTemplateAdapter.parse_search("") == []
    p = MarketplaceTemplateAdapter.parse_product("<html>", "https://example.com/p/1")
    assert p.channel == "your-channel"
    assert p.title == ""
