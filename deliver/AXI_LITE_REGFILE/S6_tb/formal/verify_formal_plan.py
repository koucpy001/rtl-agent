#!/usr/bin/env python3
"""Check that every generated sby config matches S4_vplan/formal.yaml."""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent.parent / "S4_vplan" / "formal.yaml"


def main() -> int:
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    props = {p["id"]: p for p in plan["properties"]}
    errors = []
    for fp, prop in props.items():
        sby = HERE / f"{fp}.sby"
        if not sby.exists():
            errors.append(f"{fp}: missing sby")
            continue
        text = sby.read_text(encoding="utf-8")
        got_mode = re.search(r"^mode\s+(\S+)", text, re.M)
        got_depth = re.search(r"^depth\s+(\d+)", text, re.M)
        got_engine = re.search(r"^\[engines\]\s*\n(\S+)", text, re.M)
        if not got_mode or got_mode.group(1) != prop["mode"]:
            errors.append(f"{fp}: mode {got_mode.group(1) if got_mode else '?'} != {prop['mode']}")
        if not got_depth or int(got_depth.group(1)) != int(prop["depth"]):
            errors.append(f"{fp}: depth {got_depth.group(1) if got_depth else '?'} != {prop['depth']}")
        if not got_engine or got_engine.group(1) != "smtbmc":
            errors.append(f"{fp}: engine {got_engine.group(1) if got_engine else '?'} != smtbmc")
        if "engine" in prop and prop["engine"] != "smtbmc":
            errors.append(f"{fp}: plan engine {prop['engine']} != smtbmc")
    print(f"checked {len(props)} properties against {PLAN}")
    if errors:
        print("\n".join(errors))
        return 1
    print("all mode/depth/engine values match the plan")
    return 0


if __name__ == "__main__":
    sys.exit(main())
