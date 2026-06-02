from __future__ import annotations

import argparse
import json
import sys
from datetime import date
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from quant_workbench.backtest.history_runner import run_history_backtest
from quant_workbench.ai.openai_provider import OpenAIProvider
from quant_workbench.config.loader import load_config
from quant_workbench.data.cninfo_announcements import CninfoAnnouncementProvider
from quant_workbench.data.history_store import LocalHistoryStore
from quant_workbench.data.news_provider import CompositeEvidenceProvider, RssNewsProvider
from quant_workbench.reports.backtest import render_backtest_summary


def parse_date(value: str) -> date:
    return date.fromisoformat(value)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run multi-day backtest from real historical CSV cache."
    )
    parser.add_argument("--start", type=parse_date, required=True)
    parser.add_argument("--end", type=parse_date, required=True)
    parser.add_argument("--data-dir", type=Path, default=None)
    parser.add_argument("--output-dir", type=Path, default=Path("reports"))
    parser.add_argument(
        "--llm",
        choices=["config", "mock", "openai-compatible"],
        default="config",
        help="LLM provider for AI report factor. config reads quant_workbench/config/default.yaml.",
    )
    parser.add_argument(
        "--cninfo-announcements",
        action="store_true",
        help="Fetch CNINFO announcements for each AI-analyzed ticker.",
    )
    parser.add_argument(
        "--news",
        action="store_true",
        help="Fetch configured RSS news sources for each AI-analyzed ticker.",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    config = load_config()
    data_dir = args.data_dir or Path(config["data"]["history_data_dir"])
    store = LocalHistoryStore(data_dir)
    llm_provider = _build_llm_provider(args.llm, config)
    evidence_provider = _build_evidence_provider(
        include_cninfo=args.cninfo_announcements,
        include_news=args.news,
        config=config,
    )
    result = run_history_backtest(
        store,
        args.start,
        args.end,
        config=config,
        llm_provider=llm_provider,
        evidence_provider=evidence_provider,
    )

    args.output_dir.mkdir(parents=True, exist_ok=True)
    suffix = f"{args.start}_{args.end}"
    summary_path = args.output_dir / f"backtest_summary_{suffix}.md"
    metrics_path = args.output_dir / f"backtest_metrics_{suffix}.json"
    equity_path = args.output_dir / f"equity_curve_{suffix}.csv"
    trades_path = args.output_dir / f"trades_{suffix}.csv"

    summary_path.write_text(render_backtest_summary(result), encoding="utf-8")
    metrics_path.write_text(
        json.dumps(result["metrics"], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    result["equity_curve"].to_csv(equity_path, index=False, encoding="utf-8")
    _trades_frame(result["trades"]).to_csv(trades_path, index=False, encoding="utf-8")

    print(f"summary: {summary_path}")
    print(f"metrics: {metrics_path}")
    print(f"equity: {equity_path}")
    print(f"trades: {trades_path}")
    return 0


def _trades_frame(trades):
    import pandas as pd

    return pd.DataFrame(
        [
            {
                "trade_date": trade.trade_date,
                "ticker": trade.ticker,
                "side": trade.side,
                "quantity": trade.quantity,
                "price": trade.price,
                "cost": trade.cost,
                "reason": trade.reason,
            }
            for trade in trades
        ],
        columns=[
            "trade_date",
            "ticker",
            "side",
            "quantity",
            "price",
            "cost",
            "reason",
        ],
    )


def _build_llm_provider(mode: str, config: dict):
    provider = config.get("llm", {}).get("provider", "mock") if mode == "config" else mode
    if provider == "openai-compatible":
        return OpenAIProvider.from_config(config)
    return None


def _build_evidence_provider(include_cninfo: bool, include_news: bool, config: dict):
    news_provider = RssNewsProvider.from_config(config) if include_news else None
    announcement_provider = CninfoAnnouncementProvider() if include_cninfo else None
    if news_provider is None and announcement_provider is None:
        return None
    return CompositeEvidenceProvider(
        announcement_provider=announcement_provider,
        news_provider=news_provider,
    )


if __name__ == "__main__":
    raise SystemExit(main())
