import pandas as pd
import pytest

from quant_workbench.portfolio.constructor import (
    PortfolioConstructionError,
    build_target_portfolio,
)
from quant_workbench.risk.veto import VetoResult


def test_build_target_portfolio_selects_non_vetoed_top_names():
    candidates = pd.DataFrame(
        [
            {"ticker": "A", "final_score": 100},
            {"ticker": "B", "final_score": 90},
            {"ticker": "C", "final_score": 80},
        ]
    )
    vetoes = {
        "A": VetoResult("A", True, ("risk",)),
        "B": VetoResult("B", False, ()),
        "C": VetoResult("C", False, ()),
    }

    target = build_target_portfolio(candidates, vetoes, target_count=2)

    assert list(target["ticker"]) == ["B", "C"]
    assert target["target_weight"].sum() == pytest.approx(1.0)


def test_build_target_portfolio_empty_selection_has_target_weight_and_reset_index():
    candidates = pd.DataFrame(
        [
            {"ticker": "A", "final_score": 100},
            {"ticker": "B", "final_score": 90},
        ]
    )
    vetoes = {
        "A": VetoResult("A", True, ("risk",)),
        "B": VetoResult("B", True, ("risk",)),
    }

    target = build_target_portfolio(candidates, vetoes, target_count=2)

    assert target.empty
    assert "target_weight" in target.columns
    assert isinstance(target.index, pd.RangeIndex)


def test_build_target_portfolio_empty_candidates_returns_stable_schema():
    candidates = pd.DataFrame(columns=["ticker", "final_score"])

    target = build_target_portfolio(candidates, {}, target_count=2)

    assert target.empty
    assert {"ticker", "final_score", "target_weight"}.issubset(target.columns)
    assert isinstance(target.index, pd.RangeIndex)


@pytest.mark.parametrize(
    "candidates",
    [
        pd.DataFrame(),
        pd.DataFrame(columns=["ticker"]),
        pd.DataFrame(columns=["final_score"]),
    ],
)
def test_build_target_portfolio_rejects_empty_candidates_missing_required_columns(candidates):
    with pytest.raises(PortfolioConstructionError, match="Missing required candidate columns"):
        build_target_portfolio(candidates, {}, target_count=1)


def test_build_target_portfolio_rejects_invalid_target_count():
    candidates = pd.DataFrame([{"ticker": "A", "final_score": 100}])

    with pytest.raises(PortfolioConstructionError):
        build_target_portfolio(candidates, {}, target_count=0)


@pytest.mark.parametrize(
    "candidates",
    [
        pd.DataFrame([{"ticker": "A"}]),
        pd.DataFrame([{"final_score": 100}]),
    ],
)
def test_build_target_portfolio_rejects_missing_required_columns(candidates):
    with pytest.raises(PortfolioConstructionError):
        build_target_portfolio(candidates, {}, target_count=1)


def test_build_target_portfolio_rejects_duplicate_tickers():
    candidates = pd.DataFrame(
        [
            {"ticker": "A", "final_score": 100},
            {"ticker": "A", "final_score": 90},
        ]
    )

    with pytest.raises(PortfolioConstructionError):
        build_target_portfolio(candidates, {}, target_count=1)


@pytest.mark.parametrize("bad_score", ["high", float("nan"), float("inf")])
def test_build_target_portfolio_rejects_invalid_final_scores(bad_score):
    candidates = pd.DataFrame([{"ticker": "A", "final_score": bad_score}])

    with pytest.raises(PortfolioConstructionError):
        build_target_portfolio(candidates, {}, target_count=1)


@pytest.mark.parametrize("bad_veto", [None, object()])
def test_build_target_portfolio_rejects_malformed_vetoes(bad_veto):
    candidates = pd.DataFrame([{"ticker": "A", "final_score": 100}])

    with pytest.raises(PortfolioConstructionError):
        build_target_portfolio(candidates, {"A": bad_veto}, target_count=1)
