from datetime import date

from quant_workbench.config.loader import load_config
from quant_workbench.core.models import AIReport, StockInfo


def test_load_default_config_has_core_strategy_values():
    config = load_config()

    assert config["portfolio"]["initial_cash"] == 500000
    assert config["portfolio"]["target_holdings"] == 40
    assert config["benchmark"]["symbol"] == "000985.CSI"
    assert config["data"]["history_provider"] == "baostock"
    assert config["llm"]["provider"] == "mock"
    assert config["llm"]["openai_compatible"]["model"]
    assert config["news"]["sources"]


def test_stock_info_and_ai_report_models_hold_expected_fields():
    stock = StockInfo(
        ticker="000001.SZ",
        name="平安银行",
        market="CN",
        list_date=date(1991, 4, 3),
        is_st=False,
        exchange="SZSE",
    )
    report = AIReport(
        ticker=stock.ticker,
        as_of_date=date(2026, 5, 31),
        sentiment_heat_score=70,
        fact_confirmation_score=60,
        catalyst_score=55,
        risk_event_score=10,
        bull_bear_balance_score=65,
        confidence=0.8,
        stage="accelerate",
        decision_hint="buy",
        key_reasons=["成交额放大"],
        risk_flags=[],
        evidence=[{"source": "mock", "date": "2026-05-31", "summary": "mock evidence"}],
    )

    assert stock.ticker == "000001.SZ"
    assert report.stage == "accelerate"
    assert report.confidence == 0.8
