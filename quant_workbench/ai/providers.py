from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    @abstractmethod
    def generate_report_json(self, stock_context: dict[str, Any]) -> dict[str, Any]:
        raise NotImplementedError


class MockLLMProvider(LLMProvider):
    def generate_report_json(self, stock_context: dict[str, Any]) -> dict[str, Any]:
        heat = float(stock_context.get("heat_score", 50))
        ticker = str(stock_context["ticker"])
        as_of_date = stock_context["as_of_date"]
        stage = "accelerate" if heat >= 80 else "start" if heat >= 60 else "watch"
        return {
            "ticker": ticker,
            "as_of_date": as_of_date.isoformat()
            if hasattr(as_of_date, "isoformat")
            else str(as_of_date),
            "sentiment_heat_score": min(100, heat),
            "fact_confirmation_score": 60,
            "catalyst_score": 55,
            "risk_event_score": 10,
            "bull_bear_balance_score": 65,
            "confidence": 0.75,
            "stage": stage,
            "decision_hint": "buy" if heat >= 80 else "hold",
            "key_reasons": ["mock heat signal is strong"],
            "risk_flags": [],
            "evidence": [
                {"source": "mock", "date": str(as_of_date), "summary": "mock evidence"}
            ],
        }
