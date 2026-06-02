from datetime import date
from math import inf

import pandas as pd
import pytest

from quant_workbench.backtest.runner import run_one_day
from quant_workbench.config.loader import load_config
from quant_workbench.data.mock import MockDataProvider
from quant_workbench.portfolio.paper_broker import PaperBroker


def make_broker(config):
    return PaperBroker(
        initial_cash=config["portfolio"]["initial_cash"],
        commission_rate=config["costs"]["commission_rate"],
        min_commission=config["costs"]["min_commission"],
        stamp_duty_rate=config["costs"]["stamp_duty_rate"],
        transfer_fee_rate=config["costs"]["transfer_fee_rate"],
    )


class InvalidOpenPriceProvider(MockDataProvider):
    def get_daily_bars(self, as_of_date: date) -> pd.DataFrame:
        bars = super().get_daily_bars(as_of_date)
        bars.loc[bars["ticker"] == "000001.SZ", "open"] = inf
        return bars


class NonnumericOpenPriceProvider(MockDataProvider):
    def get_daily_bars(self, as_of_date: date) -> pd.DataFrame:
        bars = super().get_daily_bars(as_of_date)
        bars["open"] = bars["open"].astype(object)
        bars.loc[bars["ticker"] == "000001.SZ", "open"] = "bad"
        return bars


class NonnumericTurnoverProvider(MockDataProvider):
    def get_daily_bars(self, as_of_date: date) -> pd.DataFrame:
        bars = super().get_daily_bars(as_of_date)
        bars["turnover_value"] = bars["turnover_value"].astype(object)
        bars.loc[bars["ticker"] == "000001.SZ", "turnover_value"] = "bad"
        return bars


def test_run_one_day_returns_report_payload():
    config = load_config()
    provider = MockDataProvider()
    broker = make_broker(config)

    payload = run_one_day(provider, broker, date(2026, 5, 31), config)

    assert "target_portfolio" in payload
    assert "vetoes" in payload
    assert "trades" in payload


def test_run_one_day_trades_update_broker_positions_and_cash():
    config = load_config()
    provider = MockDataProvider()
    broker = make_broker(config)
    initial_cash = broker.cash

    payload = run_one_day(provider, broker, date(2026, 5, 31), config)

    assert payload["trades"]
    for trade in payload["trades"]:
        assert broker.positions[trade.ticker].quantity == trade.quantity
        assert broker.positions[trade.ticker].cost_basis == trade.price
        assert broker.positions[trade.ticker].last_price == trade.price
    spent = sum((trade.price * trade.quantity) + trade.cost for trade in payload["trades"])
    assert broker.cash == pytest.approx(initial_cash - spent)


def test_run_one_day_does_not_trade_limit_up_names():
    config = load_config()
    provider = MockDataProvider()
    broker = make_broker(config)

    payload = run_one_day(provider, broker, date(2026, 5, 31), config)

    assert payload["vetoes"]["300001.SZ"].is_vetoed
    assert all(trade.ticker != "300001.SZ" for trade in payload["trades"])
    assert "300001.SZ" not in broker.positions


def test_run_one_day_skips_invalid_selected_open_price_without_raising():
    config = load_config()
    provider = InvalidOpenPriceProvider()
    broker = make_broker(config)

    payload = run_one_day(provider, broker, date(2026, 5, 31), config)

    assert "000001.SZ" not in set(payload["universe"]["ticker"])
    assert "000001.SZ" not in set(payload["target_portfolio"]["ticker"])
    assert all(trade.ticker != "000001.SZ" for trade in payload["trades"])
    assert "000001.SZ" not in broker.positions


def test_run_one_day_drops_nonnumeric_selected_open_price_without_raising():
    config = load_config()
    provider = NonnumericOpenPriceProvider()
    broker = make_broker(config)

    payload = run_one_day(provider, broker, date(2026, 5, 31), config)

    assert "000001.SZ" not in set(payload["universe"]["ticker"])
    assert "000001.SZ" not in set(payload["target_portfolio"]["ticker"])
    assert all(trade.ticker != "000001.SZ" for trade in payload["trades"])
    assert "000001.SZ" not in broker.positions


def test_run_one_day_drops_nonnumeric_selected_turnover_without_raising():
    config = load_config()
    provider = NonnumericTurnoverProvider()
    broker = make_broker(config)

    payload = run_one_day(provider, broker, date(2026, 5, 31), config)

    assert "000001.SZ" not in set(payload["universe"]["ticker"])
    assert "000001.SZ" not in set(payload["target_portfolio"]["ticker"])
    assert all(trade.ticker != "000001.SZ" for trade in payload["trades"])
    assert "000001.SZ" not in broker.positions
