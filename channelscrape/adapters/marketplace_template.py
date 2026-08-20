"""Template: copy this to add a real channel.

Read this before you point channelscrape at a commercial marketplace:

- Check that marketplace's Terms of Service and robots.txt first. Some sites
  forbid scraping outright. This framework honours robots.txt by default; do not
  turn that off to get around a site that has told you no.
- Prefer an official API where one exists. It is more stable and it is allowed.
- Rate-limit hard, identify yourself honestly in the user agent, and only pull
  data you have a lawful reason to use.
- Do not use this to defeat bot-detection or to harvest personal data.

The framework gives you polite fetching, retries, and typed results. Your job in
an adapter is just to turn a page into `Product` objects.
"""

from __future__ import annotations

from channelscrape.base import BaseAdapter
from channelscrape.models import Offer, Product

# from channelscrape.adapters import register   # uncomment to enable your channel


# @register
class MarketplaceTemplateAdapter(BaseAdapter):
    channel = "your-channel"          # a unique lowercase slug
    SEARCH_URL = "https://example.com/search?q={q}"

    def search(self, query: str) -> list[Product]:
        html = self.client.get(self.SEARCH_URL.format(q=query))
        return self.parse_search(html)

    def product(self, url_or_id: str) -> Product:
        html = self.client.get(url_or_id)
        return self.parse_product(html, url_or_id)

    @staticmethod
    def parse_search(html: str) -> list[Product]:
        # TODO: parse listing cards into Product objects.
        # Keep this pure (html in, list out) so it is unit-testable.
        return []

    @staticmethod
    def parse_product(html: str, url: str) -> Product:
        # TODO: parse one product page.
        return Product(
            channel=MarketplaceTemplateAdapter.channel,
            id=url,
            title="",
            url=url,
            offers=[Offer()],
        )
