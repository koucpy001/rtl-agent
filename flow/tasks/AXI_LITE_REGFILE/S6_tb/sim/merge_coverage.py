#!/usr/bin/env python3
"""Merge per-run functional/cross coverage JSON into the full-tier report.

Each simulator process writes one JSON snapshot (the last test's finish() call
contains the cumulative hits for that process).  This script sums the snapshots
from the directed run and all 120 seed runs and writes the aggregate reports.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Dict, List

S6_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(S6_DIR / "tb"))

from coverage_model import CROSS_BINS, FUNCTIONAL_BINS  # noqa: E402


def empty_hits() -> Dict[str, Dict[str, int]]:
    return {
        "functional": {name: 0 for bins in FUNCTIONAL_BINS.values() for name in bins},
        "cross": {name: 0 for bins in CROSS_BINS.values() for name in bins},
    }


def build_report(bins: Dict[str, List[str]], hits: Dict[str, int], title: str) -> str:
    lines = [f"# AXI_LITE_REGFILE {title}", "# Source: S4_vplan/coverage.yaml"]
    total = 0
    hit_total = 0
    for cp, names in bins.items():
        cp_hits = sum(1 for name in names if hits[name])
        total += len(names)
        hit_total += cp_hits
        lines.append(f"{cp}: {cp_hits}/{len(names)}")
        for name in names:
            mark = "x" if hits[name] else " "
            lines.append(f"  [{mark}] {name} (hits={hits[name]})")
    lines.append(f"TOTAL: {hit_total}/{total} bins hit")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()

    snapshots = sorted(args.dir.glob("*.json"))
    if not snapshots:
        print(f"ERROR: no coverage snapshots in {args.dir}", file=sys.stderr)
        return 1
    hits = empty_hits()
    cycles = 0
    reset_cycles = 0
    for path in snapshots:
        data = json.loads(path.read_text(encoding="utf-8"))
        cycles += int(data.get("cycles", 0))
        reset_cycles += int(data.get("reset_cycles", 0))
        for category, table in (("functional", FUNCTIONAL_BINS), ("cross", CROSS_BINS)):
            source = data.get(category, {})
            for cp, names in table.items():
                for name in names:
                    hits[category][name] += int(source.get(name, 0))

    args.out.mkdir(parents=True, exist_ok=True)
    functional = build_report(FUNCTIONAL_BINS, hits["functional"], "functional coverage")
    cross = build_report(CROSS_BINS, hits["cross"], "cross coverage")
    (args.out / "coverage_functional.txt").write_text(functional, encoding="utf-8")
    (args.out / "coverage_cross.txt").write_text(cross, encoding="utf-8")
    f_hit = sum(1 for name in hits["functional"] if hits["functional"][name])
    c_hit = sum(1 for name in hits["cross"] if hits["cross"][name])
    summary = [
        "# AXI_LITE_REGFILE coverage summary (full tier)",
        f"runs merged: {len(snapshots)}",
        f"functional: {f_hit}/{len(hits['functional'])}",
        f"cross: {c_hit}/{len(hits['cross'])}",
        f"sampled cycles: {cycles}",
        f"reset cycles: {reset_cycles}",
        "Sources: full_directed.xml plus seed1001..seed1120 runs.",
    ]
    (args.out / "coverage_summary.log").write_text("\n".join(summary) + "\n", encoding="utf-8")
    print("\n".join(summary))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
