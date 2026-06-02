from datetime import date

import pandas as pd

from quant_workbench.data.history_store import HistoricalCsvProvider, LocalHistoryStore


def sample_daily_bars():
    return pd.DataFrame(
        [
            {
                "date": date(2026, 5, 28),
                "ticker": "000001.SZ",
                "open": 10.0,
                "high": 10.5,
                "low": 9.8,
                "close": 10.2,
                "turnover_value": 100000000,
                "is_suspended": False,
                "is_limit_up": False,
                "is_limit_down": False,
            },
            {
                "date": date(2026, 5, 29),
                "ticker": "000001.SZ",
                "open": 10.3,
                "high": 10.8,
                "low": 10.1,
                "close": 10.6,
                "turnover_value": 120000000,
                "is_suspended": False,
                "is_limit_up": False,
                "is_limit_down": False,
            },
        ]
    )


def sample_stock_infos():
    return pd.DataFrame(
        [
            {
                "ticker": "000001.SZ",
                "name": "平安银行",
                "market": "CN",
                "list_date": date(1991, 4, 3),
                "is_st": False,
                "exchange": "SZSE",
            }
        ]
    )


def test_local_history_store_roundtrips_daily_bars_and_stock_infos(tmp_path):
    store = LocalHistoryStore(tmp_path)

    store.save_daily_bars(sample_daily_bars())
    store.save_stock_infos(sample_stock_infos())

    bars = store.read_daily_bars(as_of_date=date(2026, 5, 29))
    infos = store.read_stock_infos()

    assert bars["ticker"].tolist() == ["000001.SZ"]
    assert bars["date"].tolist() == [date(2026, 5, 29)]
    assert bars["close"].tolist() == [10.6]
    assert infos["ticker"].tolist() == ["000001.SZ"]
    assert infos["is_st"].tolist() == [False]


def test_historical_csv_provider_reads_single_day_schema(tmp_path):
    store = LocalHistoryStore(tmp_path)
    store.save_daily_bars(sample_daily_bars())
    store.save_stock_infos(sample_stock_infos())
    store.save_index_bars(
        pd.DataFrame(
            [
                {
                    "date": date(2026, 5, 29),
                    "symbol": "000985.CSI",
                    "close": 5000.0,
                    "return": 1.2,
                }
            ]
        )
    )
    provider = HistoricalCsvProvider(store)

    daily = provider.get_daily_bars(date(2026, 5, 29))
    heat = provider.get_heat_scores(date(2026, 5, 29))
    index = provider.get_index_bars("000985.CSI", date(2026, 5, 29))

    assert "date" not in daily.columns
    assert daily["ticker"].tolist() == ["000001.SZ"]
    assert heat.to_dict("records") == [{"ticker": "000001.SZ", "heat_score": 100.0}]
    assert index.to_dict("records") == [
        {"symbol": "000985.CSI", "close": 5000.0, "return": 1.2}
    ]
