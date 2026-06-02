import pytest

from quant_workbench.risk.veto import RiskVetoError, apply_risk_vetoes


def test_risk_veto_blocks_st_suspended_and_limit_up_buy():
    rows = [
        {"ticker": "A", "is_st": True, "is_suspended": False, "is_limit_up": False, "risk_event_score": 0},
        {"ticker": "B", "is_st": False, "is_suspended": True, "is_limit_up": False, "risk_event_score": 0},
        {"ticker": "C", "is_st": False, "is_suspended": False, "is_limit_up": True, "risk_event_score": 0},
        {"ticker": "D", "is_st": False, "is_suspended": False, "is_limit_up": False, "risk_event_score": 20},
    ]

    result = apply_risk_vetoes(rows, risk_event_threshold=80)

    assert result["A"].is_vetoed
    assert result["B"].is_vetoed
    assert result["C"].is_vetoed
    assert not result["D"].is_vetoed


def test_risk_veto_coerces_string_booleans():
    rows = [
        {"ticker": "A", "is_st": "yes", "is_suspended": "false", "is_limit_up": "0", "risk_event_score": "0"},
        {"ticker": "B", "is_st": "n", "is_suspended": "1", "is_limit_up": "no", "risk_event_score": "0"},
        {"ticker": "C", "is_st": "false", "is_suspended": "0", "is_limit_up": "true", "risk_event_score": "0"},
        {"ticker": "D", "is_st": "y", "is_suspended": "true", "is_limit_up": "1", "risk_event_score": "0"},
    ]

    result = apply_risk_vetoes(rows, risk_event_threshold=80)

    assert result["A"].reasons == ("ST or delisting-risk name",)
    assert result["B"].reasons == ("suspended",)
    assert result["C"].reasons == ("limit-up prevents buy execution",)
    assert result["D"].reasons == (
        "ST or delisting-risk name",
        "suspended",
        "limit-up prevents buy execution",
    )


def test_risk_veto_rejects_unknown_boolean_string():
    rows = [{"ticker": "A", "is_st": "maybe", "risk_event_score": 0}]

    with pytest.raises(RiskVetoError, match="Invalid boolean value"):
        apply_risk_vetoes(rows, risk_event_threshold=80)


def test_risk_veto_rejects_duplicate_tickers():
    rows = [
        {"ticker": "A", "risk_event_score": 0},
        {"ticker": "A", "risk_event_score": 1},
    ]

    with pytest.raises(RiskVetoError, match="Duplicate ticker"):
        apply_risk_vetoes(rows, risk_event_threshold=80)


@pytest.mark.parametrize("score", [None, "bad", float("inf"), float("-inf"), float("nan")])
def test_risk_veto_rejects_missing_non_numeric_and_non_finite_scores(score):
    row = {"ticker": "A"}
    if score is not None:
        row["risk_event_score"] = score

    with pytest.raises(RiskVetoError, match="Invalid risk_event_score"):
        apply_risk_vetoes([row], risk_event_threshold=80)


def test_risk_veto_vetoes_score_equal_to_threshold():
    rows = [{"ticker": "A", "risk_event_score": "80"}]

    result = apply_risk_vetoes(rows, risk_event_threshold=80)

    assert result["A"].is_vetoed
    assert result["A"].reasons == ("risk event score exceeds threshold",)


def test_risk_veto_reasons_are_immutable():
    rows = [{"ticker": "A", "is_st": True, "risk_event_score": 0}]

    result = apply_risk_vetoes(rows, risk_event_threshold=80)

    assert isinstance(result["A"].reasons, tuple)
