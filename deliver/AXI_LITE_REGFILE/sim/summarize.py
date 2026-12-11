#!/usr/bin/env python3
"""Generate per-VS evidence logs, assertion summary, and regression counts.

The authoritative per-scenario evidence for the S4 vplan is
``results/VS-xxx.log``.  This script derives those logs from the real cocotb
results.xml of one smoke run; it never invents a result.  The aggregate
``smoke_summary.log`` is only an index.
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Dict, List, Optional

S6_DIR = Path(__file__).resolve().parent.parent
CHECKER = S6_DIR / "tb" / "axi_lite_regfile_checker.sv"


def parse_results(path: Path) -> List[dict]:
    tree = ET.parse(path)
    root = tree.getroot()
    cases: List[dict] = []
    for suite in root.iter("testsuite"):
        for case in suite.iter("testcase"):
            props = {p.get("name"): p.get("value") for p in case.iter("property")}
            failure = case.find("failure")
            skipped = case.find("skipped")
            error = case.find("error")
            cases.append(
                {
                    "name": case.get("name", ""),
                    "classname": case.get("classname", ""),
                    "time": case.get("time", "0"),
                    "status": (
                        "FAIL"
                        if failure is not None or error is not None
                        else "SKIP"
                        if skipped is not None
                        else "PASS"
                    ),
                    "message": (
                        (failure.get("message") if failure is not None else None)
                        or (error.get("message") if error is not None else None)
                        or (skipped.get("message") if skipped is not None else "")
                    ),
                    "properties": props,
                }
            )
    return cases


def vs_id(name: str) -> Optional[str]:
    match = re.match(r"test_vs_(\d{3})", name)
    return f"VS-{match.group(1)}" if match else None


def count_assertions() -> Dict[str, int]:
    text = CHECKER.read_text(encoding="utf-8")
    statements = len(re.findall(r"assert\s+property", text))
    # g_irq_bits: 3 source properties x 4 bits; g_arm_bits: 4 x 4.
    extra = 0
    if "g_irq_bits" in text:
        extra += 3 * 3
    if "g_arm_bits" in text:
        extra += 4 * 3
    return {"statements": statements, "elaborated": statements + extra}


def write_counts(path: Path, cases: List[dict], seed: str) -> None:
    passed = sum(1 for c in cases if c["status"] == "PASS")
    failed = sum(1 for c in cases if c["status"] == "FAIL")
    skipped = sum(1 for c in cases if c["status"] == "SKIP")
    timeouts = 0
    for case in cases:
        message = (case.get("message") or "").lower()
        if "timeout" in message or "timed out" in message:
            timeouts += 1
    path.write_text(
        "\n".join(
            [
                "# AXI_LITE_REGFILE smoke regression counts",
                "tier: smoke",
                f"seed: {seed}",
                f"tests: {len(cases)}",
                f"passed: {passed}",
                f"failed: {failed}",
                f"timeouts: {timeouts}",
                f"skipped: {skipped}",
                "waived: 0",
                "verdict: " + ("PASS" if failed == 0 else "FAIL"),
                "",
            ]
        ),
        encoding="utf-8",
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--results", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    parser.add_argument("--dir", required=True, type=Path)
    args = parser.parse_args()

    cases = parse_results(args.results)
    args.dir.mkdir(parents=True, exist_ok=True)
    results_dir = args.results.parent

    seed = "unknown"
    for case in cases:
        props = case.get("properties", {})
        if props.get("random_seed"):
            seed = props["random_seed"]
            break

    lines = [
        "# AXI_LITE_REGFILE smoke summary (aggregate index)",
        f"# results.xml: {args.results}",
        f"# simulation log: {args.log}",
        f"# seed: {seed}",
        "# Per-VS logs in this directory are the authoritative per-scenario evidence.",
        "",
    ]

    failed_names = []
    for case in cases:
        vid = vs_id(case["name"])
        label = vid if vid else case["name"]
        if vid:
            per_item = [
                f"AXI_LITE_REGFILE S6 scenario {vid}",
                f"test: {case['name']}",
                f"status: {case['status']}",
                f"seed: {seed}",
                f"sim_time_s: {case['time']}",
                f"classname: {case['classname']}",
            ]
            if case["message"]:
                per_item.append(f"message: {case['message']}")
            per_item.append(f"simulation_log: {args.log}")
            per_item.append(
                "reproduce: make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim "
                f"run SEED={seed} TEST={case['name']}"
            )
            (results_dir / f"{vid}.log").write_text(
                "\n".join(per_item) + "\n", encoding="utf-8"
            )
        status = case["status"]
        line = f"{status:4s} {label:12s} {case['name']} ({case['time']}s)"
        if case["message"]:
            line += f" :: {case['message']}"
        lines.append(line)
        if status == "FAIL":
            failed_names.append(case["name"])

    counts = count_assertions()
    assertions_lines = [
        "# AXI_LITE_REGFILE assertion summary",
        f"# checker: {CHECKER}",
        f"assertion_statements: {counts['statements']}",
        f"elaborated_checks: {counts['elaborated']} "
        "(generate blocks expand per IRQ bit)",
        f"failures: {len(failed_names)}",
        "reset_policy: protocol properties use disable iff (!rst_n); reset properties "
        "keep the reset cycle enabled with !rst_n/$rose(aresetn) in the antecedent",
    ]
    log_text = args.log.read_text(encoding="utf-8", errors="replace")
    assertion_errors = [
        ln
        for ln in log_text.splitlines()
        if "Assertion failed" in ln or "assertion failed" in ln or "%Error" in ln
    ]
    if assertion_errors:
        assertions_lines.append("assertion_error_lines:")
        assertions_lines.extend(f"  {ln}" for ln in assertion_errors[:40])
    (results_dir / "assertions.log").write_text(
        "\n".join(assertions_lines) + "\n", encoding="utf-8"
    )

    passed = sum(1 for c in cases if c["status"] == "PASS")
    lines.append("")
    lines.append(f"TOTAL: {len(cases)} tests, {passed} passed, {len(failed_names)} failed")
    lines.append(f"assertions: {counts['elaborated']} elaborated checks, {len(failed_names)} failures")
    lines.append(
        "coverage: "
        + (
            "collected (coverage_summary.log present)"
            if (results_dir / "coverage_summary.log").exists()
            else "MISSING"
        )
    )
    summary_path = results_dir / "smoke_summary.log"
    summary_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-3:]))
    write_counts(results_dir / "regression_counts.yaml", cases, seed)

    if failed_names:
        print(f"FAILED tests: {' '.join(failed_names)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
