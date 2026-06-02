from datetime import date

import pandas as pd

from quant_workbench.config.loader import load_config
from quant_workbench.core.models import StockInfo
from quant_workbench.data.base import DataProvider
from quant_workbench.data.mock import MockDataProvider
from quant_workbench.universe.filters import build_universe


EXPECTED_COLUMNS = [
    "ticker",
    "name",
    "market",
    "list_date",
    "is_st",
    "exchange",
    "open",
    "high",
    "low",
    "close",
    "turnover_value",
    "is_suspended",
    "is_limit_up",
    "is_limit_down",
]


def _empty_bars() -> pd.DataFrame:
    return pd.DataFrame(columns=["ticker", *EXPECTED_COLUMNS[6:]])


class EmptyStockInfoProvider(DataProvider):
    def get_stock_infos(self, as_of_date: date) -> list[StockInfo]:
        return []

    def get_daily_bars(self, as_of_date: date) -> pd.DataFrame:
        return _empty_bars()

    def get_index_bars(self, symbol: str, as_of_date: date) -> pd.DataFrame:
        return pd.DataFrame()

    def get_heat_scores(self, as_of_date: date) -> pd.DataFrame:
        return pd.DataFrame()


class EmptyDailyBarsProvider(EmptyStockInfoProvider):
    def get_stock_infos(self, as_of_date: date) -> list[StockInfo]:
        return [
            StockInfo("000001.SZ", "Ping An Bank", "CN", date(1991, 4, 3), False, "SZSE")
        ]


class NonnumericTurnoverProvider(MockDataProvider):
    def get_daily_bars(self, as_of_date: date) -> pd.DataFrame:
        bars = super().get_daily_bars(as_of_date)
        bars["turnover_value"] = bars["turnover_value"].astype(object)
        bars.loc[bars["ticker"] == "000001.SZ", "turnover_value"] = "bad"
        return bars


def test_build_universe_excludes_st_and_bse_names():
    provider = MockDataProvider()
    config = load_config()

    universe = build_universe(provider, date(2026, 5, 31), config)

    assert "000003.SZ" not in set(universe["ticker"])
    assert "430001.BJ" not in set(universe["ticker"])
    assert "000001.SZ" in set(universe["ticker"])


def test_build_universe_handles_empty_stock_infos_with_schema():
    provider = EmptyStockInfoProvider()
    config = load_config()

    universe = build_universe(provider, date(2026, 5, 31), config)

    assert universe.empty
    assert list(universe.columns) == EXPECTED_COLUMNS


def test_build_universe_handles_empty_daily_bars_with_schema():
    provider = EmptyDailyBarsProvider()
    config = load_config()

    universe = build_universe(provider, date(2026, 5, 31), config)

    assert universe.empty
    assert list(universe.columns) == EXPECTED_COLUMNS


def test_build_universe_excludes_nonnumeric_turnover_without_raising():
    provider = NonnumericTurnoverProvider()
    config = load_config()

    universe = build_universe(provider, date(2026, 5, 31), config)

    assert "000001.SZ" not in set(universe["ticker"])
    assert "000002.SZ" in set(universe["ticker"])
