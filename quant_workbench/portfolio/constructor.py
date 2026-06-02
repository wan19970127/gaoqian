import numpy as np
import pandas as pd

from quant_workbench.risk.veto import VetoResult


class PortfolioConstructionError(ValueError):
    pass


def build_target_portfolio(
    candidates: pd.DataFrame,
    vetoes: dict[str, VetoResult],
    target_count: int,
) -> pd.DataFrame:
    if target_count < 1:
        raise PortfolioConstructionError("target_count must be at least 1")

    required_columns = {"ticker", "final_score"}
    missing_columns = required_columns - set(candidates.columns)
    if missing_columns:
        missing = ", ".join(sorted(missing_columns))
        raise PortfolioConstructionError(f"Missing required candidate columns: {missing}")

    for ticker, veto in vetoes.items():
        if not isinstance(veto, VetoResult):
            raise PortfolioConstructionError(f"Invalid veto result for ticker {ticker}: {veto!r}")

    allowed = candidates.copy()
    if allowed["ticker"].duplicated().any():
        raise PortfolioConstructionError("Duplicate ticker in candidates")

    final_score = pd.to_numeric(allowed["final_score"], errors="coerce")
    if final_score.isna().any() or not np.isfinite(final_score).all():
        raise PortfolioConstructionError("final_score must be numeric and finite")
    allowed["final_score"] = final_score

    if allowed.empty:
        selected = allowed.copy()
        selected["target_weight"] = []
        return selected.reset_index(drop=True)

    allowed["is_vetoed"] = allowed["ticker"].map(
        lambda ticker: vetoes.get(ticker).is_vetoed if ticker in vetoes else False
    )
    allowed = allowed[~allowed["is_vetoed"]]
    selected = allowed.sort_values("final_score", ascending=False).head(target_count).copy()
    if selected.empty:
        selected["target_weight"] = []
        return selected.reset_index(drop=True)
    selected["target_weight"] = 1.0 / len(selected)
    return selected.reset_index(drop=True)
