from datetime import date

import pandas as pd

from quant_workbench.backtest.history_runner import run_history_backtest
from quant_workbench.config.loader import load_config
from quant_workbench.data.history_store import LocalHistoryStore


def test_run_history_backtest_uses_cached_real_history_schema(tmp_path):
    store = LocalHistoryStore(tmp_path)
    tickers = ["000001.SZ", "000002.SZ", "600000.SH"]
    dates = [date(2026, 5, 27), date(2026, 5, 28), date(2026, 5, 29)]
    rows = []
    for day_index, trade_date in enumerate(dates):
        for ticker_index, ticker in enumerate(tickers):
            base = 10 + ticker_index + day_index * 0.2
            rows.append(
                {
                    "date": trade_date,
                    "ticker": ticker,
                    "open": base,
                    "high": base + 0.5,
                    "low": base - 0.5,
                    "close": base + 0.2,
                    "turnover_value": 100000000 + ticker_index * 10000000,
                    "is_suspended": False,
                    "is_limit_up": False,
                    "is_limit_down": False,
                }
            )
    store.save_daily_bars(pd.DataFrame(rows))
    store.save_stock_infos(
        pd.DataFrame(
            [
                {
                    "ticker": ticker,
                    "name": ticker,
                    "market": "CN",
                    "list_date": date(1990, 1, 1),
                    "is_st": False,
                    "exchange": "SSE" if ticker.endswith(".SH") else "SZSE",
                }
                for ticker in tickers
            ]
        )
    )
    store.save_index_bars(
        pd.DataFrame(
            [
                {
                    "date": trade_date,
                    "symbol": "000985.CSI",
                    "close": 5000 + index * 10,
                    "return": 0.2,
                }
                for index, trade_date in enumerate(dates)
            ]
        )
    )
    config = load_config()
    config["portfolio"]["target_holdings"] = 2

    result = run_history_backtest(store, dates[0], dates[-1], config)

    assert result["equity_curve"]["date"].tolist() == dates
    assert result["metrics"]["trade_count"] > 0
    assert result["metrics"]["end_nav"] > 0
    assert set(result["metrics"]) >= {
        "total_return",
        "benchmark_return",
        "excess_return",
        "max_drawdown",
        "turnover_ratio",
    }
    assert result["trades"]


def test_run_history_backtest_allows_missing_benchmark_cache(tmp_path):
    store = LocalHistoryStore(tmp_path)
    trade_dates = [date(2026, 5, 28), date(2026, 5, 29)]
    store.save_daily_bars(
        pd.DataFrame(
            [
                {
                    "date": trade_date,
                    "ticker": "000001.SZ",
                    "open": 10 + index,
                    "high": 10.5 + index,
                    "low": 9.5 + index,
                    "close": 10.2 + index,
                    "turnover_value": 100000000,
                    "is_suspended": False,
                    "is_limit_up": False,
                    "is_limit_down": False,
                }
                for index, trade_date in enumerate(trade_dates)
            ]
        )
    )
    store.save_stock_infos(
        pd.DataFrame(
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
    )

    result = run_history_backtest(store, trade_dates[0], trade_dates[-1], load_config())

    assert result["metrics"]["benchmark_return"] == 0.0
    assert result["equity_curve"]["benchmark_close"].isna().all()
