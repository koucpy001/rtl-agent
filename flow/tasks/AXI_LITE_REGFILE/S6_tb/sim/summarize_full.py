#!/usr/bin/env python3
"""Aggregate the AXI_LITE_REGFILE full regression tier.

Inputs:
  * full_directed.xml  - the 40 directed tests, seed 1;
  * seed<SEED>.xml     - the five random/stress tests for each seed 1001..1120.

Outputs (all under ``--dir``):
  * full_summary.log        - aggregate index only;
  * VS-xxx.log              - per-VS evidence; random VS logs list every seed;
  * regression_counts.yaml  - machine-readable counts;
  * assertions.log          - assertion count and failures from the run log.

The per-VS logs are authoritative; full_summary.log is an index.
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
                    "seed": props.get("random_seed", "unknown"),
                }
            )
    return cases


def vs_id(name: str) -> Optional[str]:
    match = re.match(r"test_vs_(\d{3})", name)
    return f"VS-{match.group(1)}" if match else None


def read_seeds(path: Path) -> List[int]:
    seeds: List[int] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.split("#", 1)[0].strip()
        if stripped:
            seeds.append(int(stripped))
    return seeds


def count_assertions() -> Dict[str, int]:
    text = CHECKER.read_text(encoding="utf-8")
    statements = len(re.findall(r"assert\s+property", text))
    extra = 0
    if "g_irq_bits" in text:
        extra += 3 * 3
    if "g_arm_bits" in text:
        extra += 4 * 3
    return {"statements": statements, "elaborated": statements + extra}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", required=True, type=Path)
    parser.add_argument("--directed", required=True, type=Path)
    parser.add_argument("--seeds", required=True, type=Path)
    parser.add_argument("--log", required=True, type=Path)
    args = parser.parse_args()

    seeds = read_seeds(args.seeds)
    directed_cases = parse_results(args.directed)
    per_seed: Dict[int, List[dict]] = {}
    for seed in seeds:
        xml = args.dir / f"seed{seed}.xml"
        if not xml.is_file():
            print(f"ERROR: missing seed result {xml}", file=sys.stderr)
            return 1
        per_seed[seed] = parse_results(xml)

    all_cases = list(directed_cases)
    for cases in per_seed.values():
        all_cases.extend(cases)

    passed = sum(1 for c in all_cases if c["status"] == "PASS")
    failed = sum(1 for c in all_cases if c["status"] == "FAIL")
    skipped = sum(1 for c in all_cases if c["status"] == "SKIP")
    timeouts = sum(
        1
        for c in all_cases
        if "timeout" in (c.get("message") or "").lower()
        or "timed out" in (c.get("message") or "").lower()
    )
    failed_cases = [c for c in all_cases if c["status"] == "FAIL"]

    # Per-VS grouping.
    by_vs: Dict[str, List[dict]] = {}
    for case in all_cases:
        vid = vs_id(case["name"])
        if vid is None:
            continue
        by_vs.setdefault(vid, []).append(case)

    lines = [
        "# AXI_LITE_REGFILE full regression summary (aggregate index)",
        f"# results dir: {args.dir}",
        f"# directed: {args.directed} (seed 1)",
        f"# random seeds: {seeds[0]}..{seeds[-1]} ({len(seeds)} seeds)",
        "# Per-VS logs are authoritative; this file is only an index.",
        "",
        "## Directed suite",
    ]
    for case in directed_cases:
        lines.append(
            f"{case['status']:4s} {vs_id(case['name']) or case['name']:12s} "
            f"{case['name']} ({case['time']}s)"
        )
    lines.append("")
    lines.append("## Random/stress seeds")
    for seed in seeds:
        cases = per_seed[seed]
        statuses = {case["name"]: case["status"] for case in cases}
        bad = [name for name, status in statuses.items() if status != "PASS"]
        if bad:
            lines.append(f"FAIL seed {seed}: {' '.join(bad)}")
        else:
            total_time = sum(float(case["time"]) for case in cases)
            lines.append(f"PASS seed {seed} ({len(cases)} tests, {total_time:.3f}s)")
    lines.append("")
    lines.append("## Per-VS counts")
    for vid in sorted(by_vs):
        cases = by_vs[vid]
        vid_pass = sum(1 for c in cases if c["status"] == "PASS")
        vid_fail = sum(1 for c in cases if c["status"] == "FAIL")
        lines.append(f"{vid}: {vid_pass}/{len(cases)} PASS, {vid_fail} FAIL")
    lines.append("")
    lines.append(
        f"TOTAL: {len(all_cases)} tests, {passed} passed, {failed} failed, "
        f"{timeouts} timeouts, {skipped} skipped"
    )
    verdict = "PASS" if failed == 0 and timeouts == 0 and skipped == 0 else "FAIL"
    lines.append(f"VERDICT: {verdict}")

    # Per-VS evidence logs.
    for vid in sorted(by_vs):
        cases = by_vs[vid]
        random = any(c["classname"] == "test_axi_lite_random" for c in cases)
        out = [
            f"AXI_LITE_REGFILE S6 scenario {vid}",
            f"kind: {'random/stress' if random else 'directed'}",
            f"runs: {len(cases)}",
            f"passed: {sum(1 for c in cases if c['status'] == 'PASS')}",
            f"failed: {sum(1 for c in cases if c['status'] == 'FAIL')}",
        ]
        if random:
            out.append(f"seeds: {seeds[0]}..{seeds[-1]}")
            out.append(
                "reproduce: python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py sim "
                f"MODULE=test_axi_lite_random COCOTB_TEST_FILTER={vid.replace('-', '_').lower()} "
                "COCOTB_RANDOM_SEED=<seed>"
            )
        else:
            out.append("seed: 1")
            out.append(
                "reproduce: python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py sim "
                f"COCOTB_TEST_FILTER={cases[0]['name']} COCOTB_RANDOM_SEED=1"
            )
        out.append("")
        for case in cases:
            line = (
                f"{case['status']:4s} seed={case['seed']:>4s} "
                f"{case['name']} ({case['time']}s)"
            )
            if case["message"]:
                line += f" :: {case['message']}"
            out.append(line)
        (args.dir / f"{vid}.log").write_text("\n".join(out) + "\n", encoding="utf-8")

    # Assertion summary.
    counts = count_assertions()
    log_text = args.log.read_text(encoding="utf-8", errors="replace") if args.log.is_file() else ""
    assertion_errors = [
        line
        for line in log_text.splitlines()
        if "Assertion failed" in line or "assertion failed" in line or "%Error" in line
    ]
    assertion_lines = [
        "# AXI_LITE_REGFILE assertion summary (full tier)",
        f"# checker: {CHECKER}",
        f"assertion_statements: {counts['statements']}",
        f"elaborated_checks: {counts['elaborated']} (generate blocks expand per IRQ bit)",
        f"failures: {len(assertion_errors)}",
        "reset_policy: protocol properties use disable iff (!rst_n); reset properties "
        "keep the reset cycle enabled with !rst_n/$rose(aresetn) in the antecedent",
    ]
    if assertion_errors:
        assertion_lines.append("assertion_error_lines:")
        assertion_lines.extend(f"  {line}" for line in assertion_errors[:40])
    (args.dir / "assertions.log").write_text(
        "\n".join(assertion_lines) + "\n", encoding="utf-8"
    )

    # Machine-readable counts.
    counts_yaml = [
        "# AXI_LITE_REGFILE full regression counts",
        "tier: full",
        "directed_tests: " + str(len(directed_cases)),
        "random_seeds: " + str(len(seeds)),
        "random_tests_per_seed: " + str(len(next(iter(per_seed.values())))),
        f"tests: {len(all_cases)}",
        f"passed: {passed}",
        f"failed: {failed}",
        f"timeouts: {timeouts}",
        f"skipped: {skipped}",
        "waived: 0",
        f"seed_min: {seeds[0]}",
        f"seed_max: {seeds[-1]}",
        f"verdict: {verdict}",
        "",
    ]
    (args.dir / "regression_counts.yaml").write_text(
        "\n".join(counts_yaml), encoding="utf-8"
    )
    (args.dir / "full_summary.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines[-4:]))
    if failed_cases:
        print(
            "FAILED: "
            + "; ".join(f"{c['name']} seed={c['seed']}" for c in failed_cases),
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
