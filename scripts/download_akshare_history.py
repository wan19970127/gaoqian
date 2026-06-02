from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from quant_workbench.config.loader import load_config
from quant_workbench.data.akshare_history import AkShareHistoryDownloader
from quant_workbench.data.history_store import LocalHistoryStore


DEFAULT_TICKERS = [
    "000001.SZ",
    "000002.SZ",
    "000333.SZ",
    "000651.SZ",
    "000858.SZ",
    "002230.SZ",
    "002415.SZ",
    "300059.SZ",
    "300750.SZ",
    "600000.SH",
    "600030.SH",
    "600036.SH",
    "600519.SH",
    "600900.SH",
    "601318.SH",
    "601899.SH",
    "688981.SH",
]


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download real AkShare A-share daily history into local CSV cache."
    )
    parser.add_argument("--start", type=parse_date, required=True)
    parser.add_argument("--end", type=parse_date, required=True)
    parser.add_argument(
        "--tickers",
        default=",".join(DEFAULT_TICKERS),
        help="Comma-separated A-share tickers, e.g. 000001.SZ,600000.SH.",
    )
    parser.add_argument("--data-dir", type=Path, default=Path("data/market"))
    parser.add_argument("--timeout", type=int, default=10)
    parser.add_argument(
        "--skip-index",
        action="store_true",
        help="Download stock history only. Backtest will run without benchmark excess metrics.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    tickers = [ticker.strip() for ticker in args.tickers.split(",") if ticker.strip()]
    if not tickers:
        print("no tickers provided", file=sys.stderr)
        return 2

    config = load_config()
    downloader = AkShareHistoryDownloader(timeout=args.timeout)
    store = LocalHistoryStore(args.data_dir)

    infos = downloader.download_stock_infos(tickers)
    bars = downloader.download_daily_bars(tickers, args.start, args.end)
    store.save_stock_infos(infos)
    store.save_daily_bars(bars)
    index_count = 0
    if not args.skip_index:
        index_bars = downloader.download_index_bars(
            config["benchmark"]["symbol"],
            args.start,
            args.end,
        )
        store.save_index_bars(index_bars)
        index_count = len(index_bars)
    print(
        f"saved {len(bars)} stock bars, {index_count} index bars "
        f"for {len(tickers)} tickers to {args.data_dir}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
