from datetime import date

import pytest

from quant_workbench.ai.openai_provider import OpenAIProvider, OpenAIProviderError
from quant_workbench.ai.providers import LLMProvider
from quant_workbench.data.akshare_provider import AkShareProvider
from quant_workbench.data.base import DataProvider
from quant_workbench.data.tushare_provider import TushareProvider


def test_real_provider_skeletons_can_be_constructed_without_network_calls():
    tushare_provider = TushareProvider(token="demo")
    akshare_provider = AkShareProvider()
    openai_provider = OpenAIProvider(api_key="demo", model="demo-model")

    assert isinstance(tushare_provider, DataProvider)
    assert isinstance(akshare_provider, DataProvider)
    assert isinstance(openai_provider, LLMProvider)
    assert tushare_provider.token == "demo"
    assert akshare_provider.name == "akshare"
    assert openai_provider.model == "demo-model"


@pytest.mark.parametrize(
    ("provider", "method_name", "args"),
    [
        (TushareProvider(token="demo"), "get_stock_infos", (date(2026, 5, 31),)),
        (TushareProvider(token="demo"), "get_daily_bars", (date(2026, 5, 31),)),
        (
            TushareProvider(token="demo"),
            "get_index_bars",
            ("000001.SH", date(2026, 5, 31)),
        ),
        (TushareProvider(token="demo"), "get_heat_scores", (date(2026, 5, 31),)),
    ],
)
def test_data_provider_skeleton_methods_raise_not_implemented_without_network_calls(
    provider, method_name, args
):
    with pytest.raises(NotImplementedError):
        getattr(provider, method_name)(*args)


def test_openai_provider_requires_api_key_without_network_calls(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(OpenAIProviderError, match="OPENAI_API_KEY"):
        OpenAIProvider(api_key=None, model="demo-model").generate_report_json({})
