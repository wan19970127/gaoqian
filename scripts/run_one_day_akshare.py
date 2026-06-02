from __future__ import annotations

import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from quant_workbench.cli.run_one_day import run_akshare


if __name__ == "__main__":
    raise SystemExit(run_akshare())
