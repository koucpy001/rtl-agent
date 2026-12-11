#!/usr/bin/env python3
"""Independent ACCEPT audit for AXI_LITE_REGFILE.

Reviewer-owned checks, run with:

    python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews \
        -p 'accept_independent_audit_test.py' -v

The tests do not edit S0-S8 or deliver artifacts.  They recompute manifest
hashes, audit the gate history, re-read the S8 evidence logs, and check the
delivery view.  Advisory observations are printed; only hard evidence
mismatches fail a test.
"""

from __future__ import annotations

import hashlib
import re
import unittest
from pathlib import Path
from typing import Any

import yaml

TASK = Path(__file__).resolve().parents[1]
ROOT = TASK.parents[2]
DELIVER = ROOT / "deliver" / "AXI_LITE_REGFILE"
S8 = TASK / "S8_signoff"
REVIEWS = TASK / "reviews"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    assert isinstance(data, dict), f"{path} root is not a mapping"
    return data


class TestGateAndManifests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.gates = load_yaml(TASK / "gates.yaml")["gates"]
        cls.stages = [
            "S0_intake",
            "S1_spec",
            "S2_arch",
            "S3_microarch",
            "S4_vplan",
            "S5_rtl",
            "S6_tb",
            "S7_debug",
            "S8_signoff",
        ]

    def test_gate_order_and_no_self_approval(self) -> None:
        self.assertEqual(self.gates["G1"]["status"], "approved")
        self.assertEqual(self.gates["G2"]["status"], "approved")
        self.assertEqual(self.gates["G3"]["status"], "approved")
        self.assertEqual(self.gates["ACCEPT"]["status"], "pending")
        self.assertIsNone(self.gates["ACCEPT"]["approved_by"])
        self.assertIsNone(self.gates["ACCEPT"]["approved_at"])
        self.assertIsNone(self.gates["ACCEPT"]["manifest_sha256"])
        self.assertIsNone(self.gates["ACCEPT"]["review_sha256"])
        # Gate order timestamps are strictly increasing.
        t1 = self.gates["G1"]["approved_at"]
        t2 = self.gates["G2"]["approved_at"]
        t3 = self.gates["G3"]["approved_at"]
        self.assertLess(t1, t2)
        self.assertLess(t2, t3)
        # No stage owner signed its own gate.
        owners = {
            "S1_spec": "spec-modeler",
            "S3_microarch": "microarchitect",
            "S4_vplan": "verif-planner",
        }
        for gate, stage in (("G1", "S1_spec"), ("G2", "S3_microarch"), ("G3", "S4_vplan")):
            self.assertNotIn(owners[stage], str(self.gates[gate]["approved_by"]).lower())

    def test_gate_manifest_and_review_hashes(self) -> None:
        mapping = {
            "G1": (TASK / "S1_spec" / "manifest.yaml", REVIEWS / "G1-review.md"),
            "G2": (TASK / "S3_microarch" / "manifest.yaml", REVIEWS / "G2-review.md"),
            "G3": (TASK / "S4_vplan" / "manifest.yaml", REVIEWS / "G3-review.md"),
        }
        for gate, (manifest, review) in mapping.items():
            self.assertEqual(sha256(manifest), self.gates[gate]["manifest_sha256"])
            self.assertEqual(sha256(review), self.gates[gate]["review_sha256"])

    def test_all_manifest_hashes(self) -> None:
        checked = 0
        for stage in self.stages:
            manifest_path = TASK / stage / "manifest.yaml"
            manifest = load_yaml(manifest_path)
            for entry in manifest.get("inputs", []) + manifest.get("outputs", []):
                if not isinstance(entry, dict) or "sha256" not in entry:
                    continue
                path = (manifest_path.parent / entry["path"]).resolve()
                self.assertTrue(path.is_file(), f"{stage}: missing {entry['path']}")
                self.assertEqual(sha256(path), entry["sha256"], f"{stage}: hash mismatch {entry['path']}")
                checked += 1
        # S8's own evidence index claims 164 rows; the manifest declarations
        # must be at least as many as the count we can independently enumerate.
        print(f"\nmanifest hash declarations checked: {checked}")
        self.assertGreaterEqual(checked, 120)

    def test_s6_incident_left_s6_unchanged(self) -> None:
        s7 = load_yaml(TASK / "S7_debug" / "manifest.yaml")
        s6_manifest = TASK / "S6_tb" / "manifest.yaml"
        s6_hash = sha256(s6_manifest)
        recorded = [
            entry["sha256"]
            for entry in s7["inputs"]
            if entry["path"] == "../S6_tb/manifest.yaml"
        ]
        self.assertEqual(recorded, [s6_hash])
        for entry in s7["inputs"]:
            if not entry["path"].startswith("../S6_tb/"):
                continue
            path = (TASK / "S7_debug" / entry["path"]).resolve()
            self.assertTrue(path.is_file(), f"S7 input missing: {entry['path']}")
            self.assertEqual(sha256(path), entry["sha256"], f"S6 evidence drift: {entry['path']}")

    def test_s8_manifest_ready_and_empty(self) -> None:
        m = load_yaml(S8 / "manifest.yaml")
        self.assertEqual(m["task"], "AXI_LITE_REGFILE")
        self.assertEqual(m["stage"], "S8_signoff")
        self.assertEqual(m["gate"], "ACCEPT")
        self.assertEqual(m["owner"], "signoff-auditor")
        self.assertEqual(m["status"], "ready_for_review")
        self.assertEqual(m.get("open_questions"), [])
        self.assertEqual(m.get("blockers"), [])
        self.assertEqual(m["evidence"][0]["path"].split("/")[0], "evidence")


class TestHardGates(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.ev = S8 / "evidence"

    def test_regression_and_assertions(self) -> None:
        counts = load_yaml(self.ev / "sim_full" / "regression_counts.yaml")
        self.assertEqual(counts["tier"], "full")
        self.assertEqual(counts["tests"], 640)
        self.assertEqual(counts["passed"], 640)
        self.assertEqual(counts["failed"], 0)
        self.assertEqual(counts["timeouts"], 0)
        self.assertEqual(counts["skipped"], 0)
        self.assertEqual(counts["waived"], 0)
        self.assertEqual(counts["verdict"], "PASS")
        stdout = (self.ev / "sim_full_stdout.log").read_text(encoding="utf-8")
        self.assertIn("TOTAL: 640 tests, 640 passed, 0 failed, 0 timeouts, 0 skipped", stdout)
        self.assertIn("VERDICT: PASS", stdout)
        smoke = (self.ev / "sim_smoke" / "smoke_summary.log").read_text(encoding="utf-8")
        self.assertIn("TOTAL: 40 tests, 40 passed, 0 failed", smoke)
        assertions = (self.ev / "sim_full" / "assertions.log").read_text(encoding="utf-8")
        self.assertIn("assertion_statements: 51", assertions)
        self.assertIn("elaborated_checks: 72", assertions)
        self.assertIn("failures: 0", assertions)

    def test_coverage(self) -> None:
        functional = (self.ev / "sim_full" / "coverage_functional.txt").read_text(encoding="utf-8")
        cross = (self.ev / "sim_full" / "coverage_cross.txt").read_text(encoding="utf-8")
        code = (self.ev / "sim_cov" / "coverage_code_summary.txt").read_text(encoding="utf-8")
        self.assertIn("TOTAL: 153/154 bins hit", functional)
        self.assertIn("sync_latency_2_samples (hits=0)", functional)
        self.assertIn("TOTAL: 102/102 bins hit", cross)
        self.assertRegex(code, r"96\.43%")
        self.assertRegex(code, r"100\.00%")

    def test_lint_synthesis(self) -> None:
        lint = (self.ev / "lint.log").read_text(encoding="utf-8")
        self.assertIn("status: pass (exit 0)", lint)
        self.assertNotRegex(lint, r"%Warning|%Error")
        synth = (self.ev / "synth.log").read_text(encoding="utf-8")
        self.assertIn("Found and reported 0 problems", synth)
        self.assertRegex(synth, r"\b549\s+axi_lite_regfile\b")
        lut4 = (self.ev / "synth_lut4.log").read_text(encoding="utf-8")
        self.assertIn("199   $_DFF_PN0_", lut4)
        self.assertIn("346   $lut", lut4)

    def test_formal(self) -> None:
        summary = (self.ev / "formal" / "formal_summary.log").read_text(encoding="utf-8")
        self.assertIn("TOTAL: 30 runs, 30 PASS, 0 FAIL, 0 TIMEOUT, 0 ERROR", summary)
        self.assertIn("VERDICT: PASS", summary)
        # Per-FP logs must exist and report PASS.
        for n in range(1, 31):
            log = self.ev / "formal" / f"FP-{n:03d}.log"
            self.assertTrue(log.is_file(), f"missing {log}")
            self.assertRegex(log.read_text(encoding="utf-8"), r"DONE \(PASS")
        # The three bounded proofs are explicitly bmc depth 12 in the plan.
        formal = load_yaml(TASK / "S4_vplan" / "formal.yaml")
        by_id = {p["id"]: p for p in formal["properties"]}
        for fp in ("FP-016", "FP-017", "FP-029"):
            self.assertEqual(by_id[fp]["mode"], "bmc")
            self.assertEqual(by_id[fp]["depth"], 12)
        self.assertEqual(len(formal["properties"]), 30)
        self.assertEqual(sum(1 for p in formal["properties"] if p["mode"] == "prove"), 27)


class TestTraceabilityAndWaivers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vplan = load_yaml(TASK / "S4_vplan" / "vplan.yaml")
        cls.coverage = load_yaml(TASK / "S4_vplan" / "coverage.yaml")
        cls.formal = load_yaml(TASK / "S4_vplan" / "formal.yaml")

    def test_counts_and_links(self) -> None:
        self.assertEqual(len(self.vplan["features"]), 31)
        self.assertEqual(len(self.vplan["scenarios"]), 45)
        self.assertEqual(len(self.formal["properties"]), 30)
        self.assertEqual(sum(len(vc["bins"]) for vc in self.coverage["functional_coverpoints"]), 154)
        self.assertEqual(sum(int(cx["bins"]) for cx in self.coverage["cross_coverpoints"]), 102)
        links = sum(len(f.get("evidence", [])) for f in self.vplan["features"])
        self.assertEqual(links, 96)
        fset = set()
        for feature in self.vplan["features"]:
            fset.update(feature.get("requirements", []))
        self.assertEqual(fset, {f"F-{n:03d}" for n in range(1, 58)})

    def test_vc029_waiver_is_proposed_not_applied(self) -> None:
        self.assertEqual(self.coverage.get("waivers"), [])
        s6 = load_yaml(TASK / "S6_tb" / "manifest.yaml")
        oq = {q["id"]: q for q in s6["open_questions"]}
        self.assertEqual(oq["S6-OQ1"]["status"], "open")
        waiver = (TASK / "S6_tb" / "coverage_waivers_proposed.md").read_text(encoding="utf-8")
        self.assertIn("proposed, not approved", waiver)
        self.assertIn("sync_latency_2_samples", waiver)
        self.assertIn("F-051", waiver)
        # The plan still requires 3 of 3; the bin was not deleted or weakened.
        vc029 = next(v for v in self.coverage["functional_coverpoints"] if v["id"] == "VC-029")
        self.assertEqual(
            vc029["bins"],
            ["sync_latency_2_samples", "sync_latency_3_samples", "held_high_no_second_set"],
        )
        self.assertEqual(vc029["target"], "3 of 3")
        self.assertTrue(vc029["must_close"])

    def test_three_edge_irq_latency_in_model_and_rtl(self) -> None:
        model = (TASK / "S1_spec" / "model.py").read_text(encoding="utf-8")
        self.assertIn("next_ff1 = raw", model)
        self.assertIn("next_ff2 = self.sync_ff1", model)
        self.assertIn("next_sync_q = self.sync_ff2", model)
        self.assertIn("self.armed[bit] and (self.sync_ff2 & mask) and not (self.sync_q & mask)", model)
        reg = (TASK / "S5_rtl" / "rtl" / "core" / "reg_block.sv").read_text(encoding="utf-8")
        self.assertIn("assign irq_rising = irq_sync_i & ~ff2_q & armed_q;", reg)
        self.assertIn("ff2_q <= irq_sync_i;", reg)
        spec = re.sub(r"\s+", " ", (TASK / "S1_spec" / "spec.md").read_text(encoding="utf-8"))
        self.assertIn("模块不得在 `ff1` 或原始 `irq_src_i` 上直接做边沿检测", spec)

    def test_vf001_vf002_auxiliary_gap_is_explicit(self) -> None:
        self.assertFalse((TASK / "S6_tb" / "evidence" / "interface_check.log").exists())
        self.assertFalse((TASK / "S6_tb" / "evidence" / "cdc_structure.log").exists())
        vs1 = (TASK / "S6_tb" / "sim" / "results" / "VS-001.log").read_text(encoding="utf-8")
        vs2 = (TASK / "S6_tb" / "sim" / "results" / "VS-002.log").read_text(encoding="utf-8")
        self.assertIn("passed: 1", vs1)
        self.assertIn("failed: 0", vs1)
        self.assertIn("passed: 1", vs2)
        self.assertIn("failed: 0", vs2)
        iface = (S8 / "evidence" / "interface_check.log").read_text(encoding="utf-8")
        cdc = (S8 / "evidence" / "cdc_structure.log").read_text(encoding="utf-8")
        self.assertIn("RESULT: PASS (23 expected, 23 found)", iface)
        self.assertIn("RESULT: PASS", cdc)
        signoff = (S8 / "signoff.md").read_text(encoding="utf-8")
        self.assertIn("G-001", signoff)
        self.assertIn("G-002", signoff)


class TestDelivery(unittest.TestCase):
    def test_sha256sums_all_ok(self) -> None:
        sums = DELIVER / "SHA256SUMS"
        lines = [line for line in sums.read_text(encoding="utf-8").splitlines() if line.strip()]
        self.assertEqual(len(lines), 136)
        for line in lines:
            digest, rel = line.split(maxsplit=1)
            rel = rel.lstrip("*")
            path = DELIVER / rel
            self.assertTrue(path.is_file(), f"missing delivery file: {rel}")
            self.assertEqual(sha256(path), digest, f"delivery hash mismatch: {rel}")

    def test_delivery_self_contained(self) -> None:
        required = [
            "README.md",
            "rtl/axi_lite_regfile.sv",
            "rtl/axi_lite_slave.sv",
            "rtl/reg_block.sv",
            "rtl/sync2_ff.sv",
            "rtl/reset_sync.sv",
            "S5_rtl/rtl/core/axi_lite_regfile.sv",
            "S6_tb/tb/test_axi_lite_regfile.py",
            "S6_tb/tb/test_axi_lite_random.py",
            "S6_tb/sim/Makefile",
            "S6_tb/sim/seeds_smoke.txt",
            "S6_tb/sim/seeds_full.txt",
            "S6_tb/formal/run_formal.py",
            "S6_tb/formal/FP-016.sby",
            "S6_tb/formal/FP-017.sby",
            "S6_tb/formal/FP-029.sby",
            "S1_spec/model.py",
            "regmap.yaml",
            "sim/Makefile",
            "formal/FP-030.sby",
            "tb/axi_lite_regfile_checker.sv",
        ]
        for rel in required:
            self.assertTrue((DELIVER / rel).is_file(), f"delivery missing {rel}")

    def test_readme_has_integration_and_limits(self) -> None:
        readme = (DELIVER / "README.md").read_text(encoding="utf-8")
        for needle in (
            "集成说明",
            "VC-029",
            "proposed, not approved",
            "不支持 AXI4 burst",
            "Icarus",
            "sha256sum -c SHA256SUMS",
        ):
            self.assertIn(needle, readme)


if __name__ == "__main__":
    unittest.main(verbosity=2)
