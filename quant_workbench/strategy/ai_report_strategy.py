from __future__ import annotations

from datetime import date, timedelta
from math import floor, isfinite

import pandas as pd

from quant_workbench.ai.providers import LLMProvider, MockLLMProvider
from quant_workbench.ai.report_engine import AIReportEngine, compute_ai_report_score
from quant_workbench.candidates.builder import build_candidate_pool
from quant_workbench.core.models import Order, Position
from quant_workbench.data.base import DataProvider
from quant_workbench.portfolio.constructor import build_target_portfolio
from quant_workbench.portfolio.paper_broker import PaperBroker
from quant_workbench.risk.veto import apply_risk_vetoes
from quant_workbench.universe.filters import build_universe


def build_strategy_plan(
    provider: DataProvider,
    broker: PaperBroker,
    as_of_date: date,
    config: dict,
    universe: pd.DataFrame | None = None,
    llm_provider: LLMProvider | None = None,
    evidence_provider=None,
) -> dict:
    if universe is None:
        universe = build_universe(provider, as_of_date, config)
    current_holdings = list(broker.positions)
    candidates = build_candidate_pool(
        universe,
        provider.get_heat_scores(as_of_date),
        current_holdings,
        config,
    )

    ai_reports = _generate_ai_reports(
        candidates,
        as_of_date,
        config["candidates"]["llm_top_n"],
        llm_provider,
        evidence_provider,
        config,
    )
    _apply_ai_scores(candidates, ai_reports)
    _score_candidates(candidates, config)

    vetoes = apply_risk_vetoes(
        candidates.to_dict("records"),
        risk_event_threshold=80,
    )
    target = build_target_portfolio(
        candidates,
        vetoes,
        config["portfolio"]["target_holdings"],
    )

    return {
        "as_of_date": as_of_date,
        "universe": universe,
        "candidates": candidates,
        "ai_reports": ai_reports,
        "vetoes": vetoes,
        "target_portfolio": target,
    }


def build_rebalance_orders(
    target: pd.DataFrame,
    positions: dict[str, Position],
    execution_bars: pd.DataFrame,
    equity: float,
) -> list[Order]:
    if not isfinite(equity) or equity <= 0:
        return []

    bars = execution_bars.set_index("ticker").to_dict("index")
    target_weights = {}
    if not target.empty:
        target_weights = {
            str(row["ticker"]): float(row["target_weight"])
            for row in target.to_dict("records")
        }

    orders: list[Order] = []
    held = set(positions)
    target_tickers = set(target_weights)

    for ticker in sorted(held - target_tickers):
        row = bars.get(ticker)
        position = positions[ticker]
        if row is None or _cannot_sell(row):
            continue
        price = float(row["open"])
        if _valid_price(price):
            orders.append(Order(ticker, "sell", position.quantity, price, "exit target"))

    for ticker in sorted(target_tickers):
        row = bars.get(ticker)
        if row is None:
            continue
        price = float(row["open"])
        if not _valid_price(price):
            continue
        current_quantity = positions.get(ticker, Position(ticker, 0, price, price)).quantity
        current_value = current_quantity * price
        desired_value = equity * target_weights[ticker]
        diff_value = desired_value - current_value
        if diff_value > 0:
            if _cannot_buy(row):
                continue
            quantity = _round_lot(diff_value / price)
            if quantity > 0:
                orders.append(Order(ticker, "buy", quantity, price, "rebalance buy"))
        elif diff_value < 0:
            if _cannot_sell(row):
                continue
            quantity = min(current_quantity, _round_lot(abs(diff_value) / price))
            if quantity > 0:
                orders.append(Order(ticker, "sell", quantity, price, "rebalance sell"))

    return orders


def mark_positions_to_close(
    positions: dict[str, Position],
    daily_bars: pd.DataFrame,
) -> None:
    close_by_ticker = daily_bars.set_index("ticker")["close"].to_dict()
    for ticker, position in positions.items():
        close = close_by_ticker.get(ticker)
        if close is not None and _valid_price(float(close)):
            position.last_price = float(close)


def portfolio_value(cash: float, positions: dict[str, Position]) -> float:
    return cash + sum(position.market_value for position in positions.values())


def _generate_ai_reports(
    candidates: pd.DataFrame,
    as_of_date: date,
    llm_top_n: int,
    llm_provider: LLMProvider | None,
    evidence_provider,
    config: dict,
) -> list:
    engine = AIReportEngine(llm_provider or MockLLMProvider())
    reports = []
    for row in candidates.head(llm_top_n).to_dict("records"):
        context = dict(row)
        context["as_of_date"] = as_of_date
        if evidence_provider is not None:
            lookback_days = int(config.get("news", {}).get("lookback_days", 3))
            evidence_items = evidence_provider.fetch_announcements(
                str(row["ticker"]),
                as_of_date - timedelta(days=lookback_days),
                as_of_date,
                keywords=[str(row.get("name", ""))],
            )
            context["news_and_announcements"] = [
                {
                    "title": item.title,
                    "date": _evidence_date(item),
                    "url": item.url,
                    "source": item.source,
                }
                for item in evidence_items
            ]
        reports.append(engine.generate(context))
    return reports


def _apply_ai_scores(candidates: pd.DataFrame, reports: list) -> None:
    score_by_ticker = {report.ticker: compute_ai_report_score(report) for report in reports}
    risk_by_ticker = {report.ticker: report.risk_event_score for report in reports}
    candidates["ai_report_score"] = candidates["ticker"].map(score_by_ticker)
    candidates["risk_event_score"] = candidates["ticker"].map(risk_by_ticker)
    _ensure_numeric_column(candidates, "ai_report_score", 0.0)
    _ensure_numeric_column(candidates, "risk_event_score", 0.0)


def _score_candidates(candidates: pd.DataFrame, config: dict) -> None:
    _ensure_numeric_column(candidates, "classic_factor_score", 0.0)
    _ensure_numeric_column(candidates, "turnover_value", 0.0)
    candidates["liquidity_tradeability_score"] = (
        candidates["turnover_value"].rank(pct=True) * 100 if not candidates.empty else 0.0
    )
    _ensure_numeric_column(candidates, "liquidity_tradeability_score", 0.0)

    scoring = config["scoring"]
    candidates["final_score"] = (
        scoring["ai_weight"] * candidates["ai_report_score"]
        + scoring["classic_weight"] * candidates["classic_factor_score"]
        + scoring["liquidity_weight"] * candidates["liquidity_tradeability_score"]
    )
    _ensure_numeric_column(candidates, "final_score", 0.0)


def _ensure_numeric_column(candidates: pd.DataFrame, column: str, default: float) -> None:
    if column not in candidates.columns:
        candidates[column] = pd.Series(dtype="float64")
    candidates[column] = pd.to_numeric(candidates[column], errors="coerce").fillna(default)


def _round_lot(quantity: float) -> int:
    return int(floor(quantity / 100) * 100)


def _valid_price(price: float) -> bool:
    return price > 0 and isfinite(price)


def _cannot_buy(row: dict) -> bool:
    return bool(row.get("is_suspended", False)) or bool(row.get("is_limit_up", False))


def _cannot_sell(row: dict) -> bool:
    return bool(row.get("is_suspended", False)) or bool(row.get("is_limit_down", False))


def _evidence_date(item) -> str | None:
    item_date = getattr(item, "announcement_date", None) or getattr(
        item, "published_date", None
    )
    if item_date is None:
        return None
    return item_date.isoformat()
