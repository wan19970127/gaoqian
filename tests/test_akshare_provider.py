from datetime import date

import pandas as pd
import pytest

from quant_workbench.data.akshare_provider import AkShareProvider, AkShareProviderError
from quant_workbench.data.base import DataProvider


class FakeAkModule:
    def __init__(self, spot=None, index=None):
        self.spot = spot if spot is not None else pd.DataFrame()
        self.index = index if index is not None else pd.DataFrame()
        self.spot_calls = 0
        self.index_calls = []

    def stock_zh_a_spot_em(self):
        self.spot_calls += 1
        return self.spot

    def index_zh_a_hist(self, **kwargs):
        self.index_calls.append(kwargs)
        return self.index


def daily_spot_rows(codes):
    return pd.DataFrame(
        [
            {
                "代码": code,
                "今开": "10",
                "最高": "11",
                "最低": "9",
                "最新价": "10.5",
                "成交额": "1000",
            }
            for code in codes
        ]
    )


def daily_history_rows(open_, high, low, close, turnover, pct_change):
    return pd.DataFrame(
        [
            {
                "开盘": open_,
                "最高": high,
                "最低": low,
                "收盘": close,
                "成交额": turnover,
                "涨跌幅": pct_change,
            }
        ]
    )


def test_construction_is_no_network_and_provider_is_data_provider():
    provider = AkShareProvider()

    assert isinstance(provider, DataProvider)
    assert provider.name == "akshare"


def test_get_stock_infos_converts_codes_names_exchanges_and_st_flags():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {"代码": "600000", "名称": "浦发银行"},
                {"代码": "601001", "名称": "煤炭股"},
                {"代码": "689001", "名称": "科创股"},
                {"代码": "688001", "名称": "华兴源创"},
                {"代码": "000001", "名称": "平安银行"},
                {"代码": "001001", "名称": "深主板"},
                {"代码": "002001", "名称": "中小板"},
                {"代码": "003001", "名称": "深主板新股"},
                {"代码": "300001", "名称": "特锐德"},
                {"代码": "301001", "名称": "创业板新股"},
                {"代码": "430001", "名称": "北交示例"},
                {"代码": "830001", "名称": "创新层"},
                {"代码": "920001", "名称": "北证920"},
                {"代码": "000002", "名称": " *ST示例"},
                {"代码": "000003", "名称": "S*ST示例"},
                {"代码": "000004", "名称": "SST示例"},
                {"代码": "000005", "名称": "BEST股份"},
                {"代码": "000006", "名称": "科技STEM"},
            ]
        )
    )

    infos = AkShareProvider(ak_module=fake_ak).get_stock_infos(date(2026, 5, 31))

    assert [(info.ticker, info.exchange, info.is_st) for info in infos] == [
        ("600000.SH", "SSE", False),
        ("601001.SH", "SSE", False),
        ("689001.SH", "SSE", False),
        ("688001.SH", "SSE", False),
        ("000001.SZ", "SZSE", False),
        ("001001.SZ", "SZSE", False),
        ("002001.SZ", "SZSE", False),
        ("003001.SZ", "SZSE", False),
        ("300001.SZ", "SZSE", False),
        ("301001.SZ", "SZSE", False),
        ("430001.BJ", "BSE", False),
        ("830001.BJ", "BSE", False),
        ("920001.BJ", "BSE", False),
        ("000002.SZ", "SZSE", True),
        ("000003.SZ", "SZSE", True),
        ("000004.SZ", "SZSE", True),
        ("000005.SZ", "SZSE", False),
        ("000006.SZ", "SZSE", False),
    ]
    assert {info.market for info in infos} == {"CN"}
    assert {info.list_date for info in infos} == {date(1990, 1, 1)}


def test_get_stock_infos_raises_for_missing_required_columns():
    fake_ak = FakeAkModule(spot=pd.DataFrame([{"代码": "000001"}]))

    with pytest.raises(AkShareProviderError, match="名称"):
        AkShareProvider(ak_module=fake_ak).get_stock_infos(date(2026, 5, 31))


def test_spot_snapshot_wraps_runtime_errors():
    class FakeAkWithSpotError:
        def stock_zh_a_spot_em(self):
            raise RuntimeError("proxy down")

    with pytest.raises(AkShareProviderError, match="stock_zh_a_spot_em"):
        AkShareProvider(ak_module=FakeAkWithSpotError()).get_daily_bars(
            date(2026, 5, 31)
        )


def test_spot_snapshot_falls_back_to_stock_zh_a_spot():
    class FakeAkWithFallbackSpot:
        def stock_zh_a_spot_em(self):
            raise RuntimeError("eastmoney proxy down")

        def stock_zh_a_spot(self):
            return daily_spot_rows(["bj920000"])

    bars = AkShareProvider(ak_module=FakeAkWithFallbackSpot()).get_daily_bars(
        date(2026, 5, 31)
    )

    assert bars["ticker"].tolist() == ["920000.BJ"]
    assert bars["close"].tolist() == [10.5]


def test_spot_snapshot_is_cached_across_run_one_day_calls():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {
                    "代码": "000001",
                    "名称": "平安银行",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": "1000",
                }
            ]
        )
    )
    provider = AkShareProvider(ak_module=fake_ak)

    provider.get_stock_infos(date(2026, 5, 31))
    provider.get_daily_bars(date(2026, 5, 31))
    provider.get_heat_scores(date(2026, 5, 31))

    assert fake_ak.spot_calls == 1


def test_mutating_daily_bars_does_not_affect_cached_snapshot():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {
                    "代码": "000001",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": "1000",
                },
                {
                    "代码": "000002",
                    "今开": "20",
                    "最高": "22",
                    "最低": "18",
                    "最新价": "21",
                    "成交额": "3000",
                },
            ]
        )
    )
    provider = AkShareProvider(ak_module=fake_ak)

    bars = provider.get_daily_bars(date(2026, 5, 31))
    bars.loc[bars["ticker"] == "000001.SZ", "turnover_value"] = 999999

    heat_scores = provider.get_heat_scores(date(2026, 5, 31))

    assert fake_ak.spot_calls == 1
    assert heat_scores["heat_score"].tolist() == pytest.approx([50, 100])


def test_normalize_code_strips_exchange_prefixes():
    assert AkShareProvider._normalize_code("bj920000") == "920000"
    assert AkShareProvider._normalize_code("sh600000") == "600000"
    assert AkShareProvider._normalize_code("sz000001") == "000001"
    assert AkShareProvider._normalize_code("BJ920000") == "920000"
    assert AkShareProvider._normalize_code("xx000001") is None


def test_spot_snapshot_reports_both_spot_functions_when_all_attempts_fail():
    class FakeAkWithBothSpotErrors:
        def stock_zh_a_spot_em(self):
            raise RuntimeError("eastmoney proxy down")

        def stock_zh_a_spot(self):
            raise RuntimeError("fallback down")

    with pytest.raises(AkShareProviderError) as exc_info:
        AkShareProvider(ak_module=FakeAkWithBothSpotErrors()).get_daily_bars(
            date(2026, 5, 31)
        )

    message = str(exc_info.value)
    assert "stock_zh_a_spot_em" in message
    assert "stock_zh_a_spot" in message
    assert "eastmoney proxy down" in message
    assert "fallback down" in message


def test_spot_snapshot_uses_historical_sample_fallback_for_daily_bars():
    class FakeAkWithHistoricalFallback:
        def __init__(self):
            self.hist_calls = []

        def stock_zh_a_spot_em(self):
            raise RuntimeError("eastmoney proxy down")

        def stock_zh_a_spot(self):
            raise RuntimeError("fallback down")

        def stock_info_a_code_name(self):
            return pd.DataFrame(
                [
                    {"code": "000001", "name": "平安银行"},
                    {"code": "sh600000", "name": "浦发银行"},
                ]
            )

        def stock_zh_a_hist(self, **kwargs):
            self.hist_calls.append(kwargs)
            rows = {
                "000001": daily_history_rows("10", "11", "9", "10.5", "1000", "9.8"),
                "600000": daily_history_rows("8", "8.1", "7.1", "7.2", "2000", "-9.8"),
            }
            return rows[kwargs["symbol"]]

    fake_ak = FakeAkWithHistoricalFallback()
    provider = AkShareProvider(ak_module=fake_ak)

    bars = provider.get_daily_bars(date(2026, 5, 31))

    assert [call["symbol"] for call in fake_ak.hist_calls] == ["000001", "600000"]
    assert fake_ak.hist_calls[0]["start_date"] == "20260521"
    assert fake_ak.hist_calls[0]["end_date"] == "20260531"
    assert fake_ak.hist_calls[0]["adjust"] == ""
    assert bars["ticker"].tolist() == ["000001.SZ", "600000.SH"]
    assert bars["open"].tolist() == [10, 8]
    assert bars["close"].tolist() == [10.5, 7.2]
    assert bars["turnover_value"].tolist() == [1000, 2000]
    assert bars["is_limit_up"].tolist() == [True, False]
    assert bars["is_limit_down"].tolist() == [False, True]

    bars.loc[bars["ticker"] == "000001.SZ", "turnover_value"] = 999999
    heat_scores = provider.get_heat_scores(date(2026, 5, 31))

    assert heat_scores["heat_score"].tolist() == pytest.approx([50, 100])


def test_historical_sample_fallback_skips_individual_hist_failures():
    class FakeAkWithOneHistFailure:
        def stock_zh_a_spot_em(self):
            raise RuntimeError("eastmoney proxy down")

        def stock_zh_a_spot(self):
            raise RuntimeError("fallback down")

        def stock_info_a_code_name(self):
            return pd.DataFrame(
                [
                    {"code": "000001", "name": "平安银行"},
                    {"code": "600000", "name": "浦发银行"},
                ]
            )

        def stock_zh_a_hist(self, **kwargs):
            if kwargs["symbol"] == "000001":
                raise RuntimeError("hist unavailable")
            return daily_history_rows("8", "8.1", "7.1", "7.2", "2000", "1.2")

    bars = AkShareProvider(ak_module=FakeAkWithOneHistFailure()).get_daily_bars(
        date(2026, 5, 31)
    )

    assert bars["ticker"].tolist() == ["600000.SH"]
    assert bars["close"].tolist() == [7.2]


def test_historical_sample_fallback_respects_limit():
    class FakeAkWithLimit:
        def __init__(self):
            self.hist_symbols = []

        def stock_zh_a_spot_em(self):
            raise RuntimeError("eastmoney proxy down")

        def stock_zh_a_spot(self):
            raise RuntimeError("fallback down")

        def stock_info_a_code_name(self):
            return pd.DataFrame(
                [
                    {"code": "930001", "name": "未知代码"},
                    {"code": "000001", "name": "平安银行"},
                    {"code": "600000", "name": "浦发银行"},
                    {"code": "000002", "name": "万科A"},
                ]
            )

        def stock_zh_a_hist(self, **kwargs):
            self.hist_symbols.append(kwargs["symbol"])
            return daily_history_rows("1", "2", "0.5", "1.5", "100", "0.5")

    fake_ak = FakeAkWithLimit()
    bars = AkShareProvider(
        ak_module=fake_ak, history_fallback_limit=2
    ).get_daily_bars(date(2026, 5, 31))

    assert fake_ak.hist_symbols == ["000001", "600000"]
    assert bars["ticker"].tolist() == ["000001.SZ", "600000.SH"]


def test_historical_sample_fallback_failure_is_reported():
    class FakeAkWithFailingHistoricalFallback:
        def stock_zh_a_spot_em(self):
            raise RuntimeError("eastmoney proxy down")

        def stock_zh_a_spot(self):
            raise RuntimeError("fallback down")

        def stock_info_a_code_name(self):
            return pd.DataFrame([{"code": "000001", "name": "平安银行"}])

        def stock_zh_a_hist(self, **kwargs):
            raise RuntimeError("hist unavailable")

    with pytest.raises(AkShareProviderError) as exc_info:
        AkShareProvider(
            ak_module=FakeAkWithFailingHistoricalFallback()
        ).get_daily_bars(date(2026, 5, 31))

    message = str(exc_info.value)
    assert "historical sample fallback" in message
    assert "hist unavailable" in message


def test_get_stock_infos_skips_invalid_and_unknown_codes():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {"代码": "000001", "名称": "平安银行"},
                {"代码": "920001", "名称": "北证920"},
                {"代码": "930001", "名称": "九号未知"},
                {"代码": "123456", "名称": "未知前缀"},
                {"代码": "00000A", "名称": "坏代码"},
                {"代码": None, "名称": "空代码"},
                {"代码": "1", "名称": "短代码"},
            ]
        )
    )

    infos = AkShareProvider(ak_module=fake_ak).get_stock_infos(date(2026, 5, 31))

    assert [info.ticker for info in infos] == ["000001.SZ", "920001.BJ"]


def test_get_daily_bars_normalizes_columns_and_flags_statuses():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {
                    "代码": "000001",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": "1000",
                    "涨跌幅": "9.8",
                },
                {
                    "代码": "600000",
                    "今开": "8",
                    "最高": "8.1",
                    "最低": "7.1",
                    "最新价": "7.2",
                    "成交额": "2000",
                    "涨跌幅": "-9.8",
                },
                {
                    "代码": "430001",
                    "今开": None,
                    "最高": None,
                    "最低": None,
                    "最新价": None,
                    "成交额": "0",
                    "涨跌幅": None,
                },
            ]
        )
    )

    bars = AkShareProvider(ak_module=fake_ak).get_daily_bars(date(2026, 5, 31))

    assert list(bars.columns) == [
        "ticker",
        "open",
        "high",
        "low",
        "close",
        "turnover_value",
        "is_suspended",
        "is_limit_up",
        "is_limit_down",
    ]
    assert bars["ticker"].tolist() == ["000001.SZ", "600000.SH", "430001.BJ"]
    assert bars["open"].tolist()[:2] == [10, 8]
    assert bars["close"].tolist()[:2] == [10.5, 7.2]
    assert bars["turnover_value"].tolist() == [1000, 2000, 0]
    assert bars["is_suspended"].tolist() == [False, False, True]
    assert bars["is_limit_up"].tolist() == [True, False, False]
    assert bars["is_limit_down"].tolist() == [False, True, False]


def test_get_daily_bars_raises_for_missing_required_columns():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {
                    "代码": "000001",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                }
            ]
        )
    )

    with pytest.raises(AkShareProviderError, match="成交额"):
        AkShareProvider(ak_module=fake_ak).get_daily_bars(date(2026, 5, 31))


def test_get_daily_bars_allows_missing_pct_change_and_skips_invalid_codes():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {
                    "代码": "000001",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": "1000",
                },
                {
                    "代码": "930001",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": "1000",
                },
                {
                    "代码": None,
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": "1000",
                },
            ]
        )
    )

    bars = AkShareProvider(ak_module=fake_ak).get_daily_bars(date(2026, 5, 31))

    assert bars["ticker"].tolist() == ["000001.SZ"]
    assert not bars["ticker"].isna().any()
    assert bars["is_limit_up"].tolist() == [False]
    assert bars["is_limit_down"].tolist() == [False]


def test_get_daily_bars_marks_nonfinite_close_and_turnover_suspended():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {
                    "代码": "000001",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": None,
                    "成交额": "1000",
                },
                {
                    "代码": "000002",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": None,
                },
                {
                    "代码": "000003",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "inf",
                    "成交额": "1000",
                },
                {
                    "代码": "000004",
                    "今开": "10",
                    "最高": "11",
                    "最低": "9",
                    "最新价": "10.5",
                    "成交额": "-inf",
                },
            ]
        )
    )

    bars = AkShareProvider(ak_module=fake_ak).get_daily_bars(date(2026, 5, 31))

    assert bars["ticker"].tolist() == [
        "000001.SZ",
        "000002.SZ",
        "000003.SZ",
        "000004.SZ",
    ]
    assert bars["is_suspended"].tolist() == [True, True, True, True]


def test_get_heat_scores_ranks_turnover_and_empty_schema_works():
    fake_ak = FakeAkModule(
        spot=pd.DataFrame(
            [
                {
                    "代码": "000001",
                    "今开": 1,
                    "最高": 1,
                    "最低": 1,
                    "最新价": 1,
                    "成交额": 100,
                },
                {
                    "代码": "000002",
                    "今开": 1,
                    "最高": 1,
                    "最低": 1,
                    "最新价": 1,
                    "成交额": 300,
                },
                {
                    "代码": "000003",
                    "今开": 1,
                    "最高": 1,
                    "最低": 1,
                    "最新价": 1,
                    "成交额": 200,
                },
            ]
        )
    )

    heat_scores = AkShareProvider(ak_module=fake_ak).get_heat_scores(date(2026, 5, 31))

    assert heat_scores["ticker"].tolist() == ["000001.SZ", "000002.SZ", "000003.SZ"]
    assert heat_scores["heat_score"].tolist() == pytest.approx(
        [100 / 3, 100, 200 / 3]
    )

    empty_spot = pd.DataFrame(columns=["代码", "今开", "最高", "最低", "最新价", "成交额"])
    empty = AkShareProvider(ak_module=FakeAkModule(spot=empty_spot)).get_heat_scores(
        date(2026, 5, 31)
    )
    assert list(empty.columns) == ["ticker", "heat_score"]
    assert empty.empty


def test_get_index_bars_normalizes_symbol_and_dates():
    fake_ak = FakeAkModule(
        index=pd.DataFrame([{"收盘": "5000.5", "涨跌幅": "1.23"}])
    )

    bars = AkShareProvider(ak_module=fake_ak).get_index_bars(
        "000985.CSI", date(2026, 5, 31)
    )

    assert fake_ak.index_calls == [
        {
            "symbol": "000985",
            "period": "daily",
            "start_date": "20260531",
            "end_date": "20260531",
        }
    ]
    assert bars.to_dict("records") == [
        {"symbol": "000985.CSI", "close": 5000.5, "return": 1.23}
    ]


def test_get_index_bars_wraps_runtime_errors():
    class FakeAkWithIndexError:
        def index_zh_a_hist(self, **kwargs):
            raise RuntimeError("index unavailable")

    with pytest.raises(AkShareProviderError, match="index_zh_a_hist"):
        AkShareProvider(ak_module=FakeAkWithIndexError()).get_index_bars(
            "000985.CSI", date(2026, 5, 31)
        )


def test_missing_real_akshare_import_raises_provider_error(monkeypatch):
    real_import = __import__

    def fake_import(name, *args, **kwargs):
        if name == "akshare":
            raise ImportError("missing")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr("builtins.__import__", fake_import)

    with pytest.raises(AkShareProviderError, match="akshare is required"):
        AkShareProvider().get_daily_bars(date(2026, 5, 31))


def test_missing_index_adapter_raises_provider_error():
    class FakeAkWithoutIndex:
        pass

    with pytest.raises(AkShareProviderError, match="index_zh_a_hist"):
        AkShareProvider(ak_module=FakeAkWithoutIndex()).get_index_bars(
            "000985.CSI", date(2026, 5, 31)
        )
