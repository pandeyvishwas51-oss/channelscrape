from channelscrape.models import Offer, Product


def test_best_price_ignores_out_of_stock():
    p = Product(
        channel="x", id="1", title="t", url="u",
        offers=[
            Offer(price=100.0, in_stock=False),
            Offer(price=120.0, in_stock=True),
            Offer(price=110.0, in_stock=True, is_buybox=True),
        ],
    )
    assert p.best_price() == 110.0


def test_buybox_selection():
    bb = Offer(price=99.0, in_stock=True, is_buybox=True)
    p = Product(channel="x", id="1", title="t", url="u", offers=[Offer(price=100.0), bb])
    assert p.buybox() is bb


def test_best_price_none_when_no_stock():
    p = Product(channel="x", id="1", title="t", url="u", offers=[Offer(price=100.0, in_stock=False)])
    assert p.best_price() is None


def test_to_dict_roundtrips_offers():
    p = Product(channel="x", id="1", title="t", url="u", offers=[Offer(price=10.0)])
    d = p.to_dict()
    assert d["channel"] == "x"
    assert d["offers"][0]["price"] == 10.0
