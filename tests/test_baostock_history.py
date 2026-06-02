from datetime import date

import pandas as pd
import pytest

from quant_workbench.data.baostock_history import (
    BaoStockHistoryDownloader,
    BaoStockProviderError,
)


class FakeBaoStockResult:
    def __init__(self, fields, rows, error_code="0", error_msg=""):
        self.fields = fields
        self.rows = rows
        self.error_code = error_code
        self.error_msg = error_msg
        self.index = -1

    def next(self):
        self.index += 1
        return self.index < len(self.rows)

    def get_row_data(self):
        return self.rows[self.index]


class FakeBaoStock:
    def __init__(self):
        self.calls = []
        self.logged_out = False

    def login(self):
        return FakeBaoStockResult([], [])

    def logout(self):
        self.logged_out = True

    def query_history_k_data_plus(self, code, fields, **kwargs):
        self.calls.append((code, fields, kwargs))
        return FakeBaoStockResult(
            fields.split(","),
            [
                [
                    "2026-05-28",
                    code,
                    "10",
                    "10.8",
                    "9.9",
                    "10.5",
                    "100",
                    "100000000",
                    "1.2",
                    "9.9",
                    "0",
                ],
                [
                    "2026-05-29",
                    code,
                    "10.6",
                    "10.7",
                    "10.0",
                    "10.2",
                    "100",
                    "120000000",
                    "1.0",
                    "-1.0",
                    "0",
                ],
            ],
        )


def test_baostock_history_downloader_normalizes_daily_bars():
    fake_bs = FakeBaoStock()
    downloader = BaoStockHistoryDownloader(bs_module=fake_bs)

    bars = downloader.download_daily_bars(
        ["000001.SZ"],
        date(2026, 5, 28),
        date(2026, 5, 29),
    )

    assert fake_bs.calls[0][0] == "sz.000001"
    assert fake_bs.calls[0][2]["start_date"] == "2026-05-28"
    assert fake_bs.logged_out
    assert bars["ticker"].tolist() == ["000001.SZ", "000001.SZ"]
    assert bars["date"].tolist() == [date(2026, 5, 28), date(2026, 5, 29)]
    assert bars["turnover_value"].tolist() == [100000000, 120000000]
    assert bars["is_limit_up"].tolist() == [True, False]


def test_baostock_history_downloader_rejects_bj_ticker():
    downloader = BaoStockHistoryDownloader(bs_module=FakeBaoStock())

    with pytest.raises(BaoStockProviderError, match="excludes"):
        downloader.download_daily_bars(
            ["920001.BJ"],
            date(2026, 5, 28),
            date(2026, 5, 29),
        )
