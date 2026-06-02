from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from quant_workbench.data.baostock_history import BaoStockHistoryDownloader
from quant_workbench.config.loader import load_config
from quant_workbench.data.history_store import LocalHistoryStore
from scripts.download_akshare_history import DEFAULT_TICKERS


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download real BaoStock A-share daily history into local CSV cache."
    )
    parser.add_argument("--start", type=parse_date, required=True)
    parser.add_argument("--end", type=parse_date, required=True)
    parser.add_argument(
        "--tickers",
        default=",".join(DEFAULT_TICKERS),
        help="Comma-separated A-share tickers, e.g. 000001.SZ,600000.SH.",
    )
    parser.add_argument("--data-dir", type=Path, default=None)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config()
    tickers = [ticker.strip() for ticker in args.tickers.split(",") if ticker.strip()]
    if not tickers:
        print("no tickers provided", file=sys.stderr)
        return 2

    downloader = BaoStockHistoryDownloader()
    data_dir = args.data_dir or Path(config["data"]["history_data_dir"])
    store = LocalHistoryStore(data_dir)
    bars = downloader.download_daily_bars(tickers, args.start, args.end)
    infos = downloader.download_stock_infos(tickers)

    store.save_daily_bars(bars)
    store.save_stock_infos(infos)
    print(f"saved {len(bars)} BaoStock bars for {len(tickers)} tickers to {data_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
