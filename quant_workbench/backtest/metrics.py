from __future__ import annotations

import pandas as pd

from quant_workbench.core.models import Trade


def compute_backtest_metrics(
    equity_curve: pd.DataFrame,
    trades: list[Trade],
) -> dict:
    if equity_curve.empty:
        return {
            "start_nav": 0.0,
            "end_nav": 0.0,
            "total_return": 0.0,
            "benchmark_return": 0.0,
            "excess_return": 0.0,
            "max_drawdown": 0.0,
            "trade_count": 0,
            "total_cost": 0.0,
            "turnover_ratio": 0.0,
        }

    nav = pd.to_numeric(equity_curve["nav"], errors="coerce")
    start_nav = float(nav.iloc[0])
    end_nav = float(nav.iloc[-1])
    total_return = (end_nav / start_nav - 1) if start_nav > 0 else 0.0
    drawdown = nav / nav.cummax() - 1

    benchmark_close = pd.to_numeric(
        equity_curve.get("benchmark_close", pd.Series(dtype="float64")),
        errors="coerce",
    ).dropna()
    benchmark_return = 0.0
    if len(benchmark_close) >= 2 and benchmark_close.iloc[0] > 0:
        benchmark_return = float(benchmark_close.iloc[-1] / benchmark_close.iloc[0] - 1)

    total_notional = sum(trade.price * trade.quantity for trade in trades)
    average_nav = float(nav.mean()) if not nav.empty else 0.0
    turnover_ratio = total_notional / average_nav if average_nav > 0 else 0.0

    return {
        "start_nav": start_nav,
        "end_nav": end_nav,
        "total_return": float(total_return),
        "benchmark_return": benchmark_return,
        "excess_return": float(total_return - benchmark_return),
        "max_drawdown": float(drawdown.min()),
        "trade_count": len(trades),
        "total_cost": float(sum(trade.cost for trade in trades)),
        "turnover_ratio": float(turnover_ratio),
    }
