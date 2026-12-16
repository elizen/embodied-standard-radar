#!/usr/bin/env python3
"""Embodied AI & Standard Radar CLI entry point (Python 3 stdlib only)."""

from __future__ import annotations

import sys
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from radar.cli import main  # noqa: E402


if __name__ == "__main__":
    raise SystemExit(main())
