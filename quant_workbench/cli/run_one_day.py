from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Callable

from quant_workbench.backtest.runner import run_one_day
from quant_workbench.config.loader import load_config
from quant_workbench.data.base import DataProvider
from quant_workbench.portfolio.paper_broker import PaperBroker
from quant_workbench.reports.daily import render_daily_report


ProviderFactory = Callable[[], DataProvider]


def parse_date(value: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(
            f"invalid date {value!r}; expected YYYY-MM-DD"
        ) from exc


def build_parser(
    description: str | None = None,
    *,
    include_fallback_option: bool = False,
) -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument(
        "--date",
        dest="as_of_date",
        type=parse_date,
        default=date.today(),
        help="Report date in YYYY-MM-DD format. Defaults to today.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional Markdown output path. Prints to stdout when omitted.",
    )
    if include_fallback_option:
        parser.add_argument(
            "--no-fallback",
            action="store_true",
            help="Disable fallback report generation when the configured provider fails.",
        )
    return parser


def build_paper_broker(config: dict) -> PaperBroker:
    costs = config["costs"]
    return PaperBroker(
        initial_cash=config["portfolio"]["initial_cash"],
        commission_rate=costs["commission_rate"],
        min_commission=costs["min_commission"],
        stamp_duty_rate=costs["stamp_duty_rate"],
        transfer_fee_rate=costs["transfer_fee_rate"],
    )


def run_report(
    provider: DataProvider,
    as_of_date: date,
    output_path: str | Path | None = None,
    report_prefix: str | None = None,
) -> str:
    config = load_config()
    broker = build_paper_broker(config)
    payload = run_one_day(provider, broker, as_of_date, config)
    report = render_daily_report(payload, benchmark_name=config["benchmark"]["name"])
    if report_prefix:
        report = report_prefix.rstrip() + "\n\n" + report

    if output_path is None:
        write_stdout_utf8(report)
        return report

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(report, encoding="utf-8")
    return report


def write_stdout_utf8(text: str) -> None:
    reconfigure = getattr(sys.stdout, "reconfigure", None)
    if reconfigure is not None:
        reconfigure(encoding="utf-8")
        sys.stdout.write(text)
        return

    buffer = getattr(sys.stdout, "buffer", None)
    if buffer is not None:
        buffer.write(text.encode("utf-8"))
        buffer.flush()
        return

    sys.stdout.write(text)


def run_with_provider_factory(
    provider_factory: ProviderFactory,
    argv: list[str] | None = None,
    *,
    description: str | None = None,
    provider_errors: tuple[type[Exception], ...] = (),
    provider_error_label: str = "provider error",
    fallback_provider_factory: ProviderFactory | None = None,
    fallback_provider_label: str = "fallback provider",
) -> int:
    parser = build_parser(
        description,
        include_fallback_option=fallback_provider_factory is not None,
    )
    args = parser.parse_args(argv)

    try:
        run_report(provider_factory(), args.as_of_date, args.output)
    except provider_errors as exc:
        no_fallback = getattr(args, "no_fallback", False)
        if fallback_provider_factory is not None and not no_fallback:
            warning = (
                f"> 注意：{provider_error_label}，本报告使用 "
                f"{fallback_provider_label} fallback。错误：{exc}"
            )
            print(warning, file=sys.stderr)
            run_report(
                fallback_provider_factory(),
                args.as_of_date,
                args.output,
                report_prefix=warning,
            )
            return 0

        print(f"{provider_error_label}: {exc}", file=sys.stderr)
        return 2

    return 0


def run_mock(argv: list[str] | None = None) -> int:
    from quant_workbench.data.mock import MockDataProvider

    return run_with_provider_factory(
        MockDataProvider,
        argv,
        description="Generate one-day quant workbench report with mock data.",
    )


def run_akshare(argv: list[str] | None = None) -> int:
    from quant_workbench.data.akshare_provider import (
        AkShareProvider,
        AkShareProviderError,
    )
    from quant_workbench.data.mock import MockDataProvider

    return run_with_provider_factory(
        AkShareProvider,
        argv,
        description="Generate one-day quant workbench report with AkShare data.",
        provider_errors=(AkShareProviderError,),
        provider_error_label="AkShare provider error",
        fallback_provider_factory=MockDataProvider,
        fallback_provider_label="MockDataProvider",
    )
