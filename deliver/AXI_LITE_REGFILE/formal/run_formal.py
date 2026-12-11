#!/usr/bin/env python3
"""Run the AXI_LITE_REGFILE formal properties with a per-proof 120 s timeout.

Usage (from S6_tb/formal):
  python3 run_formal.py --pilot
  python3 run_formal.py --all
  python3 run_formal.py --only FP-001,FP-004

Each run writes FP-xxx.log (the sby console) and keeps the sby work directory so
a failure/trace is preserved.  formal_summary.log is an aggregate index; the
per-FP logs are the authoritative evidence.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

from gen_sby import CONFIGS

PILOT = ["FP-001", "FP-004", "FP-005", "FP-006", "FP-011", "FP-012", "FP-013", "FP-023"]
TIMEOUT_S = 120
BUDGET_S = 60 * 60


def version(cmd: list[str]) -> str:
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        text = (out.stdout or out.stderr).strip().splitlines()
        return text[0] if text else "unknown"
    except Exception as exc:  # noqa: BLE001
        return f"unavailable: {exc}"


def main() -> int:
    parser = argparse.ArgumentParser()
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pilot", action="store_true")
    group.add_argument("--all", action="store_true")
    group.add_argument("--only", type=str, default="")
    args = parser.parse_args()

    if args.pilot:
        selected = PILOT
    elif args.all:
        selected = list(CONFIGS)
    else:
        selected = [item.strip() for item in args.only.split(",") if item.strip()]
    unknown = [fp for fp in selected if fp not in CONFIGS]
    if unknown:
        print(f"unknown FP id(s): {unknown}", file=sys.stderr)
        return 2

    here = Path(__file__).resolve().parent
    rows = []
    total_start = time.time()
    for fp in selected:
        mode, depth = CONFIGS[fp]
        log_path = here / f"{fp}.log"
        start = time.time()
        status = "FAIL"
        note = ""
        print(f"[run] {fp} mode={mode} depth={depth} -> {log_path.name}", flush=True)
        try:
            with log_path.open("w", encoding="utf-8") as log:
                proc = subprocess.run(
                    ["sby", "-f", f"{fp}.sby"],
                    cwd=here,
                    stdout=log,
                    stderr=subprocess.STDOUT,
                    timeout=TIMEOUT_S,
                )
            elapsed = time.time() - start
            text = log_path.read_text(encoding="utf-8", errors="replace")
            if proc.returncode == 0 and "DONE (PASS" in text:
                status = "PASS"
            elif "DONE (FAIL" in text:
                status = "FAIL"
            elif "DONE (ERROR" in text:
                status = "ERROR"
            elif "DONE (UNKNOWN" in text:
                status = "UNKNOWN"
            else:
                status = "FAIL"
                note = f"rc={proc.returncode}, no terminal status"
        except subprocess.TimeoutExpired:
            elapsed = time.time() - start
            status = "TIMEOUT"
            note = f">{TIMEOUT_S}s; see partial {log_path.name}"
        except Exception as exc:  # noqa: BLE001
            elapsed = time.time() - start
            status = "ERROR"
            note = str(exc)
        rows.append((fp, mode, depth, status, elapsed, note))
        print(f"[{status}] {fp} ({elapsed:.1f}s) {note}", flush=True)
        if time.time() - total_start > BUDGET_S:
            print("formal tier budget exceeded; stop", file=sys.stderr)
            break

    total = time.time() - total_start
    lines = [
        "# AXI_LITE_REGFILE formal summary (aggregate index)",
        "# Per-FP logs are authoritative; this file is only an index.",
        f"# sby: {version(['sby', '--version'])}",
        f"# yosys: {version(['yosys', '-V'])}",
        f"# timeout per proof: {TIMEOUT_S}s; formal tier budget: {BUDGET_S}s",
        f"# total wall time: {total:.1f}s",
        "",
        "id       mode    depth  status   seconds",
    ]
    for fp, mode, depth, status, elapsed, note in rows:
        lines.append(
            f"{fp:8s} {mode:7s} {depth:5d}  {status:7s} {elapsed:7.2f}"
            + (f"  {note}" if note else "")
        )
    passed = sum(1 for row in rows if row[3] == "PASS")
    failed = sum(1 for row in rows if row[3] == "FAIL")
    timeouts = sum(1 for row in rows if row[3] == "TIMEOUT")
    errors = sum(1 for row in rows if row[3] in ("ERROR", "UNKNOWN"))
    lines.append("")
    lines.append(
        f"TOTAL: {len(rows)} runs, {passed} PASS, {failed} FAIL, "
        f"{timeouts} TIMEOUT, {errors} ERROR; wall {total:.1f}s"
    )
    lines.append("VERDICT: " + ("PASS" if passed == len(rows) else "FAIL"))
    summary = here / "formal_summary.log"
    summary.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-3:]))
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
