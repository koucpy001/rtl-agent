#!/usr/bin/env python3
"""Dump the S4 formal property text for side-by-side review of the TB code."""

from __future__ import annotations

from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
PLAN = HERE.parent.parent / "S4_vplan" / "formal.yaml"


def main() -> int:
    plan = yaml.safe_load(PLAN.read_text(encoding="utf-8"))
    out = []
    for prop in plan["properties"]:
        out.append("=" * 78)
        out.append(f"{prop['id']}: {prop['title']}")
        out.append(f"mode={prop['mode']} depth={prop['depth']} engine={prop.get('engine')}")
        out.append("property:")
        out.append(prop["property"].rstrip())
        out.append("reset: " + str(prop.get("reset", "")).strip())
        out.append("assumptions:")
        for item in prop.get("assumptions", []):
            out.append("  - " + str(item))
        out.append("sby: " + str(prop.get("sby", "")).strip())
        out.append("cover:")
        for item in prop.get("cover", []):
            out.append("  - " + str(item))
        out.append("")
    text = "\n".join(out) + "\n"
    (HERE / "plan_props.txt").write_text(text, encoding="utf-8")
    print(f"wrote {HERE / 'plan_props.txt'} ({len(plan['properties'])} properties)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
