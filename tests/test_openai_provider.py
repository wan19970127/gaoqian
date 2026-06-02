from quant_workbench.ai.openai_provider import OpenAIProvider


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {
            "choices": [
                {
                    "message": {
                        "content": """
```json
{
  "ticker": "000001.SZ",
  "as_of_date": "2026-06-01",
  "sentiment_heat_score": 80,
  "fact_confirmation_score": 70,
  "catalyst_score": 60,
  "risk_event_score": 10,
  "bull_bear_balance_score": 75,
  "confidence": 0.8,
  "stage": "start",
  "decision_hint": "hold",
  "key_reasons": ["公告证据较强"],
  "risk_flags": [],
  "evidence": [{"source": "cninfo", "summary": "公告"}]
}
```
"""
                    }
                }
            ]
        }


class FakeSession:
    def __init__(self):
        self.calls = []

    def post(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return FakeResponse()


def test_openai_provider_calls_chat_completions_and_parses_json():
    session = FakeSession()
    provider = OpenAIProvider(
        api_key="key",
        model="model",
        base_url="https://llm.example/v1",
        session=session,
    )

    result = provider.generate_report_json(
        {"ticker": "000001.SZ", "as_of_date": "2026-06-01", "announcements": []}
    )

    assert session.calls[0][0] == "https://llm.example/v1/chat/completions"
    assert session.calls[0][1]["headers"]["Authorization"] == "Bearer key"
    assert session.calls[0][1]["json"]["model"] == "model"
    assert result["ticker"] == "000001.SZ"
    assert result["evidence"][0]["source"] == "cninfo"


def test_openai_provider_from_config_uses_config_and_env_override(monkeypatch):
    monkeypatch.setenv("CUSTOM_MODEL", "env-model")
    config = {
        "llm": {
            "openai_compatible": {
                "api_key": "config-key",
                "base_url": "https://config.example/v1",
                "model": "config-model",
                "model_env": "CUSTOM_MODEL",
                "timeout": 12,
            }
        }
    }

    provider = OpenAIProvider.from_config(config, session=FakeSession())

    assert provider.api_key == "config-key"
    assert provider.base_url == "https://config.example/v1"
    assert provider.model == "env-model"
    assert provider.timeout == 12
