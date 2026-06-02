from datetime import date
import numpy as np
import pandas as pd

from quant_workbench.data.base import DataProvider


INFO_COLUMNS = ["ticker", "name", "market", "list_date", "is_st", "exchange"]


def build_universe(provider: DataProvider, as_of_date: date, config: dict) -> pd.DataFrame:
    infos = provider.get_stock_infos(as_of_date)
    bars = provider.get_daily_bars(as_of_date)
    info_rows = [
        {
            "ticker": item.ticker,
            "name": item.name,
            "market": item.market,
            "list_date": item.list_date,
            "is_st": item.is_st,
            "exchange": item.exchange,
        }
        for item in infos
    ]
    info_df = pd.DataFrame(info_rows, columns=INFO_COLUMNS)
    universe = info_df.merge(bars, on="ticker", how="inner")

    settings = config["universe"]
    if settings["exclude_st"]:
        universe = universe[universe["is_st"] == False]
    if settings["exclude_bse"]:
        universe = universe[universe["exchange"] != "BSE"]

    min_days = settings["min_listing_days"]
    listed_days = (pd.Timestamp(as_of_date) - pd.to_datetime(universe["list_date"])).dt.days
    universe = universe[listed_days >= min_days]

    universe = universe[universe["is_suspended"] == False].copy()
    universe["turnover_value"] = pd.to_numeric(
        universe["turnover_value"],
        errors="coerce",
    )
    turnover_is_valid = universe["turnover_value"].gt(0) & np.isfinite(
        universe["turnover_value"]
    )
    universe = universe[turnover_is_valid]
    universe = universe[universe["turnover_value"] >= settings["min_avg_turnover_20d"]]
    return universe.reset_index(drop=True)
