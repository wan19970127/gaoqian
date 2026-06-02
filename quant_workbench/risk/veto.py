from dataclasses import dataclass
from math import isfinite
from typing import Any, Iterable, Mapping


class RiskVetoError(ValueError):
    pass


@dataclass(frozen=True)
class VetoResult:
    ticker: str
    is_vetoed: bool
    reasons: tuple[str, ...]


def _parse_bool(value: Any, field_name: str, ticker: str) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, int) and value in (0, 1):
        return value == 1
    if isinstance(value, str):
        normalized = value.strip().lower()
        if normalized in {"true", "yes", "y", "1"}:
            return True
        if normalized in {"false", "no", "n", "0"}:
            return False
    raise RiskVetoError(f"Invalid boolean value for {field_name} on ticker {ticker}: {value!r}")


def _parse_risk_event_score(row: Mapping[str, Any], ticker: str) -> float:
    if "risk_event_score" not in row:
        raise RiskVetoError(f"Invalid risk_event_score for ticker {ticker}: missing")
    try:
        score = float(row["risk_event_score"])
    except (TypeError, ValueError) as exc:
        raise RiskVetoError(
            f"Invalid risk_event_score for ticker {ticker}: {row['risk_event_score']!r}"
        ) from exc
    if not isfinite(score):
        raise RiskVetoError(
            f"Invalid risk_event_score for ticker {ticker}: {row['risk_event_score']!r}"
        )
    return score


def apply_risk_vetoes(
    rows: Iterable[Mapping[str, Any]],
    risk_event_threshold: float,
) -> dict[str, VetoResult]:
    results: dict[str, VetoResult] = {}
    for row in rows:
        reasons: list[str] = []
        ticker = str(row["ticker"])
        if ticker in results:
            raise RiskVetoError(f"Duplicate ticker: {ticker}")

        if _parse_bool(row.get("is_st", False), "is_st", ticker):
            reasons.append("ST or delisting-risk name")
        if _parse_bool(row.get("is_suspended", False), "is_suspended", ticker):
            reasons.append("suspended")
        if _parse_bool(row.get("is_limit_up", False), "is_limit_up", ticker):
            reasons.append("limit-up prevents buy execution")
        if _parse_risk_event_score(row, ticker) >= risk_event_threshold:
            reasons.append("risk event score exceeds threshold")

        results[ticker] = VetoResult(
            ticker=ticker,
            is_vetoed=bool(reasons),
            reasons=tuple(reasons),
        )
    return results
