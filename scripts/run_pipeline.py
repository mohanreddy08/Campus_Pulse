"""Single-command CLI runner for the Campus Pulse data pipeline.

Usage (from project root or anywhere):
    python scripts/run_pipeline.py
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root is importable regardless of current working directory
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.main import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
