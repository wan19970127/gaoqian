from datetime import date

import pandas as pd

from quant_workbench.candidates.builder import build_candidate_pool
from quant_workbench.config.loader import load_config
from quant_workbench.data.mock import MockDataProvider
from quant_workbench.factors.classic import add_classic_factor_score
from quant_workbench.universe.filters import build_universe


def test_candidate_pool_combines_classic_heat_and_current_holdings():
    provider = MockDataProvider()
    config = load_config()
    universe = build_universe(provider, date(2026, 5, 31), config)

    candidates = build_candidate_pool(
        universe=universe,
        heat_scores=provider.get_heat_scores(date(2026, 5, 31)),
        current_holdings=["000002.SZ"],
        config=config,
    )

    assert "ticker" in candidates.columns
    assert "classic_factor_score" in candidates.columns
    assert "heat_score" in candidates.columns
    assert "000002.SZ" in set(candidates["ticker"])


def test_candidate_pool_uses_max_duplicate_heat_score():
    provider = MockDataProvider()
    config = load_config()
    universe = build_universe(provider, date(2026, 5, 31), config)
    heat_scores = pd.DataFrame(
        [
            {"ticker": "000001.SZ", "heat_score": 1},
            {"ticker": "000001.SZ", "heat_score": 99},
            {"ticker": "000002.SZ", "heat_score": 40},
        ]
    )

    candidates = build_candidate_pool(
        universe=universe,
        heat_scores=heat_scores,
        current_holdings=[],
        config=config,
    )

    row = candidates[candidates["ticker"] == "000001.SZ"].iloc[0]
    assert row["heat_score"] == 99


def test_candidate_pool_accepts_empty_heat_scores():
    provider = MockDataProvider()
    config = load_config()
    universe = build_universe(provider, date(2026, 5, 31), config)
    heat_scores = pd.DataFrame(columns=["ticker", "heat_score"])

    candidates = build_candidate_pool(
        universe=universe,
        heat_scores=heat_scores,
        current_holdings=[],
        config=config,
    )

    assert candidates["heat_score"].tolist() == [0] * len(candidates)


def test_classic_factor_score_replaces_non_finite_values():
    universe = pd.DataFrame(
        [
            {"ticker": "000001.SZ", "open": 0.0, "close": 1.0, "turnover_value": 1},
            {"ticker": "000002.SZ", "open": 1.0, "close": 2.0, "turnover_value": 2},
        ]
    )

    scored = add_classic_factor_score(universe)

    assert scored["classic_factor_score"].notna().all()
    assert scored.loc[scored["ticker"] == "000001.SZ", "classic_factor_score"].iloc[0] == 0
