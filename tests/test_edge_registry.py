import pytest

from channelscrape.adapters import channels, get_adapter, register
from channelscrape.base import BaseAdapter
from channelscrape.models import Product


def _adapter(name):
    class Built(BaseAdapter):
        channel = name

        def search(self, query):
            return []

        def product(self, url_or_id):
            return Product(channel=name, id="1", title="t", url="https://example.com/p")

    Built.__name__ = f"Adapter_{name.replace('-', '_')}"
    return Built


def test_books_sandbox_is_registered():
    assert "books-sandbox" in channels()
    adapter = get_adapter("books-sandbox")
    try:
        assert adapter.channel == "books-sandbox"
    finally:
        adapter.close()


def test_unknown_and_empty_channel(isolated_registry):
    with pytest.raises(KeyError, match="unknown channel"):
        get_adapter("nope")
    with pytest.raises(KeyError):
        get_adapter("")
    with pytest.raises(KeyError):
        get_adapter("   ")
    with pytest.raises(KeyError):
        get_adapter(None)


def test_register_rejects_base_and_empty(isolated_registry):
    with pytest.raises(ValueError):
        register(_adapter("base"))
    with pytest.raises(ValueError):
        register(_adapter(""))
    with pytest.raises(ValueError):
        register(_adapter("   "))

    class NoChannel(BaseAdapter):
        def search(self, query):
            return []

        def product(self, url_or_id):
            return Product(channel="x", id="1", title="t", url="u")

    with pytest.raises(ValueError):
        register(NoChannel)


def test_register_duplicate_channel_fails(isolated_registry):
    first = _adapter("dup-channel")
    register(first)
    with pytest.raises(ValueError, match="already registered"):
        register(_adapter("dup-channel"))
    # same class is ok
    assert register(first) is first
    assert "dup-channel" in channels()


def test_channels_are_sorted(isolated_registry):
    register(_adapter("zeta"))
    register(_adapter("alpha"))
    names = channels()
    assert names == sorted(names)
    assert names.index("alpha") < names.index("zeta")


def test_get_adapter_strips_name(isolated_registry):
    register(_adapter("padded"))
    adapter = get_adapter("  padded  ")
    try:
        assert adapter.channel == "padded"
    finally:
        adapter.close()
