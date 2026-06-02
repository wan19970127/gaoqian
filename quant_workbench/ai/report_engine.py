from datetime import date
from math import isfinite
from typing import Any

from quant_workbench.ai.providers import LLMProvider
from quant_workbench.core.models import AIReport


class AIReportValidationError(ValueError):
    pass


ALLOWED_STAGES = {"watch", "start", "accelerate", "divergence", "fade"}
ALLOWED_DECISION_HINTS = {"buy", "hold", "reduce", "avoid"}
NUMERIC_FIELDS = {
    "sentiment_heat_score",
    "fact_confirmation_score",
    "catalyst_score",
    "risk_event_score",
    "bull_bear_balance_score",
    "confidence",
}


def compute_ai_report_score(report: AIReport) -> float:
    return (
        0.40 * report.sentiment_heat_score
        + 0.25 * report.fact_confirmation_score
        + 0.20 * report.catalyst_score
        + 0.15 * report.bull_bear_balance_score
        - 0.50 * report.risk_event_score
    )


class AIReportEngine:
    def __init__(self, provider: LLMProvider):
        self.provider = provider

    def generate(self, stock_context: dict[str, Any]) -> AIReport:
        raw = self.provider.generate_report_json(stock_context)
        ticker = str(raw.get("ticker", stock_context.get("ticker", "unknown")))
        try:
            as_of = raw["as_of_date"]
            parsed_date = date.fromisoformat(as_of) if isinstance(as_of, str) else as_of
            numeric = {
                field: self._finite_float(raw[field], field, ticker)
                for field in NUMERIC_FIELDS
            }
            stage = self._validated_choice(
                raw["stage"], ALLOWED_STAGES, "stage", ticker
            )
            decision_hint = self._validated_choice(
                raw["decision_hint"],
                ALLOWED_DECISION_HINTS,
                "decision_hint",
                ticker,
            )
            return AIReport(
                ticker=ticker,
                as_of_date=parsed_date,
                sentiment_heat_score=numeric["sentiment_heat_score"],
                fact_confirmation_score=numeric["fact_confirmation_score"],
                catalyst_score=numeric["catalyst_score"],
                risk_event_score=numeric["risk_event_score"],
                bull_bear_balance_score=numeric["bull_bear_balance_score"],
                confidence=numeric["confidence"],
                stage=stage,
                decision_hint=decision_hint,
                key_reasons=list(raw.get("key_reasons", [])),
                risk_flags=list(raw.get("risk_flags", [])),
                evidence=list(raw.get("evidence", [])),
            )
        except AIReportValidationError:
            raise
        except (KeyError, TypeError, ValueError) as exc:
            raise AIReportValidationError(
                f"Invalid AI report for ticker {ticker}: {exc}"
            ) from exc

    @staticmethod
    def _finite_float(value: Any, field: str, ticker: str) -> float:
        try:
            result = float(value)
        except (TypeError, ValueError) as exc:
            raise AIReportValidationError(
                f"Invalid AI report for ticker {ticker}: {field} must be numeric"
            ) from exc
        if not isfinite(result):
            raise AIReportValidationError(
                f"Invalid AI report for ticker {ticker}: {field} must be finite"
            )
        return result

    @staticmethod
    def _validated_choice(
        value: Any, allowed: set[str], field: str, ticker: str
    ) -> str:
        if value not in allowed:
            raise AIReportValidationError(
                f"Invalid AI report for ticker {ticker}: {field} is invalid"
            )
        return str(value)
