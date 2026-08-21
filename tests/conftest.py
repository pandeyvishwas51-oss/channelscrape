import pytest


@pytest.fixture
def isolated_registry():
    from channelscrape import adapters as ad

    snap = dict(ad._REGISTRY)
    yield ad
    ad._REGISTRY.clear()
    ad._REGISTRY.update(snap)
