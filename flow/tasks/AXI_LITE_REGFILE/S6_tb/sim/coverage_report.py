#!/usr/bin/env python3
"""Summarise Verilator line/toggle coverage for the DUT.

The bound SVA checker is testbench code, so it is excluded from the DUT
line/toggle totals.  The raw ``verilator_coverage`` report is preserved next to
this summary; this script only parses numbers from it.
"""

from __future__ import annotations

import argparse
import re
from pathlib import Path

LINE_TARGET = 95.0
TOGGLE_TARGET = 85.0
COUNTER = re.compile(r"\(\s*(\d+)\s*/\s*(\d+)\s*\)")


def parse_counts(line: str) -> tuple[int, int]:
    match = COUNTER.search(line)
    if not match:
        return 0, 0
    return int(match.group(1)), int(match.group(2))


def parse_report(text: str) -> tuple[dict, dict]:
    overall: dict = {}
    units: dict = {}
    in_design = False
    current = None
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.startswith("Coverage Summary:"):
            in_design = False
            current = None
            continue
        if line.startswith("Hierarchy Coverage Summary:"):
            in_design = False
            current = "STOP"
            continue
        if line.startswith("Design Unit Coverage Summary:"):
            in_design = True
            current = None
            continue
        if not in_design:
            if current == "STOP":
                continue
            stripped = line.strip()
            if stripped.startswith("line") and ":" in stripped:
                overall["line"] = parse_counts(stripped)
            elif stripped.startswith("toggle") and ":" in stripped:
                overall["toggle"] = parse_counts(stripped)
            continue
        stripped = line.strip()
        if not stripped:
            continue
        if raw.startswith("  ") and not raw.startswith("    "):
            current = stripped
            units.setdefault(current, {})
        elif raw.startswith("    ") and current is not None:
            if stripped.startswith("line") and ":" in stripped:
                units[current]["line"] = parse_counts(stripped)
            elif stripped.startswith("toggle") and ":" in stripped:
                units[current]["toggle"] = parse_counts(stripped)
    return overall, units


def pct(hit: int, total: int) -> float:
    return (100.0 * hit / total) if total else 0.0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--annotated", type=Path, default=None)
    args = parser.parse_args()

    text = args.report.read_text(encoding="utf-8", errors="replace")
    overall, units = parse_report(text)

    dut_units = {
        name: values
        for name, values in units.items()
        if "checker" not in name
    }
    line_hit = sum(values.get("line", (0, 0))[0] for values in dut_units.values())
    line_total = sum(values.get("line", (0, 0))[1] for values in dut_units.values())
    toggle_hit = sum(values.get("toggle", (0, 0))[0] for values in dut_units.values())
    toggle_total = sum(values.get("toggle", (0, 0))[1] for values in dut_units.values())
    line_pct = pct(line_hit, line_total)
    toggle_pct = pct(toggle_hit, toggle_total)
    line_status = "PASS" if line_pct >= LINE_TARGET else "MISS"
    toggle_status = "PASS" if toggle_pct >= TOGGLE_TARGET else "MISS"

    lines = [
        "# AXI_LITE_REGFILE Verilator line/toggle coverage (DUT only)",
        f"# raw report: {args.report}",
        "# The bound SVA checker is TB code and is excluded from the DUT totals.",
        f"# per-unit totals are summed from the Design Unit Coverage Summary",
        "",
        f"line: {line_pct:.2f}% ({line_hit}/{line_total}) target >= {LINE_TARGET:.0f}% {line_status}",
        f"toggle: {toggle_pct:.2f}% ({toggle_hit}/{toggle_total}) target >= {TOGGLE_TARGET:.0f}% {toggle_status}",
        "",
        "## DUT units",
    ]
    for name in sorted(dut_units):
        values = dut_units[name]
        line = values.get("line")
        toggle = values.get("toggle")
        parts = []
        if line:
            parts.append(f"line {pct(*line):.1f}% ({line[0]}/{line[1]})")
        if toggle:
            parts.append(f"toggle {pct(*toggle):.1f}% ({toggle[0]}/{toggle[1]})")
        lines.append(f"{name}: " + ", ".join(parts))
    if overall:
        lines.append("")
        lines.append("## Overall Verilator summary (includes the bound checker)")
        for kind in ("line", "toggle"):
            if kind in overall:
                hit, total = overall[kind]
                lines.append(f"{kind}: {pct(hit, total):.2f}% ({hit}/{total})")
    if args.annotated and args.annotated.is_dir():
        holes = []
        for source in sorted(args.annotated.glob("*.sv")):
            for number, text in enumerate(
                source.read_text(encoding="utf-8", errors="replace").splitlines(), start=1
            ):
                if "%00" in text:
                    stripped = text.lstrip()
                    parts = stripped.split(None, 1)
                    code = parts[1] if len(parts) > 1 else stripped
                    holes.append(f"{source.name}:{number}: {code}")
        lines.append("")
        lines.append("## Uncovered lines (annotated)")
        if holes:
            lines.extend(holes)
        else:
            lines.append("none")
    if line_status == "MISS" or toggle_status == "MISS":
        lines.append("")
        lines.append(
            "TARGET MISS: report the uncovered lines/untoggled bits in the S6 manifest;"
            " do not waive without human approval."
        )
    args.out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
