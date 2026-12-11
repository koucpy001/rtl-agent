#!/usr/bin/env python3
"""Audit the S8 smoke/full regression artifacts without trusting summaries alone."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, help="S8 full results directory")
    parser.add_argument("--smoke", required=True, help="S8 smoke results directory")
    parser.add_argument("--stdout", required=True, help="S8 full top-level make stdout log")
    parser.add_argument("--task", required=True, help="task directory")
    args = parser.parse_args()
    full = Path(args.dir)
    smoke = Path(args.smoke)
    task = Path(args.task)
    failures = []

    counts_path = full / "regression_counts.yaml"
    counts = yaml.safe_load(counts_path.read_text(encoding="utf-8")) if counts_path.exists() else {}
    print(f"regression_counts.yaml: {counts}")
    expected = {"tier": "full", "tests": 640, "passed": 640, "failed": 0,
                "timeouts": 0, "skipped": 0, "waived": 0, "verdict": "PASS"}
    for key, value in expected.items():
        if counts.get(key) != value:
            failures.append(f"regression_counts.{key}={counts.get(key)}, expected {value}")

    summary = (full / "full_summary.log").read_text(encoding="utf-8")
    directed = re.findall(r"^PASS (VS-\d{3})\s", summary, re.M)
    seeds = re.findall(r"^PASS seed (\d+)\s", summary, re.M)
    print(f"full_summary: directed PASS lines={len(directed)}, seed PASS lines={len(seeds)}")
    if len(directed) != 40:
        failures.append(f"full_summary has {len(directed)} directed PASS lines, expected 40")
    if len(seeds) != 120:
        failures.append(f"full_summary has {len(seeds)} seed PASS lines, expected 120")
    for keyword in ("FULL DIRECTED: PASS",):
        if keyword not in (full / "full_directed.log").read_text(encoding="utf-8"):
            failures.append(f"missing '{keyword}'")
    if "FULL SEEDS: PASS (120 seeds)" not in (full / "full_seeds.log").read_text(encoding="utf-8"):
        failures.append("full_seeds.log does not report PASS (120 seeds)")

    full_log = (full / "full.log").read_text(encoding="utf-8")
    stdout_log = Path(args.stdout).read_text(encoding="utf-8")
    if "FULL: PASS" not in stdout_log:
        failures.append("top-level full stdout does not report FULL: PASS")
    if "VERDICT: PASS" not in full_log:
        failures.append("full.log does not report VERDICT: PASS")

    smoke_log = (smoke / "smoke.log").read_text(encoding="utf-8")
    if "SMOKE: PASS" not in smoke_log:
        failures.append("smoke.log does not report SMOKE: PASS")
    smoke_pass = len(re.findall(r"test_vs_\d+_\w+ passed", smoke_log))
    print(f"smoke: 40-test PASS lines={smoke_pass}")
    if smoke_pass != 40:
        failures.append(f"smoke log shows {smoke_pass} passed tests, expected 40")

    assertions = (full / "assertions.log").read_text(encoding="utf-8")
    match = re.search(r"failures:\s*(\d+)", assertions)
    print(f"assertions.log failures={match.group(1) if match else 'missing'}")
    if not match or int(match.group(1)) != 0:
        failures.append("assertion failures are not zero")

    missing_vs = []
    for index in range(1, 46):
        vs = f"VS-{index:03d}"
        if not (full / f"{vs}.log").exists():
            missing_vs.append(vs)
    print(f"per-VS logs: {45 - len(missing_vs)}/45 present")
    if missing_vs:
        failures.append("missing per-VS logs: " + ", ".join(missing_vs))

    print(f"failures: {len(failures)}")
    for item in failures:
        print(f"FAIL: {item}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
