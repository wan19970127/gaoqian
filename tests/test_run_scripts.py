from __future__ import annotations

import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from quant_workbench.cli.run_one_day import (
    build_parser,
    run_report,
    run_with_provider_factory,
)
from quant_workbench.data.akshare_provider import AkShareProviderError
from quant_workbench.data.mock import MockDataProvider


REPO_ROOT = Path(__file__).resolve().parents[1]


def test_run_report_with_mock_provider_writes_utf8_markdown(tmp_path):
    output = tmp_path / "reports" / "daily.md"

    run_report(MockDataProvider(), date(2026, 5, 31), output)

    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert "# 量化工作台日报" in content
    assert "目标组合" in content
    assert any(ticker in content for ticker in ["000001.SZ", "000002.SZ", "600000.SH"])
    assert "- buy " in content


def test_run_report_prints_to_stdout_when_output_is_none(capsys):
    report = run_report(MockDataProvider(), date(2026, 5, 31), None)

    captured = capsys.readouterr()
    assert captured.out == report
    assert "# 量化工作台日报" in captured.out
    assert "目标组合" in captured.out


def test_mock_script_stdout_bytes_are_utf8():
    script = REPO_ROOT / "scripts" / "run_one_day_mock.py"

    result = subprocess.run(
        [sys.executable, str(script), "--date", "2026-05-31"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
    )

    content = result.stdout.decode("utf-8")
    assert "# 量化工作台日报" in content


def test_date_parser_rejects_invalid_date():
    parser = build_parser()

    with pytest.raises(SystemExit):
        parser.parse_args(["--date", "2026-99-99"])


def test_provider_error_returns_nonzero_without_akshare(capsys):
    def failing_provider():
        raise AkShareProviderError("akshare unavailable")

    exit_code = run_with_provider_factory(
        failing_provider,
        ["--date", "2026-05-31"],
        provider_errors=(AkShareProviderError,),
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "provider error: akshare unavailable" in captured.err
    assert "AkShare provider error" not in captured.err


def test_provider_error_generates_fallback_report_by_default(tmp_path, capsys):
    output = tmp_path / "reports" / "fallback.md"

    def failing_provider():
        raise AkShareProviderError("akshare unavailable")

    exit_code = run_with_provider_factory(
        failing_provider,
        ["--date", "2026-05-31", "--output", str(output)],
        provider_errors=(AkShareProviderError,),
        provider_error_label="AkShare provider error",
        fallback_provider_factory=MockDataProvider,
        fallback_provider_label="MockDataProvider",
    )

    captured = capsys.readouterr()
    content = output.read_text(encoding="utf-8")
    assert exit_code == 0
    assert "AkShare provider error" in captured.err
    assert "MockDataProvider fallback" in captured.err
    assert content.startswith("> 注意：AkShare provider error")
    assert "MockDataProvider fallback" in content
    assert "# " in content


def test_provider_error_no_fallback_returns_nonzero_and_writes_no_report(tmp_path, capsys):
    output = tmp_path / "reports" / "fallback.md"

    def failing_provider():
        raise AkShareProviderError("akshare unavailable")

    exit_code = run_with_provider_factory(
        failing_provider,
        ["--date", "2026-05-31", "--output", str(output), "--no-fallback"],
        provider_errors=(AkShareProviderError,),
        provider_error_label="AkShare provider error",
        fallback_provider_factory=MockDataProvider,
        fallback_provider_label="MockDataProvider",
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert not output.exists()
    assert "AkShare provider error: akshare unavailable" in captured.err
    assert "MockDataProvider fallback" not in captured.err


def test_akshare_provider_error_label_is_configurable(capsys):
    def failing_provider():
        raise AkShareProviderError("akshare unavailable")

    exit_code = run_with_provider_factory(
        failing_provider,
        ["--date", "2026-05-31"],
        provider_errors=(AkShareProviderError,),
        provider_error_label="AkShare provider error",
    )

    captured = capsys.readouterr()
    assert exit_code == 2
    assert "AkShare provider error: akshare unavailable" in captured.err
    assert "akshare unavailable" in captured.err
