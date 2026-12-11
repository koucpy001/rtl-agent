#!/usr/bin/env python3
"""Copy the frozen S6 formal harness into S8 evidence and relocate RTL paths.

The S6 files are read-only inputs.  Only the S8 copy is edited (the [files]
entries gain one ../ level so the copied configs find S5_rtl in the flow task
tree).  The copied sby mode/depth/engine values are verified against the
approved S4 formal.yaml before the run.
"""

from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import yaml

SRC = Path(__file__).resolve().parent.parent.parent / "S6_tb" / "formal"
DST = Path(__file__).resolve().parent / "formal"
PLAN = Path(__file__).resolve().parent.parent.parent / "S4_vplan" / "formal.yaml"

COPY = [
    "gen_top.ys",
    "formal_axi_lite_regfile_top.sv",
    "axi_lite_regfile_props.sv",
    "axi_lite_regfile_cover.sv",
    "probe_dut.json",
    "gen_sby.py",
    "run_formal.py",
    "verify_formal_plan.py",
    "reference_functions_review.md",
    "monitor_independence_review.md",
    "README.md",
]


def main() -> int:
    DST.mkdir(parents=True, exist_ok=True)
    for name in COPY:
        src = SRC / name
        if not src.exists():
            print(f"missing S6 formal input: {src}", file=sys.stderr)
            return 1
        shutil.copy2(src, DST / name)

    verify_path = DST / "verify_formal_plan.py"
    verify_text = verify_path.read_text(encoding="utf-8")
    verify_text = verify_text.replace(
        'PLAN = HERE.parent.parent / "S4_vplan" / "formal.yaml"',
        'PLAN = HERE.parents[2] / "S4_vplan" / "formal.yaml"',
    )
    verify_path.write_text(verify_text, encoding="utf-8")

    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    props = {item["id"]: item for item in plan["properties"]}
    for fp, prop in props.items():
        src = SRC / f"{fp}.sby"
        text = src.read_text(encoding="utf-8")
        text = text.replace("../../S5_rtl/", "../../../S5_rtl/")
        (DST / f"{fp}.sby").write_text(text, encoding="utf-8")
        got_mode = re.search(r"^mode\s+(\S+)", text, re.M)
        got_depth = re.search(r"^depth\s+(\d+)", text, re.M)
        got_engine = re.search(r"^\[engines\]\s*\n(\S+)", text, re.M)
        if not got_mode or got_mode.group(1) != prop["mode"]:
            print(f"{fp}: mode mismatch", file=sys.stderr)
            return 1
        if not got_depth or int(got_depth.group(1)) != int(prop["depth"]):
            print(f"{fp}: depth mismatch", file=sys.stderr)
            return 1
        if not got_engine or got_engine.group(1) != "smbmc" and got_engine.group(1) != "smtbmc":
            print(f"{fp}: engine mismatch", file=sys.stderr)
            return 1
    oss_bin = DST.parents[5].parent / "tools" / "oss-cad-suite" / "bin"
    (DST / "Makefile").write_text(
        ".PHONY: run verify\n"
        f"OSS_BIN := {oss_bin}\n"
        "run:\n"
        "\tPATH=$(OSS_BIN):$$PATH python3 run_formal.py --all\n"
        "verify:\n"
        "\tPATH=$(OSS_BIN):$$PATH python3 verify_formal_plan.py\n",
        encoding="utf-8",
    )
    print(f"copied {len(props)} sby configs and harness files from {SRC} to {DST}")
    print("relocated [files] RTL paths from ../../S5_rtl to ../../../S5_rtl")
    print("mode/depth/engine match S4_vplan/formal.yaml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
