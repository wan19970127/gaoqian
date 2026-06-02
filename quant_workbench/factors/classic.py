import pandas as pd


def add_classic_factor_score(universe: pd.DataFrame) -> pd.DataFrame:
    scored = universe.copy()
    close_rank = scored["close"].rank(pct=True, ascending=True)
    turnover_rank = scored["turnover_value"].rank(pct=True, ascending=True)
    intraday_return = (scored["close"] - scored["open"]) / scored["open"]
    intraday_return = intraday_return.where(
        (intraday_return != float("inf")) & (intraday_return != float("-inf"))
    )
    intraday_strength = intraday_return.rank(pct=True)
    scored["classic_factor_score"] = (
        40 * intraday_strength
        + 35 * turnover_rank
        + 25 * (1 - close_rank)
    ).fillna(0)
    return scored
