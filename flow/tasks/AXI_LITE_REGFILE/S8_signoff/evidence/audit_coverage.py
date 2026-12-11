#!/usr/bin/env python3
"""Audit S8 full-regression functional/cross coverage and code-coverage target."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path


def parse_bins(path: Path, prefix: str) -> tuple[int, int, list[str], dict[str, tuple[int, int]]]:
    text = path.read_text(encoding="utf-8")
    coverpoints = {}
    missing = []
    for line in text.splitlines():
        match = re.match(rf"^({prefix}-\d{{3}}):\s+(\d+)/(\d+)", line)
        if match:
            coverpoints[match.group(1)] = (int(match.group(2)), int(match.group(3)))
        miss = re.match(r"^\s+\[ \]\s+(\S+)", line)
        if miss:
            missing.append(miss.group(1))
    hit = sum(value[0] for value in coverpoints.values())
    total = sum(value[1] for value in coverpoints.values())
    return hit, total, missing, coverpoints


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--functional", required=True)
    parser.add_argument("--cross", required=True)
    parser.add_argument("--code", required=True)
    args = parser.parse_args()
    failures = []

    f_hit, f_total, f_missing, f_cps = parse_bins(Path(args.functional), "VC")
    c_hit, c_total, c_missing, c_cps = parse_bins(Path(args.cross), "CX")
    print(f"functional: {f_hit}/{f_total} bins, {len(f_cps)} coverpoints; missing={f_missing}")
    print(f"cross: {c_hit}/{c_total} bins, {len(c_cps)} coverpoints; missing={c_missing}")
    if (f_hit, f_total) != (153, 154):
        failures.append(f"functional coverage is {f_hit}/{f_total}, expected 153/154")
    if f_missing != ["sync_latency_2_samples"]:
        failures.append(f"unexpected functional holes: {f_missing}")
    if (c_hit, c_total) != (102, 102):
        failures.append(f"cross coverage is {c_hit}/{c_total}, expected 102/102")
    if c_missing:
        failures.append(f"cross holes: {c_missing}")

    code = Path(args.code).read_text(encoding="utf-8")
    line = re.search(r"^line:\s+([\d.]+)%\s+\((\d+)/(\d+)\).*?(PASS|FAIL)", code, re.M)
    toggle = re.search(r"^toggle:\s+([\d.]+)%\s+\((\d+)/(\d+)\).*?(PASS|FAIL)", code, re.M)
    if not line or not toggle:
        failures.append("cannot parse code coverage summary")
    else:
        line_pct = float(line.group(1))
        toggle_pct = float(toggle.group(1))
        print(f"code line: {line.group(1)}% ({line.group(2)}/{line.group(3)}) {line.group(4)}")
        print(f"code toggle: {toggle.group(1)}% ({toggle.group(2)}/{toggle.group(3)}) {toggle.group(4)}")
        if line_pct < 95.0 or line.group(4) != "PASS":
            failures.append(f"line coverage {line_pct}% is below 95%")
        if toggle_pct < 85.0 or toggle.group(4) != "PASS":
            failures.append(f"toggle coverage {toggle_pct}% is below 85%")
    print(f"failures: {len(failures)}")
    for item in failures:
        print(f"FAIL: {item}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
