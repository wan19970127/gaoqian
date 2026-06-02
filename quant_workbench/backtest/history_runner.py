from __future__ import annotations

from datetime import date

import pandas as pd

from quant_workbench.backtest.metrics import compute_backtest_metrics
from quant_workbench.config.loader import load_config
from quant_workbench.data.history_store import HistoricalCsvProvider, LocalHistoryStore
from quant_workbench.portfolio.paper_broker import PaperBroker
from quant_workbench.strategy.ai_report_strategy import (
    build_rebalance_orders,
    build_strategy_plan,
    mark_positions_to_close,
    portfolio_value,
)


class HistoryBacktestError(ValueError):
    pass


def build_broker(config: dict) -> PaperBroker:
    costs = config["costs"]
    return PaperBroker(
        initial_cash=config["portfolio"]["initial_cash"],
        commission_rate=costs["commission_rate"],
        min_commission=costs["min_commission"],
        stamp_duty_rate=costs["stamp_duty_rate"],
        transfer_fee_rate=costs["transfer_fee_rate"],
    )


def run_history_backtest(
    store: LocalHistoryStore,
    start_date: date,
    end_date: date,
    config: dict | None = None,
    llm_provider=None,
    evidence_provider=None,
) -> dict:
    config = load_config() if config is None else config
    dates = store.available_dates(start_date, end_date)
    if len(dates) < 2:
        raise HistoryBacktestError("history backtest needs at least two trading dates")

    provider = HistoricalCsvProvider(store)
    broker = build_broker(config)
    equity_rows = [
        {
            "date": dates[0],
            "nav": broker.cash,
            "cash": broker.cash,
            "position_value": 0.0,
            "benchmark_close": _benchmark_close(provider, config, dates[0]),
        }
    ]
    payloads = []

    for index in range(1, len(dates)):
        signal_date = dates[index - 1]
        trade_date = dates[index]
        plan = build_strategy_plan(
            provider,
            broker,
            signal_date,
            config,
            llm_provider=llm_provider,
            evidence_provider=evidence_provider,
        )
        execution_bars = provider.get_daily_bars(trade_date)

        open_prices = _price_map(execution_bars, "open")
        mark_positions_to_prices(broker, open_prices)
        equity_for_sizing = portfolio_value(broker.cash, broker.positions)
        orders = build_rebalance_orders(
            plan["target_portfolio"],
            broker.positions,
            execution_bars,
            equity_for_sizing,
        )
        trades = broker.execute_orders(orders, open_prices, trade_date)
        mark_positions_to_close(broker.positions, execution_bars)

        nav = portfolio_value(broker.cash, broker.positions)
        equity_rows.append(
            {
                "date": trade_date,
                "nav": nav,
                "cash": broker.cash,
                "position_value": nav - broker.cash,
                "benchmark_close": _benchmark_close(provider, config, trade_date),
            }
        )
        payloads.append(
            {
                **plan,
                "trade_date": trade_date,
                "orders": orders,
                "trades": trades,
            }
        )

    equity_curve = pd.DataFrame(equity_rows)
    return {
        "start_date": start_date,
        "end_date": end_date,
        "equity_curve": equity_curve,
        "trades": broker.trades,
        "positions": broker.positions,
        "metrics": compute_backtest_metrics(equity_curve, broker.trades),
        "daily_payloads": payloads,
    }


def mark_positions_to_prices(broker: PaperBroker, prices: dict[str, float]) -> None:
    for ticker, position in broker.positions.items():
        price = prices.get(ticker)
        if price is not None and price > 0:
            position.last_price = price


def _price_map(bars: pd.DataFrame, column: str) -> dict[str, float]:
    prices = {}
    for row in bars[["ticker", column]].to_dict("records"):
        price = float(row[column])
        if price > 0:
            prices[str(row["ticker"])] = price
    return prices


def _benchmark_close(
    provider: HistoricalCsvProvider,
    config: dict,
    as_of_date: date,
) -> float | None:
    try:
        index_bars = provider.get_index_bars(config["benchmark"]["symbol"], as_of_date)
    except Exception:
        return None
    if index_bars.empty:
        return None
    return float(index_bars.iloc[-1]["close"])
