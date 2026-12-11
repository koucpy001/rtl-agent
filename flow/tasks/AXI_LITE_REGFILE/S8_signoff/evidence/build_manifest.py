#!/usr/bin/env python3
"""Generate the S8 manifest with current hashes for inputs, outputs, evidence."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent
TASK = STAGE.parent
ROOT = TASK.parents[2]


def sha(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def entry(rel: str) -> dict:
    path = (STAGE / rel).resolve()
    if not path.exists():
        raise FileNotFoundError(path)
    return {"path": rel, "sha256": sha(path)}


def main() -> int:
    inputs = []
    for rel in [
        "../task.yaml",
        "../gates.yaml",
        "../S0_intake/manifest.yaml",
        "../S0_intake/task_brief.md",
        "../S1_spec/manifest.yaml",
        "../S1_spec/spec.md",
        "../S1_spec/regmap.yaml",
        "../S1_spec/model.py",
        "../S1_spec/open_questions.md",
        "../S2_arch/manifest.yaml",
        "../S2_arch/architecture.md",
        "../S2_arch/decision.md",
        "../S3_microarch/manifest.yaml",
        "../S3_microarch/microarch.md",
        "../S3_microarch/fsm.md",
        "../S3_microarch/timing.md",
        "../S3_microarch/coding_plan.md",
        "../S4_vplan/manifest.yaml",
        "../S4_vplan/vplan.yaml",
        "../S4_vplan/coverage.yaml",
        "../S4_vplan/formal.yaml",
        "../S4_vplan/signoff.yaml",
        "../S5_rtl/manifest.yaml",
        "../S5_rtl/rtl/core/sync2_ff.sv",
        "../S5_rtl/rtl/core/reset_sync.sv",
        "../S5_rtl/rtl/core/axi_lite_slave.sv",
        "../S5_rtl/rtl/core/reg_block.sv",
        "../S5_rtl/rtl/core/axi_lite_regfile.sv",
        "../S6_tb/manifest.yaml",
        "../S6_tb/coverage_waivers_proposed.md",
        "../S6_tb/formal/formal_summary.log",
        "../S6_tb/sim/results/full_summary.log",
        "../S6_tb/sim/results/regression_counts.yaml",
        "../S6_tb/sim/results/assertions.log",
        "../S6_tb/sim/results/coverage_functional.txt",
        "../S6_tb/sim/results/coverage_cross.txt",
        "../S6_tb/sim/results/coverage_summary.log",
        "../S6_tb/sim/results/coverage_code_summary.txt",
        "../S7_debug/manifest.yaml",
        "../S7_debug/triage.md",
        "../S7_debug/failures.yaml",
        "../reviews/G1-review.md",
        "../reviews/G2-review.md",
        "../reviews/G3-review.md",
    ]:
        inputs.append(entry(rel))

    outputs = [
        entry("signoff.md"),
        entry("evidence.md"),
        entry("tool_report.md"),
    ]

    evidence = [
        {"path": "evidence/lint.log", "note": "S8 Verilator lint, exit 0, 0 errors/warnings"},
        {"path": "evidence/synth.log", "note": "S8 Yosys synth, check 0 problems, 199 FF"},
        {"path": "evidence/synth_lut4.log", "note": "S8 dffunmap+abc -lut 4: 346 LUT4/199 DFF"},
        {"path": "evidence/interface_check.log", "note": "S8 VF-001 equivalent 23/23 port check"},
        {"path": "evidence/cdc_structure.log", "note": "S8 VF-002 equivalent 7/7 CDC/RDC check"},
        {"path": "evidence/hash_audit.log", "note": "164 manifest hashes, 0 mismatch"},
        {"path": "evidence/hash_audit.json", "note": "machine-readable hash audit"},
        {"path": "evidence/traceability_audit.log", "note": "57/57 F, 31 VF, 45 VS, 30 FP; 2 auxiliary gaps"},
        {"path": "evidence/traceability_table.md", "note": "generated F->VF/VS/FP table"},
        {"path": "evidence/model_selftest.log", "note": "S1 model self-test PASS"},
        {"path": "evidence/sim_smoke/smoke.log", "note": "S8 smoke 40/40 PASS"},
        {"path": "evidence/sim_smoke/smoke_summary.log", "note": "S8 smoke aggregate index"},
        {"path": "evidence/sim_full/full.log", "note": "S8 full 640/640 PASS"},
        {"path": "evidence/sim_full/full_summary.log", "note": "S8 full aggregate index"},
        {"path": "evidence/sim_full/regression_counts.yaml", "note": "S8 full counts: 0 fail/timeout/skip"},
        {"path": "evidence/sim_full/assertions.log", "note": "S8 full assertions: 72 checks, 0 failures"},
        {"path": "evidence/sim_full/coverage_functional.txt", "note": "S8 functional 153/154"},
        {"path": "evidence/sim_full/coverage_cross.txt", "note": "S8 cross 102/102"},
        {"path": "evidence/sim_full/coverage_summary.log", "note": "S8 full 121 runs merged"},
        {"path": "evidence/sim_cov/coverage_code_summary.txt", "note": "S8 code coverage 96.43% line/100% toggle"},
        {"path": "evidence/sim_cov/coverage_line_toggle.txt", "note": "S8 raw Verilator coverage"},
        {"path": "evidence/coverage_rerun.log", "note": "S8 independent coverage target, 121 runs PASS"},
        {"path": "evidence/formal/formal_summary.log", "note": "S8 formal 30/30 PASS, 25.9 s"},
        {"path": "evidence/formal_rerun.log", "note": "S8 formal per-proof run log"},
        {"path": "evidence/formal_audit.log", "note": "S8 per-FP formal audit, 0 failures"},
        {"path": "evidence/coverage_audit.log", "note": "S8 coverage audit, 0 failures"},
        {"path": "evidence/regression_audit.log", "note": "S8 regression audit, 0 failures"},
        {"path": "evidence/delivery_build.log", "note": "135 source-identical files copied"},
        {"path": "evidence/delivery_check.log", "note": "sha256sum -c: 136 entries OK"},
        {"path": "evidence/git_status_s6_s7.log", "note": "S6/S7 git status clean after S8 reruns"},
        {"path": "evidence/toolcheck.log", "note": "tool versions"},
    ]

    manifest = {
        "task": "AXI_LITE_REGFILE",
        "stage": "S8_signoff",
        "owner": "signoff-auditor",
        "status": "draft",
        "gate": "ACCEPT",
        "version": 1,
        "created_at": "2026-12-10T12:49:52+00:00",
        "updated_at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(),
        "inputs": inputs,
        "context": ["../task.yaml", "../gates.yaml", "../reviews/G1-review.md",
                    "../reviews/G2-review.md", "../reviews/G3-review.md"],
        "outputs": outputs,
        "assumptions": [
            {"id": "S8-A1", "text": "S8 re-ran lint, synthesis, LUT4, smoke, full, formal, model, structure and code coverage into S8-owned paths; S6/S7 evidence was not edited.", "status": "accepted"},
            {"id": "S8-A2", "text": "The VC-029 sync_latency_2_samples waiver is proposed, not approved; ACCEPT must record the human waiver decision.", "status": "accepted"},
            {"id": "S8-A3", "text": "VF-001/VF-002 reference two S6 auxiliary logs that are absent; S8 regenerated equivalent interface/CDC structure logs under S8 evidence.", "status": "accepted"},
            {"id": "S8-A4", "text": "Formal FP-016/FP-017/FP-029 are bounded bmc depth 12; no unbounded claim is made.", "status": "accepted"},
            {"id": "S8-A5", "text": "The delivery view is byte-identical to the approved S1/S5/S6 sources and is verified by SHA256SUMS.", "status": "accepted"},
        ],
        "open_questions": [],
        "evidence": evidence,
        "blockers": [],
    }
    out = STAGE / "manifest.yaml"
    out.write_text(yaml.safe_dump(manifest, sort_keys=False, allow_unicode=True), encoding="utf-8")
    print(f"wrote {out}: {len(inputs)} inputs, {len(outputs)} outputs, {len(evidence)} evidence entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
