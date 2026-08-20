from pathlib import Path

from channelscrape.adapters.books_sandbox import BASE, BooksSandboxAdapter

FIX = Path(__file__).parent / "fixtures"


def test_parse_search_extracts_products():
    html = (FIX / "books_search.html").read_text(encoding="utf-8")
    products = BooksSandboxAdapter.parse_search(html, BASE)
    assert len(products) == 2
    first = products[0]
    assert first.title == "A Light in the Attic"
    assert first.url == BASE + "catalogue/a-light-in-the-attic_1000/index.html"
    assert first.offers[0].price == 51.77
    assert first.offers[0].currency == "GBP"
    assert first.offers[0].in_stock is True


def test_parse_product_reads_quantity():
    html = (FIX / "books_product.html").read_text(encoding="utf-8")
    url = BASE + "catalogue/a-light-in-the-attic_1000/index.html"
    p = BooksSandboxAdapter.parse_product(html, url)
    assert p.title == "A Light in the Attic"
    assert p.best_price() == 51.77
    assert p.offers[0].in_stock is True


def test_adapter_registered():
    from channelscrape.adapters import channels

    assert "books-sandbox" in channels()
