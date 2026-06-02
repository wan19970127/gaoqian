import json
import os
import re
from typing import Any

import requests

from quant_workbench.ai.providers import LLMProvider


class OpenAIProviderError(RuntimeError):
    pass


class OpenAIProvider(LLMProvider):
    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
        timeout: int = 60,
        session=None,
    ):
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model or os.getenv("OPENAI_MODEL", "gpt-4.1-mini")
        self.base_url = (base_url or os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1")).rstrip("/")
        self.timeout = timeout
        self.session = session or requests.Session()
        self.name = "openai"

    @classmethod
    def from_config(cls, config: dict[str, Any], session=None) -> "OpenAIProvider":
        settings = config.get("llm", {}).get("openai_compatible", {})
        api_key = settings.get("api_key") or os.getenv(
            settings.get("api_key_env", "OPENAI_API_KEY"), ""
        )
        base_url = os.getenv(
            settings.get("base_url_env", "OPENAI_BASE_URL"),
            settings.get("base_url", "https://api.openai.com/v1"),
        )
        model = os.getenv(
            settings.get("model_env", "OPENAI_MODEL"),
            settings.get("model", "gpt-4.1-mini"),
        )
        return cls(
            api_key=api_key,
            model=model,
            base_url=base_url,
            timeout=int(settings.get("timeout", 60)),
            session=session,
        )

    def generate_report_json(self, stock_context: dict[str, Any]) -> dict[str, Any]:
        if not self.api_key:
            raise OpenAIProviderError("OPENAI_API_KEY or api_key is required")
        payload = {
            "model": self.model,
            "temperature": 0.1,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an A-share quant research analyst. "
                        "Return only valid JSON with the requested schema. "
                        "Use the provided evidence; do not invent facts."
                    ),
                },
                {
                    "role": "user",
                    "content": self._prompt(stock_context),
                },
            ],
        }
        try:
            response = self.session.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data = response.json()
            content = data["choices"][0]["message"]["content"]
        except Exception as exc:
            raise OpenAIProviderError(f"LLM request failed: {exc}") from exc
        return self._parse_json(content)

    @staticmethod
    def _prompt(stock_context: dict[str, Any]) -> str:
        schema = {
            "ticker": "000001.SZ",
            "as_of_date": "2026-06-01",
            "sentiment_heat_score": 0,
            "fact_confirmation_score": 0,
            "catalyst_score": 0,
            "risk_event_score": 0,
            "bull_bear_balance_score": 0,
            "confidence": 0.0,
            "stage": "watch",
            "decision_hint": "hold",
            "key_reasons": [],
            "risk_flags": [],
            "evidence": [],
        }
        return (
            "Analyze this A-share stock context and score it for a daily, "
            "medium-low frequency strategy. Scores must be 0-100 except confidence 0-1. "
            "Allowed stage values: watch, start, accelerate, divergence, fade. "
            "Allowed decision_hint values: buy, hold, reduce, avoid.\n\n"
            f"Required JSON schema example:\n{json.dumps(schema, ensure_ascii=False)}\n\n"
            f"Stock context:\n{json.dumps(stock_context, ensure_ascii=False, default=str)}"
        )

    @staticmethod
    def _parse_json(content: str) -> dict[str, Any]:
        text = content.strip()
        fenced = re.search(r"```(?:json)?\s*(.*?)\s*```", text, flags=re.DOTALL)
        if fenced:
            text = fenced.group(1).strip()
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError as exc:
            raise OpenAIProviderError("LLM response was not valid JSON") from exc
        if not isinstance(parsed, dict):
            raise OpenAIProviderError("LLM response JSON must be an object")
        return parsed
