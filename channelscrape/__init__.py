"""channelscrape: a pluggable framework for scraping product data from
e-commerce channels, with polite-by-default fetching and an availability
monitor.

Add a channel by writing one adapter class. See adapters/marketplace_template.py.
"""

from channelscrape.models import Availability, Offer, Product
from channelscrape.base import BaseAdapter, ClientConfig, PoliteClient, RobotsError
from channelscrape.adapters import channels, get_adapter, register

__version__ = "0.1.0"

__all__ = [
    "Availability",
    "Offer",
    "Product",
    "BaseAdapter",
    "ClientConfig",
    "PoliteClient",
    "RobotsError",
    "channels",
    "get_adapter",
    "register",
]
