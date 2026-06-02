from datetime import date

import pandas as pd

from quant_workbench.core.models import Trade
from quant_workbench.reports.daily import render_daily_report
from quant_workbench.risk.veto import VetoResult


def test_render_daily_report_contains_core_sections():
    payload = {
        "as_of_date": date(2026, 5, 31),
        "target_portfolio": pd.DataFrame([{"ticker": "000001.SZ", "final_score": 88.0}]),
        "trades": [],
        "ai_reports": [],
        "vetoes": {},
    }

    report = render_daily_report(payload, benchmark_name="中证全指")

    assert "# 量化工作台日报" in report
    assert "基准：中证全指" in report
    assert "## 目标组合" in report
    assert "## 今日交易" in report
    assert "今日无成交。" in report
    assert "## 风控否决" in report
    assert "今日无风控否决。" in report


def test_render_daily_report_contains_empty_target_message():
    payload = {
        "as_of_date": date(2026, 5, 31),
        "target_portfolio": pd.DataFrame(columns=["ticker", "final_score"]),
        "trades": [],
        "ai_reports": [],
        "vetoes": {},
    }

    report = render_daily_report(payload, benchmark_name="中证全指")

    assert "今日无目标持仓。" in report


def test_render_daily_report_contains_non_empty_details():
    payload = {
        "as_of_date": date(2026, 5, 31),
        "target_portfolio": pd.DataFrame([{"ticker": "000001.SZ", "final_score": 88.0}]),
        "trades": [
            Trade(
                ticker="000001.SZ",
                side="buy",
                quantity=100,
                price=12.34,
                cost=1234.0,
                trade_date=date(2026, 5, 31),
                reason="rebalance",
            )
        ],
        "ai_reports": [],
        "vetoes": {
            "000002.SZ": VetoResult(
                ticker="000002.SZ",
                is_vetoed=True,
                reasons=("risk event score exceeds threshold",),
            )
        },
    }

    report = render_daily_report(payload, benchmark_name="中证全指")

    assert "- 000001.SZ | final_score=88.00" in report
    assert "- buy 000001.SZ x 100 @ 12.34" in report
    assert "- 000002.SZ: risk event score exceeds threshold" in report
