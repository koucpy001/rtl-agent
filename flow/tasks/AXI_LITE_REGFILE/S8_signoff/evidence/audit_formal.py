#!/usr/bin/env python3
"""Audit S8 formal rerun logs and the per-FP evidence against the S4 plan."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent
PLAN = TASK / "S4_vplan" / "formal.yaml"
FORMAL = HERE / "formal"


def main() -> int:
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    props = plan["properties"]
    summary = (FORMAL / "formal_summary.log").read_text(encoding="utf-8")
    rows = {}
    for line in summary.splitlines():
        match = re.match(r"^(FP-\d{3})\s+(\w+)\s+(\d+)\s+(\w+)\s+([\d.]+)", line)
        if match:
            rows[match.group(1)] = {
                "mode": match.group(2),
                "depth": int(match.group(3)),
                "status": match.group(4),
                "seconds": float(match.group(5)),
            }
    failures = []
    print("id      mode   depth  result  seconds  log")
    for prop in props:
        fp = prop["id"]
        log = FORMAL / f"{fp}.log"
        log_ok = log.exists() and "DONE (PASS" in log.read_text(encoding="utf-8", errors="replace")
        got = rows.get(fp)
        ok = bool(got) and got["status"] == "PASS" and log_ok
        if not ok:
            failures.append(f"{fp}: summary={got}, log_ok={log_ok}")
        if got and (got["mode"] != prop["mode"] or got["depth"] != int(prop["depth"])):
            failures.append(f"{fp}: mode/depth {got['mode']}/{got['depth']} != plan {prop['mode']}/{prop['depth']}")
        if got and got["seconds"] > 120:
            failures.append(f"{fp}: exceeded 120 s ({got['seconds']} s)")
        print(f"{fp}  {got['mode'] if got else '?':6s} {got['depth'] if got else 0:5d}  "
              f"{'PASS' if ok else 'FAIL':6s} {got['seconds'] if got else 0:7.2f}  {log.name}")
    total_match = re.search(r"TOTAL: (\d+) runs, (\d+) PASS, (\d+) FAIL, (\d+) TIMEOUT, (\d+) ERROR; wall ([\d.]+)s", summary)
    verdict = "VERDICT: PASS" in summary
    if not total_match:
        failures.append("formal summary lacks TOTAL line")
    else:
        runs, passed, failed, timeouts, errors, wall = total_match.groups()
        print(f"\nTOTAL: {runs} runs, {passed} PASS, {failed} FAIL, {timeouts} TIMEOUT, {errors} ERROR; wall {wall}s")
        if (int(runs), int(passed), int(failed), int(timeouts), int(errors)) != (30, 30, 0, 0, 0):
            failures.append("formal counts are not 30/30 PASS with 0 fail/timeout/error")
        if float(wall) > 3600:
            failures.append("formal tier exceeded 60 min")
    if not verdict:
        failures.append("formal summary VERDICT is not PASS")
    print(f"failures: {len(failures)}")
    for item in failures:
        print(f"FAIL: {item}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
