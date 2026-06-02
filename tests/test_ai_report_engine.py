from datetime import date
from typing import Any

from quant_workbench.ai.providers import MockLLMProvider
from quant_workbench.ai.report_engine import (
    AIReportEngine,
    AIReportValidationError,
    compute_ai_report_score,
)

import pytest


class StaticProvider:
    def __init__(self, payload: dict[str, Any]):
        self.payload = payload

    def generate_report_json(self, stock_context: dict[str, Any]) -> dict[str, Any]:
        return self.payload


def test_ai_report_engine_returns_structured_report():
    engine = AIReportEngine(provider=MockLLMProvider())
    report = engine.generate(
        {
            "ticker": "300001.SZ",
            "as_of_date": date(2026, 5, 31),
            "heat_score": 92,
            "classic_factor_score": 80,
        }
    )

    assert report.ticker == "300001.SZ"
    assert report.stage in {"watch", "start", "accelerate", "divergence", "fade"}
    assert compute_ai_report_score(report) > 0


def valid_payload() -> dict[str, Any]:
    return {
        "ticker": "300001.SZ",
        "as_of_date": "2026-05-31",
        "sentiment_heat_score": 92,
        "fact_confirmation_score": 60,
        "catalyst_score": 55,
        "risk_event_score": 10,
        "bull_bear_balance_score": 65,
        "confidence": 0.75,
        "stage": "accelerate",
        "decision_hint": "buy",
        "key_reasons": ["mock heat signal is strong"],
        "risk_flags": [],
        "evidence": [{"source": "mock", "date": "2026-05-31", "summary": "mock evidence"}],
    }


def test_ai_report_engine_rejects_non_finite_numeric_field():
    payload = valid_payload()
    payload["sentiment_heat_score"] = float("nan")
    engine = AIReportEngine(provider=StaticProvider(payload))

    with pytest.raises(AIReportValidationError, match="sentiment_heat_score"):
        engine.generate({"ticker": "300001.SZ"})


@pytest.mark.parametrize(
    ("field", "value"),
    [("stage", "moonshot"), ("decision_hint", "panic")],
)
def test_ai_report_engine_rejects_invalid_stage_and_decision_hint(field, value):
    payload = valid_payload()
    payload[field] = value
    engine = AIReportEngine(provider=StaticProvider(payload))

    with pytest.raises(AIReportValidationError, match=field):
        engine.generate({"ticker": "300001.SZ"})


def test_ai_report_engine_wraps_missing_required_field():
    payload = valid_payload()
    del payload["catalyst_score"]
    engine = AIReportEngine(provider=StaticProvider(payload))

    with pytest.raises(AIReportValidationError, match="300001.SZ"):
        engine.generate({"ticker": "fallback.SZ"})
