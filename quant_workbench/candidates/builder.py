import pandas as pd

from quant_workbench.factors.classic import add_classic_factor_score


def build_candidate_pool(
    universe: pd.DataFrame,
    heat_scores: pd.DataFrame,
    current_holdings: list[str],
    config: dict,
) -> pd.DataFrame:
    scored = add_classic_factor_score(universe)
    normalized_heat = heat_scores.copy()
    normalized_heat["heat_score"] = pd.to_numeric(
        normalized_heat["heat_score"],
        errors="coerce",
    )
    normalized_heat = normalized_heat.groupby("ticker", as_index=False)["heat_score"].max()

    merged = scored.merge(normalized_heat, on="ticker", how="left")
    merged["heat_score"] = pd.to_numeric(merged["heat_score"], errors="coerce").fillna(0)

    classic_top_n = config["candidates"]["classic_top_n"]
    heat_top_n = config["candidates"]["heat_top_n"]
    classic_top = merged.nlargest(classic_top_n, "classic_factor_score")
    heat_top = merged.nlargest(heat_top_n, "heat_score")
    holdings = merged[merged["ticker"].isin(current_holdings)]

    candidates = pd.concat([classic_top, heat_top, holdings], ignore_index=True)
    candidates = candidates.drop_duplicates("ticker").reset_index(drop=True)
    candidates["prescreen_score"] = (
        0.55 * candidates["heat_score"]
        + 0.45 * candidates["classic_factor_score"]
    )
    return candidates.sort_values("prescreen_score", ascending=False).reset_index(drop=True)
