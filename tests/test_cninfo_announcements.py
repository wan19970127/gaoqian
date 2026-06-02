from datetime import date

from quant_workbench.data.cninfo_announcements import CninfoAnnouncementProvider


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {
            "announcements": [
                {
                    "announcementTitle": "<em>年度报告</em>",
                    "announcementTime": 1782777600000,
                    "adjunctUrl": "finalpage/2026-06-30/report.pdf",
                }
            ]
        }


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse()


def test_cninfo_announcement_provider_parses_announcements():
    session = FakeSession()
    provider = CninfoAnnouncementProvider(session=session)

    items = provider.fetch_announcements(
        "000001.SZ",
        date(2026, 6, 1),
        date(2026, 6, 30),
    )

    assert session.calls[0][1]["data"]["stock"] == "000001,gssz0000001"
    assert session.calls[0][1]["data"]["column"] == "szse"
    assert session.calls[0][1]["data"]["plate"] == "sz"
    assert items[0].ticker == "000001.SZ"
    assert items[0].title == "年度报告"
    assert items[0].announcement_date == date(2026, 6, 30)
    assert items[0].url.startswith("http://static.cninfo.com.cn/")


def test_cninfo_announcement_provider_returns_empty_when_no_items():
    class EmptyResponse(FakeResponse):
        def json(self):
            return {"announcements": None}

    class EmptySession(FakeSession):
        def post(self, url, **kwargs):
            return EmptyResponse()

    provider = CninfoAnnouncementProvider(session=EmptySession())

    assert provider.fetch_announcements("600000.SH", date(2026, 6, 1), date(2026, 6, 2)) == []
