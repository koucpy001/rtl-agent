#!/usr/bin/env python3
"""Update the S6 manifest with the Phase 3 formal outputs/evidence.

This is a one-off record of the Phase 3 manifest update; it uses rtlctl's
manifest writer so the version/timestamp rules stay consistent with the flow.
"""

from __future__ import annotations

from pathlib import Path

from rtlctl.manifest import load_yaml, sha256_file, update_manifest

TASK = "AXI_LITE_REGFILE"
ROOT = Path(__file__).resolve().parents[3]
STAGE = Path(__file__).resolve().parent
MANIFEST = STAGE / "manifest.yaml"

FORMAL_FILES = [
    ("formal/formal_axi_lite_regfile_top.sv", "Generated formal env wrapper: real flattened DUT, 78 observation points, reset/boot and AXI stability assumptions, spec-derived reference functions."),
    ("formal/gen_top.ys", "SymbiYosys probe script: flatten axi_lite_regfile, promote the formal.yaml observation points, write formal_dut.json."),
    ("formal/gen_formal_harness.py", "Generator for the formal env port list/instance and the spec-derived reference functions."),
    ("formal/gen_props.py", "Generator for the 30 immediate-assertion property modules; keeps observation connections in sync with the probe JSON."),
    ("formal/gen_sby.py", "Generator for the 30 FP-xxx.sby configs with the exact formal.yaml mode/depth and smtbmc engine."),
    ("formal/run_formal.py", "120 s per-proof timeout runner, pilot/all selection, per-proof logs and formal_summary.log."),
    ("formal/axi_lite_regfile_props.sv", "Generated 30 property modules (immediate assertions, history registers, independent outstanding monitor, auxiliary induction invariants)."),
    ("formal/axi_lite_regfile_cover.sv", "Consolidated plan cover checklist; active cover statements are in the per-FP property modules."),
    ("formal/verify_formal_plan.py", "Checks every .sby mode/depth/engine against S4_vplan/formal.yaml."),
    ("formal/README.md", "Formal flow, commands, reset/assumption policy, bring-up fixes and residual risks."),
    ("formal/reference_functions_review.md", "FP-026/016/017 reference-function independence review."),
    ("formal/monitor_independence_review.md", "Fire-to-handshake monitor, history monitors, auxiliary invariants and assumption independence review."),
]

EVIDENCE = [
    ("formal/formal_summary.log", "Authoritative aggregate index: 30/30 PASS, per-FP mode/depth/status/time, total wall 22.3 s, sby/yosys versions."),
    ("formal/plan_match.log", "All 30 .sby mode/depth/engine values match S4_vplan/formal.yaml."),
    ("formal/FP-001.log", "Representative reset-window proof log (prove, depth 12, smtbmc, PASS)."),
    ("formal/FP-016.log", "Representative bmc proof log (FP-016, depth 12, smtbmc, PASS)."),
    ("formal/FP-020.log", "Strengthened per-bit IRQ arming proof (prove, depth 16, PASS)."),
    ("formal/FP-023.log", "reset_sync async-assert/two-edge-release proof (prove, depth 8, PASS)."),
    ("formal/FP-026.log", "Independent reference-function response/data proof (prove, depth 8, PASS)."),
    ("formal/reference_functions_review.md", "Reference-function independence review for FP-026/016/017."),
    ("formal/monitor_independence_review.md", "Monitor and assumption independence review."),
    ("formal/README.md", "Formal flow, reproduction commands, bring-up fixes and residual risks."),
]


def main() -> int:
    data = load_yaml(MANIFEST)
    outputs = list(data.get("outputs", []))
    existing = {item.get("path") if isinstance(item, dict) else item for item in outputs}
    if "formal" not in existing:
        outputs.append(
            {
                "path": "formal",
                "description": "S6 Phase 3 formal harness: probe scripts, generated env/props, 30 FP-xxx.sby configs, run_formal.py, reviews and per-proof logs.",
            }
        )
    for rel, desc in FORMAL_FILES:
        if rel in existing:
            continue
        target = STAGE / rel
        outputs.append(
            {
                "path": rel,
                "sha256": sha256_file(target),
                "description": desc,
            }
        )

    evidence = list(data.get("evidence", []))
    evidence_paths = {item.get("path") if isinstance(item, dict) else item for item in evidence}
    for rel, note in EVIDENCE:
        if rel in evidence_paths:
            continue
        evidence.append({"path": rel, "note": note})

    questions = list(data.get("open_questions", []))
    for item in questions:
        if isinstance(item, dict) and item.get("id") == "S6-OQ2":
            item["status"] = "resolved"
            item["resolution"] = (
                "All 30 formal properties pass (formal_summary.log, 30/30 PASS, "
                "0 timeout; total wall 22.3 s). Pilot passed 8/8. "
                "reference_functions_review.md and monitor_independence_review.md "
                "are complete; FP-003 cutpoint, FP-020/021 current-ff2 rules, "
                "FP-023 reset-release guard and the strengthened properties are "
                "documented. S6-OQ1 (VC-029 waiver) remains open."
            )

    update_manifest(TASK, "S6_tb", outputs=outputs, evidence=evidence, open_questions=questions)
    print("updated manifest with formal outputs/evidence; S6-OQ2 resolved")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
