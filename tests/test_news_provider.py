from datetime import date

from quant_workbench.data.news_provider import CompositeEvidenceProvider, RssNewsProvider


RSS_XML = """<?xml version="1.0" encoding="UTF-8"?>
<rss><channel>
  <item>
    <title>000001 平安银行获得政策催化</title>
    <link>https://example.com/a</link>
    <pubDate>Mon, 01 Jun 2026 08:00:00 GMT</pubDate>
    <description>银行板块情绪升温</description>
  </item>
  <item>
    <title>无关新闻</title>
    <link>https://example.com/b</link>
    <pubDate>Mon, 01 Jun 2026 08:00:00 GMT</pubDate>
    <description>其他行业</description>
  </item>
</channel></rss>"""


class FakeResponse:
    content = RSS_XML.encode("utf-8")

    def raise_for_status(self):
        pass


class FakeSession:
    def __init__(self):
        self.calls = []

    def get(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse()


def test_rss_news_provider_filters_by_ticker_and_keyword():
    session = FakeSession()
    provider = RssNewsProvider(
        sources=[{"name": "test", "kind": "rss", "url": "https://example.com/rss"}],
        session=session,
    )

    items = provider.fetch_news(
        "000001.SZ",
        date(2026, 6, 1),
        date(2026, 6, 2),
        keywords=["平安银行"],
    )

    assert session.calls[0][0] == "https://example.com/rss"
    assert len(items) == 1
    assert items[0].title == "000001 平安银行获得政策催化"
    assert items[0].published_date == date(2026, 6, 1)
    assert items[0].source == "test"


def test_composite_evidence_provider_combines_announcements_and_news():
    class FakeAnnouncementProvider:
        def fetch_announcements(self, ticker, start_date, end_date):
            return ["announcement"]

    class FakeNewsProvider:
        def fetch_news(self, ticker, start_date, end_date, keywords=None):
            return ["news"]

    provider = CompositeEvidenceProvider(
        announcement_provider=FakeAnnouncementProvider(),
        news_provider=FakeNewsProvider(),
    )

    assert provider.fetch_announcements(
        "000001.SZ",
        date(2026, 6, 1),
        date(2026, 6, 2),
    ) == ["announcement", "news"]
