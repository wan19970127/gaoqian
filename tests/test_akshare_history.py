from datetime import date

import pandas as pd
import pytest

from quant_workbench.data.akshare_history import AkShareHistoryDownloader
from quant_workbench.data.akshare_provider import AkShareProviderError


class FakeAkHistory:
    def __init__(self):
        self.stock_calls = []
        self.index_calls = []

    def stock_info_a_code_name(self):
        return pd.DataFrame(
            [
                {"code": "000001", "name": "平安银行"},
                {"code": "600000", "name": "浦发银行"},
            ]
        )

    def stock_zh_a_hist(self, **kwargs):
        self.stock_calls.append(kwargs)
        if kwargs["symbol"] == "600000":
            return pd.DataFrame()
        return pd.DataFrame(
            [
                {
                    "日期": "2026-05-28",
                    "股票代码": "000001",
                    "开盘": 10.0,
                    "收盘": 10.5,
                    "最高": 10.8,
                    "最低": 9.9,
                    "成交额": 100000000,
                    "涨跌幅": 9.9,
                },
                {
                    "日期": "2026-05-29",
                    "股票代码": "000001",
                    "开盘": 10.6,
                    "收盘": 10.2,
                    "最高": 10.7,
                    "最低": 10.0,
                    "成交额": 120000000,
                    "涨跌幅": -1.0,
                },
            ]
        )

    def index_zh_a_hist(self, **kwargs):
        self.index_calls.append(kwargs)
        return pd.DataFrame(
            [
                {
                    "日期": "2026-05-28",
                    "开盘": 5000,
                    "收盘": 5010,
                    "最高": 5020,
                    "最低": 4990,
                    "成交额": 1,
                    "涨跌幅": 0.2,
                },
                {
                    "日期": "2026-05-29",
                    "开盘": 5010,
                    "收盘": 4990,
                    "最高": 5030,
                    "最低": 4980,
                    "成交额": 1,
                    "涨跌幅": -0.4,
                },
            ]
        )


def test_akshare_history_downloader_normalizes_real_stock_history_columns():
    fake_ak = FakeAkHistory()
    downloader = AkShareHistoryDownloader(ak_module=fake_ak, timeout=3)

    bars = downloader.download_daily_bars(
        ["000001.SZ", "600000.SH"],
        date(2026, 5, 28),
        date(2026, 5, 29),
    )

    assert [call["symbol"] for call in fake_ak.stock_calls] == ["000001", "600000"]
    assert fake_ak.stock_calls[0]["timeout"] == 3
    assert bars["ticker"].tolist() == ["000001.SZ", "000001.SZ"]
    assert bars["date"].tolist() == [date(2026, 5, 28), date(2026, 5, 29)]
    assert bars["close"].tolist() == [10.5, 10.2]
    assert bars["is_limit_up"].tolist() == [True, False]


def test_akshare_history_downloader_normalizes_index_history_columns():
    fake_ak = FakeAkHistory()
    downloader = AkShareHistoryDownloader(ak_module=fake_ak)

    bars = downloader.download_index_bars(
        "000985.CSI",
        date(2026, 5, 28),
        date(2026, 5, 29),
    )

    assert fake_ak.index_calls == [
        {
            "symbol": "000985",
            "period": "daily",
            "start_date": "20260528",
            "end_date": "20260529",
        }
    ]
    assert bars.to_dict("records") == [
        {"date": date(2026, 5, 28), "symbol": "000985.CSI", "close": 5010, "return": 0.2},
        {"date": date(2026, 5, 29), "symbol": "000985.CSI", "close": 4990, "return": -0.4},
    ]


def test_akshare_history_downloader_raises_when_no_stock_rows():
    class EmptyAk(FakeAkHistory):
        def stock_zh_a_hist(self, **kwargs):
            return pd.DataFrame()

    downloader = AkShareHistoryDownloader(ak_module=EmptyAk())

    with pytest.raises(AkShareProviderError, match="no stock history downloaded"):
        downloader.download_daily_bars(
            ["000001.SZ"],
            date(2026, 5, 28),
            date(2026, 5, 29),
        )
