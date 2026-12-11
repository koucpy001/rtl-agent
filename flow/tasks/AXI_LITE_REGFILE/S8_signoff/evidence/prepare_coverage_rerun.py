#!/usr/bin/env python3
"""Copy the frozen S6 sim harness into S8 evidence for an independent
line/toggle coverage run.  Sources are copied byte-for-byte; only path
variables are overridden on the make command line."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent.parent / "S6_tb" / "sim"
DST = Path(__file__).resolve().parent / "coverage_sim"

FILES = [
    "Makefile",
    "seeds_smoke.txt",
    "seeds_full.txt",
    "summarize.py",
    "summarize_full.py",
    "merge_coverage.py",
    "coverage_report.py",
]


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    for name in FILES:
        src = SRC / name
        if not src.exists():
            print(f"missing S6 sim input: {src}", file=sys.stderr)
            return 1
        shutil.copy2(src, DST / name)
    print(f"copied {len(FILES)} S6 sim files to {DST}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
