from datetime import date
from math import isfinite

import pandas as pd

from quant_workbench.core.models import Order
from quant_workbench.data.base import DataProvider
from quant_workbench.portfolio.paper_broker import PaperBroker
from quant_workbench.strategy.ai_report_strategy import build_strategy_plan
from quant_workbench.universe.filters import build_universe


def _build_buy_orders(
    target: pd.DataFrame,
    held_tickers: set[str],
    prices: dict[str, float],
) -> list[Order]:
    orders = []
    if target.empty:
        return orders
    for row in target.to_dict("records"):
        ticker = str(row["ticker"])
        if ticker in held_tickers or ticker not in prices:
            continue
        orders.append(
            Order(
                ticker=ticker,
                side="buy",
                quantity=100,
                planned_price=prices[ticker],
                reason="backtest target entry",
            )
        )
    return orders


def _valid_open_prices(universe: pd.DataFrame) -> dict[str, float]:
    prices = {}
    for row in universe[["ticker", "open"]].to_dict("records"):
        price = float(row["open"])
        if price > 0 and isfinite(price):
            prices[str(row["ticker"])] = price
    return prices


def _sanitize_universe_prices(universe: pd.DataFrame) -> pd.DataFrame:
    sanitized = universe.copy()
    price_columns = ["open", "close", "turnover_value"]
    for column in price_columns:
        sanitized[column] = pd.to_numeric(sanitized[column], errors="coerce")
    valid = sanitized[price_columns].gt(0).all(axis=1)
    valid &= sanitized[price_columns].map(isfinite).all(axis=1)
    return sanitized[valid].reset_index(drop=True)


def run_one_day(
    provider: DataProvider,
    broker: PaperBroker,
    as_of_date: date,
    config: dict,
) -> dict:
    universe = _sanitize_universe_prices(build_universe(provider, as_of_date, config))
    plan = build_strategy_plan(provider, broker, as_of_date, config, universe=universe)
    candidates = plan["candidates"]
    target = plan["target_portfolio"]

    prices = _valid_open_prices(universe)
    orders = _build_buy_orders(target, set(broker.positions), prices)
    trades = broker.execute_orders(orders, prices, as_of_date)

    return {
        "as_of_date": as_of_date,
        "universe": universe,
        "candidates": candidates,
        "ai_reports": plan["ai_reports"],
        "vetoes": plan["vetoes"],
        "target_portfolio": target,
        "trades": trades,
    }
