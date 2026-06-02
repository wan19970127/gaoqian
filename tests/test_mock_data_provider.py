from datetime import date

from quant_workbench.data.mock import MockDataProvider


def test_mock_provider_returns_stock_info_and_bars():
    provider = MockDataProvider()

    stocks = provider.get_stock_infos(date(2026, 5, 31))
    bars = provider.get_daily_bars(date(2026, 5, 31))

    assert len(stocks) >= 5
    assert {"ticker", "open", "close", "turnover_value", "is_suspended"}.issubset(bars.columns)


def test_mock_provider_returns_heat_scores():
    provider = MockDataProvider()
    heat = provider.get_heat_scores(date(2026, 5, 31))

    assert {"ticker", "heat_score"}.issubset(heat.columns)
    assert heat["heat_score"].between(0, 100).all()
