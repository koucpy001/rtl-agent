#!/usr/bin/env python3
"""Compare matched SPI_MASTER_VLG simulation result sets for DUT=sv and DUT=vlg.

The two runs use the same TB package, test modules, seed files, scoreboard,
monitor, and coverage model.  This script compares what is machine-readable:

  * every directed test name and pass/fail status (38 tests),
  * every smoke seed's test names and statuses (10 seeds x 7 tests),
  * every full-random seed's test names and statuses (120 seeds x 5 tests),
  * the coverage summary lines from full_directed.log.

It does not compare waveforms or cycle-by-cycle transactions; see
equivalence.md for that limitation.

Usage:
  python3 compare_equivalence.py <vlg_results_dir> <sv_results_dir>
"""

from __future__ import annotations

import sys
import xml.etree.ElementTree as ET
from pathlib import Path


def parse_xml(path: Path) -> dict[tuple[str, str], str]:
    """Return {(classname, name): pass|fail|skip} for one cocotb XML file."""
    tree = ET.parse(path)
    result: dict[tuple[str, str], str] = {}
    for case in tree.iter("testcase"):
        key = (case.get("classname", ""), case.get("name", ""))
        status = "pass"
        for child in case:
            tag = child.tag.lower()
            if tag in {"failure", "error"}:
                status = "fail"
                break
            if tag == "skipped":
                status = "skip"
        result[key] = status
    return result


def compare_maps(label: str, vlg: dict, sv: dict) -> list[str]:
    errors: list[str] = []
    if set(vlg) != set(sv):
        only_vlg = sorted(set(vlg) - set(sv))
        only_sv = sorted(set(sv) - set(vlg))
        errors.append(f"{label}: test set differs; only-vlg={only_vlg} only-sv={only_sv}")
    for key in sorted(set(vlg) & set(sv)):
        if vlg[key] != sv[key]:
            errors.append(f"{label}: {key} status {vlg[key]} != {sv[key]}")
    return errors


def parse_coverage(log_path: Path) -> list[str]:
    lines: list[str] = []
    for line in log_path.read_text(errors="replace").splitlines():
        stripped = line.strip()
        for stem in ("functional:", "cross:", "MISSING CX-004:"):
            if stem in stripped:
                lines.append(stripped[stripped.index(stem):])
    return lines


def main() -> int:
    if len(sys.argv) not in (3, 4):
        print(__doc__)
        return 2
    vlg_dir = Path(sys.argv[1])
    sv_dir = Path(sys.argv[2])
    mode = sys.argv[3] if len(sys.argv) == 4 else "full"
    errors: list[str] = []

    if mode == "smoke":
        vlg_smoke: dict = {}
        sv_smoke: dict = {}
        for seed in range(1, 11):
            for key, status in parse_xml(vlg_dir / f"seed{seed}.xml").items():
                vlg_smoke[(f"seed{seed}/{key[0]}", key[1])] = status
            for key, status in parse_xml(sv_dir / f"seed{seed}.xml").items():
                sv_smoke[(f"seed{seed}/{key[0]}", key[1])] = status
        errors += compare_maps("smoke", vlg_smoke, sv_smoke)
        print(f"smoke: vlg={len(vlg_smoke)} sv={len(sv_smoke)}")
    else:
        vlg_directed = parse_xml(vlg_dir / "full_directed.xml")
        sv_directed = parse_xml(sv_dir / "full_directed.xml")
        errors += compare_maps("directed", vlg_directed, sv_directed)
        print(f"directed: vlg={len(vlg_directed)} sv={len(sv_directed)}")

        vlg_random: dict = {}
        sv_random: dict = {}
        vlg_seeds = sorted(p.stem for p in vlg_dir.glob("full_seed*.xml"))
        sv_seeds = sorted(p.stem for p in sv_dir.glob("full_seed*.xml"))
        if vlg_seeds != sv_seeds:
            errors.append(f"full-seed file sets differ: vlg={vlg_seeds} sv={sv_seeds}")
        for stem in sorted(set(vlg_seeds) & set(sv_seeds)):
            for key, status in parse_xml(vlg_dir / f"{stem}.xml").items():
                vlg_random[(f"{stem}/{key[0]}", key[1])] = status
            for key, status in parse_xml(sv_dir / f"{stem}.xml").items():
                sv_random[(f"{stem}/{key[0]}", key[1])] = status
        errors += compare_maps("full-random", vlg_random, sv_random)
        print(f"full-random: vlg={len(vlg_random)} sv={len(sv_random)} "
              f"seeds={len(vlg_seeds)}/{len(sv_seeds)}")

        vlg_cov = parse_coverage(vlg_dir / "full_directed.log")
        sv_cov = parse_coverage(sv_dir / "full_directed.log")
        if vlg_cov != sv_cov:
            errors.append(f"coverage summary differs: vlg={vlg_cov} sv={sv_cov}")
        else:
            print(f"coverage: identical ({len(vlg_cov)} summary lines)")
            for line in vlg_cov:
                print(f"  {line}")

    if errors:
        print("\nDIVERGENCES:")
        for error in errors:
            print(f"  - {error}")
        return 1
    print("\nRESULT: PASS - same tests, same statuses, same coverage summary")
    return 0


if __name__ == "__main__":
    sys.exit(main())
