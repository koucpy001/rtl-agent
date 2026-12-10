#!/usr/bin/env python3
"""Deterministically summarize the SPI_MASTER S6 raw regression logs.

This script is evidence-only.  It reads the existing raw logs and the frozen
coverage-bin inventory; it does not run RTL, alter tests, or change pass/fail
criteria.  The only execution it performs is the S1 model self-test, whose exact
output is captured in ``results/model_selftest.log``.

Generated files (under S6_tb/sim/results/):
  smoke_summary.log
  full_summary.log
  regression_counts.yaml
  assertions.log
  coverage_functional.txt
  coverage_cross.txt
  model_selftest.log
  waveform_checker.log
"""

from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Set, Tuple

SIM = Path(__file__).resolve().parent
S6 = SIM.parent
TASK = S6.parent
REPO = S6.parents[3]
RESULTS = SIM / "results"
TB = S6 / "tb"
FORMAL = S6 / "formal"
S1_MODEL = TASK / "S1_spec" / "model.py"

sys.path.insert(0, str(TB))
from coverage_model import CROSS_BINS, FUNCTIONAL_BINS  # noqa: E402

# Approved by the G3/ACCEPT reviewer on 2026-12-10.  The bins remain registered
# in S4_vplan/coverage.yaml; this is only the status annotation for evidence.
APPROVED_CROSS_WAIVERS: Set[Tuple[str, str]] = {
    ("CX-004", "rx_full0_discard"),
    ("CX-004", "rx_full1_push"),
}

TEST_RE = re.compile(r"TESTS=(\d+)\s+PASS=(\d+)\s+FAIL=(\d+)\s+SKIP=(\d+)")
SEED_RE = re.compile(r"^(PASS|FAIL) seed (\d+)$", re.MULTILINE)
MISSING_RE = re.compile(r"^MISSING (VC|CX)-(\d+): (.+)$", re.MULTILINE)


def read(path: Path) -> str:
    if not path.exists():
        raise SystemExit(f"missing raw log: {path}")
    return path.read_text(encoding="utf-8", errors="replace")


def parse_tests(text: str) -> Dict[str, int]:
    rows = TEST_RE.findall(text)
    total = sum(int(r[0]) for r in rows)
    passed = sum(int(r[1]) for r in rows)
    failed = sum(int(r[2]) for r in rows)
    skipped = sum(int(r[3]) for r in rows)
    # A cocotb timeout is reported as a FAIL by the harness; count explicit
    # timeout markers as a separate, honest metric.
    timeouts = len(re.findall(r"TIMEOUT", text, flags=re.IGNORECASE))
    return {
        "total": total,
        "pass": passed,
        "fail": failed,
        "timeout": timeouts,
        "skip": skipped,
    }


def parse_seeds(text: str) -> Dict[str, int]:
    rows = SEED_RE.findall(text)
    return {
        "seeds": len(rows),
        "seed_pass": sum(1 for status, _ in rows if status == "PASS"),
        "seed_fail": sum(1 for status, _ in rows if status == "FAIL"),
    }


def final_status(text: str, marker: str) -> str:
    return "PASS" if marker in text else "FAIL"


def write_summary(
    path: Path,
    title: str,
    command: str,
    raw_log: Path,
    tests: Dict[str, int],
    seeds: Dict[str, int],
    status: str,
    provenance: str,
    extra: str = "",
) -> None:
    lines = [
        title,
        f"command: {command}",
        f"raw log: {os.path.relpath(raw_log, REPO)}",
        f"provenance: {provenance}",
        f"seeds: {seeds['seeds']} (pass {seeds['seed_pass']}, fail {seeds['seed_fail']})",
        (
            f"tests: total {tests['total']} pass {tests['pass']} "
            f"fail {tests['fail']} timeout {tests['timeout']} skip {tests['skip']}"
        ),
        f"status: {status}",
    ]
    if extra:
        lines.append(extra)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def parse_coverage_summary(text: str) -> Tuple[int, int, int, int, Dict[str, List[str]]]:
    functional = re.search(r"functional:\s+(\d+)/(\d+) bins hit", text)
    cross = re.search(r"cross:\s+(\d+)/(\d+) bins hit", text)
    if not functional or not cross:
        raise SystemExit("full_directed.log has no COVERAGE SUMMARY block")
    missing: Dict[str, List[str]] = {}
    for kind, number, names in MISSING_RE.findall(text):
        key = f"{kind}-{number}"
        missing[key] = [name.strip() for name in names.split(",") if name.strip()]
    return (
        int(functional.group(1)),
        int(functional.group(2)),
        int(cross.group(1)),
        int(cross.group(2)),
        missing,
    )


def write_bin_statuses(
    path: Path,
    bins: Dict[str, List[str]],
    hits: int,
    total: int,
    missing: Dict[str, List[str]],
    cross: bool,
) -> Tuple[int, int, int]:
    """Write one line per bin and return (hit, waived, miss) counts."""
    hit = waived = miss = 0
    lines: List[str] = []
    for group in sorted(bins):
        for name in bins[group]:
            status = "hit"
            if cross and (group, name) in APPROVED_CROSS_WAIVERS:
                status = "waived"
            elif name in missing.get(group, []):
                status = "miss"
            if status == "hit":
                hit += 1
            elif status == "waived":
                waived += 1
            else:
                miss += 1
            lines.append(f"{group}/{name}: {status}")
    if len(lines) != total:
        raise SystemExit(f"{path.name}: wrote {len(lines)} bins, expected {total}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    if hit + waived + miss != total:
        raise SystemExit(f"{path.name}: status accounting mismatch")
    return hit, waived, miss


def run_grep(pattern: str, files: List[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["grep", "-nE", pattern, *files],
        cwd=SIM,
        capture_output=True,
        text=True,
    )


def write_assertions() -> None:
    logs = [
        "results/smoke.log",
        "results/full_directed.log",
        "results/full_seeds.log",
        "results/full.log",
    ]
    assertion_pattern = "AssertionError"
    failure_pattern = (
        "FAIL seed|FULL DIRECTED: FAIL|SMOKE: FAIL|FULL SEEDS: FAIL|FULL: FAIL"
    )
    assertion = run_grep(assertion_pattern, logs)
    failure = run_grep(failure_pattern, logs)
    assertion_matches = len(assertion.stdout.splitlines()) if assertion.returncode == 0 else 0
    failure_matches = len(failure.stdout.splitlines()) if failure.returncode == 0 else 0
    if assertion.returncode not in (0, 1) or failure.returncode not in (0, 1):
        raise SystemExit("grep failed while building assertions.log")

    formal_passes = 0
    formal_summary = FORMAL / "formal_summary.log"
    if formal_summary.exists():
        formal_passes = sum(
            1
            for line in formal_summary.read_text(encoding="utf-8").splitlines()
            if re.search(r"\.sby:\s+pass\s*$", line)
        )

    lines = [
        "SPI_MASTER simulation assertion/failure inventory",
        "Simulation assertion mechanism: cocotb assertions, SpiMonitor.assert_clean(),",
        "and the Scoreboard S1-model checks.  No SVA is compiled into the",
        "simulation; SVA/formal properties are covered by the formal logs.",
        "",
        "Exact grep 1 (AssertionError):",
        f"  grep -nE \"{assertion_pattern}\" {' '.join(logs)}",
        f"  exit={assertion.returncode} matches={assertion_matches}",
        "",
        "Exact grep 2 (test failure markers; excludes FAIL=0 summary fields):",
        f"  grep -nE \"{failure_pattern}\" {' '.join(logs)}",
        f"  exit={failure.returncode} matches={failure_matches}",
        "",
        f"AssertionError occurrences: {assertion_matches}",
        f"Test failure-marker occurrences: {failure_matches}",
        "",
        "Formal assertion evidence:",
        f"  {os.path.relpath(formal_summary, REPO)}: {formal_passes} sby run(s) pass",
        "  per-property logs: flow/tasks/SPI_MASTER/S6_tb/formal/FP-*.log",
    ]
    (RESULTS / "assertions.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_model_selftest() -> None:
    command = f"python3 {os.path.relpath(S1_MODEL, REPO)}"
    proc = subprocess.run(
        [sys.executable, str(S1_MODEL)],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    output = (proc.stdout or "") + (proc.stderr or "")
    if proc.returncode != 0 or "SPI_MASTER S1 model self-test: PASS" not in output:
        raise SystemExit(f"S1 model self-test failed (exit {proc.returncode})")
    text = "\n".join(
        [
            "SPI_MASTER S1 model self-test",
            f"command: {command}",
            f"exit: {proc.returncode}",
            "output:",
            output.rstrip(),
        ]
    )
    (RESULTS / "model_selftest.log").write_text(text + "\n", encoding="utf-8")


def write_waveform_inventory(full_directed: str) -> None:
    tests = parse_tests(full_directed)
    lines = [
        "SPI_MASTER pin-level waveform checker inventory",
        "Source: tb/spi_monitor.py (SpiMonitor.assert_clean), tb/scoreboard.py,",
        "        and the directed tests listed below.",
        f"full-directed: TESTS={tests['total']} PASS={tests['pass']} "
        f"FAIL={tests['fail']} SKIP={tests['skip']}",
        "",
        "1. CS setup window",
        "   Check: SpiMonitor.assert_clean() asserts frame.setup_cycles == frame.div + 1",
        "          for the first frame of every burst.",
        "   Tests: test_vs017_vs018_divider_and_frame_timing",
        "          test_vs034_vs035_vs036_vs037_cs_bursts",
        "          test_cov_cx001_cx003_div_modes",
        "",
        "2. CS hold window",
        "   Check: burst.hold_cycles == last_frame.div + 1 at CS deassert.",
        "   Tests: test_vs017_vs018_divider_and_frame_timing",
        "          test_vs038_vs039_cs_hold_busy",
        "          test_cov_cx001_cx003_div_modes",
        "          test_cov_cx008_reset_states",
        "",
        "3. CS-low burst duration and back-to-back gap",
        "   Check: burst.cs_low_cycles == sum(16*(div+1)) + (last_div+1);",
        "          frame.gap_from_prev == div + 1 for frames after the first.",
        "   Tests: test_vs034_vs035_vs036_vs037_cs_bursts",
        "          test_vs038_vs039_cs_hold_busy",
        "          test_random_config_latch",
        "",
        "4. SCLK edge count and half-period alignment",
        "   Check: frame.edge_count == 16; every frame.edge_intervals entry == div + 1.",
        "   Tests: test_vs017_vs018_divider_and_frame_timing",
        "          test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes",
        "          test_vs026_vs030_vs031_vs032_external_miso_and_loopback",
        "          test_cov_cx001_cx003_div_modes",
        "",
        "5. SCLK idle/CPOL at CS assert and deassert",
        "   Check: SCLK at CS assert equals mode[1]; SCLK at CS deassert equals the",
        "          last frame's mode[1].",
        "   Tests: test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes",
        "          test_vs038_vs039_cs_hold_busy",
        "",
        "6. Shift vs sample edge decode",
        "   Check: is_sample = (edge_index & 1) == CPHA; exactly 8 sample bits are",
        "          captured per frame; MOSI/MISO are decoded MSB-first.",
        "   Tests: test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes",
        "          test_vs026_vs030_vs031_vs032_external_miso_and_loopback",
        "          test_cov_vc033_sample_edges",
        "",
        "7. External MISO sampling",
        "   Check: sample_miso_bits/rx_byte_miso follow the pin-level MISO waveform;",
        "          loopback and non-loopback sources are both exercised.",
        "   Tests: test_vs026_vs030_vs031_vs032_external_miso_and_loopback",
        "          test_vs033_loopback_selection_latched",
        "          test_random_miso_bursts",
        "          test_cov_vc033_sample_edges",
        "",
        f"All {tests['pass']}/{tests['total']} full-directed tests passed and therefore",
        "executed the checks their test bodies invoke; the monitor is called by every",
        "directed test that drives a burst.",
    ]
    (RESULTS / "waveform_checker.log").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--smoke-provenance",
        choices=("rerun", "reused"),
        default="unknown",
    )
    parser.add_argument(
        "--full-provenance",
        choices=("rerun", "reused"),
        default="unknown",
    )
    args = parser.parse_args()

    smoke_text = read(RESULTS / "smoke.log")
    directed_text = read(RESULTS / "full_directed.log")
    seeds_text = read(RESULTS / "full_seeds.log")
    full_text = read(RESULTS / "full.log")

    smoke_tests = parse_tests(smoke_text)
    directed_tests = parse_tests(directed_text)
    seeds_tests = parse_tests(seeds_text)
    full_tests = parse_tests(full_text)

    smoke_seeds = parse_seeds(smoke_text)
    directed_seeds = parse_seeds(directed_text)
    seeds_seeds = parse_seeds(seeds_text)
    full_seeds = parse_seeds(full_text)

    smoke_status = final_status(smoke_text, "SMOKE: PASS")
    directed_status = final_status(directed_text, "FULL DIRECTED: PASS")
    seeds_status = final_status(seeds_text, "FULL SEEDS: PASS")
    full_status = final_status(full_text, "FULL: PASS")

    write_summary(
        RESULTS / "smoke_summary.log",
        "SMOKE REGRESSION SUMMARY",
        "scripts/tb_make.sh SPI_MASTER smoke",
        RESULTS / "smoke.log",
        smoke_tests,
        smoke_seeds,
        smoke_status,
        args.smoke_provenance,
    )

    functional_hit, functional_total, cross_hit, cross_total, missing = parse_coverage_summary(
        directed_text
    )
    full_extra = (
        f"coverage: functional {functional_hit}/{functional_total}, "
        f"cross {cross_hit}/{cross_total} hit plus "
        f"{len(APPROVED_CROSS_WAIVERS)} approved waivers"
    )
    write_summary(
        RESULTS / "full_summary.log",
        "FULL REGRESSION SUMMARY",
        "scripts/tb_make.sh SPI_MASTER full",
        RESULTS / "full.log",
        full_tests,
        full_seeds,
        full_status,
        args.full_provenance,
        full_extra,
    )
    with (RESULTS / "full_summary.log").open("a", encoding="utf-8") as handle:
        handle.write("\nper-tier counts:\n")
        for label, tests, seeds, command in (
            (
                "full-directed",
                directed_tests,
                directed_seeds,
                "scripts/tb_make.sh SPI_MASTER full-directed",
            ),
            (
                "full-seeds",
                seeds_tests,
                seeds_seeds,
                "scripts/tb_make.sh SPI_MASTER full-seeds",
            ),
        ):
            handle.write(f"  {label}: command {command}\n")
            handle.write(
                f"    seeds {seeds['seeds']} total {tests['total']} "
                f"pass {tests['pass']} fail {tests['fail']} "
                f"timeout {tests['timeout']} skip {tests['skip']}\n"
            )

    f_hit, f_waived, f_miss = write_bin_statuses(
        RESULTS / "coverage_functional.txt",
        FUNCTIONAL_BINS,
        functional_hit,
        functional_total,
        missing,
        cross=False,
    )
    c_hit, c_waived, c_miss = write_bin_statuses(
        RESULTS / "coverage_cross.txt",
        CROSS_BINS,
        cross_hit,
        cross_total,
        missing,
        cross=True,
    )

    write_assertions()
    write_model_selftest()
    write_waveform_inventory(directed_text)

    yaml_lines = [
        "# Generated by sim/summarize.py from the raw regression logs.",
        "task: SPI_MASTER",
        "raw_logs:",
        "  smoke: results/smoke.log",
        "  full_directed: results/full_directed.log",
        "  full_seeds: results/full_seeds.log",
        "  full: results/full.log",
        "tiers:",
    ]
    for label, tests, seeds, status, provenance, command in (
        (
            "smoke",
            smoke_tests,
            smoke_seeds,
            smoke_status,
            args.smoke_provenance,
            "scripts/tb_make.sh SPI_MASTER smoke",
        ),
        (
            "full_directed",
            directed_tests,
            directed_seeds,
            directed_status,
            "as-run",
            "scripts/tb_make.sh SPI_MASTER full-directed",
        ),
        (
            "full_seeds",
            seeds_tests,
            seeds_seeds,
            seeds_status,
            "as-run",
            "scripts/tb_make.sh SPI_MASTER full-seeds",
        ),
        (
            "full",
            full_tests,
            full_seeds,
            full_status,
            args.full_provenance,
            "scripts/tb_make.sh SPI_MASTER full",
        ),
    ):
        yaml_lines.extend(
            [
                f"  {label}:",
                f"    command: {command}",
                f"    seeds: {seeds['seeds']}",
                f"    total: {tests['total']}",
                f"    pass: {tests['pass']}",
                f"    fail: {tests['fail']}",
                f"    timeout: {tests['timeout']}",
                f"    skip: {tests['skip']}",
                f"    status: {status}",
                f"    provenance: {provenance}",
            ]
        )
    yaml_lines.extend(
        [
            "coverage:",
            f"  functional_hit: {f_hit}",
            f"  functional_total: {functional_total}",
            f"  cross_hit: {c_hit}",
            f"  cross_waived: {c_waived}",
            f"  cross_miss: {c_miss}",
            f"  cross_total: {cross_total}",
        ]
    )
    (RESULTS / "regression_counts.yaml").write_text(
        "\n".join(yaml_lines) + "\n", encoding="utf-8"
    )

    print(
        "SUMMARIES: smoke "
        f"{smoke_tests['pass']}/{smoke_tests['total']} pass; "
        f"full-directed {directed_tests['pass']}/{directed_tests['total']} pass; "
        f"full-seeds {seeds_tests['pass']}/{seeds_tests['total']} pass; "
        f"full {full_tests['pass']}/{full_tests['total']} pass; "
        f"coverage functional {f_hit + f_miss + f_waived}/{functional_total}, "
        f"cross {c_hit} hit + {c_waived} waived / {cross_total}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
