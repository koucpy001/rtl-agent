#!/usr/bin/env python3
"""Independent G3 audit for AXI_LITE_REGFILE.

Reviewer-owned checks, run with:

    python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews \
        -p 'g3_independent_audit_test.py' -v

The tests do not edit S0-S4 artifacts.  They recompute the S4 manifest hashes,
independently re-derive the S4 counts and traceability graph, and inspect the
formal/coverage/signoff/grill plan for the G3 criteria.  Advisory gaps are
printed under ``ADVISORY`` and are not converted into test failures; the
reviewer decides whether they are G3-blocking.
"""

from __future__ import annotations

import hashlib
import re
import unittest
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import yaml

TASK = Path(__file__).resolve().parents[1]
S4 = TASK / "S4_vplan"
S5 = TASK / "S5_rtl"
S6 = TASK / "S6_tb"
S7 = TASK / "S7_debug"
S8 = TASK / "S8_signoff"
REVIEWS = TASK / "reviews"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def load(name: str) -> dict[str, Any]:
    with (S4 / name).open(encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    assert isinstance(data, dict), f"{name} root is not a mapping"
    return data


def ids(items: list[Any], key: str = "id") -> list[str]:
    return [str(item.get(key, "")) for item in items if isinstance(item, dict)]


def check_unique(test: unittest.TestCase, label: str, values: list[str]) -> None:
    dup = [v for v, n in Counter(values).items() if n > 1]
    test.assertEqual(dup, [], f"duplicate {label}: {dup}")


class TestHashesAndState(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.manifest = load("manifest.yaml")
        cls.vplan = load("vplan.yaml")
        cls.coverage = load("coverage.yaml")
        cls.formal = load("formal.yaml")
        cls.signoff = load("signoff.yaml")
        cls.gates = yaml.safe_load((TASK / "gates.yaml").read_text(encoding="utf-8"))
        cls.findings: list[str] = []

    def test_s4_manifest_input_and_output_hashes(self) -> None:
        for entry in self.manifest.get("inputs", []):
            path = (S4 / entry["path"]).resolve()
            self.assertTrue(path.is_file(), f"missing S4 input: {entry['path']}")
            self.assertEqual(
                sha256(path), entry["sha256"], f"S4 input hash mismatch: {entry['path']}"
            )
        for entry in self.manifest.get("outputs", []):
            path = S4 / entry["path"]
            self.assertTrue(path.is_file(), f"missing S4 output: {entry['path']}")
            self.assertEqual(
                sha256(path), entry["sha256"], f"S4 output hash mismatch: {entry['path']}"
            )

    def test_s4_manifest_state(self) -> None:
        self.assertEqual(self.manifest["task"], "AXI_LITE_REGFILE")
        self.assertEqual(self.manifest["stage"], "S4_vplan")
        self.assertEqual(self.manifest["owner"], "verif-planner")
        self.assertEqual(self.manifest["status"], "ready_for_review")
        self.assertEqual(self.manifest["gate"], "G3")
        self.assertEqual(self.manifest.get("open_questions"), [])
        self.assertEqual(self.manifest.get("blockers"), [])
        self.assertEqual(self.gates["gates"]["G3"]["status"], "pending")
        self.assertEqual(self.gates["gates"]["ACCEPT"]["status"], "pending")

    def test_previous_gates_tied_to_current_manifests_and_reviews(self) -> None:
        g1 = self.gates["gates"]["G1"]
        g2 = self.gates["gates"]["G2"]
        self.assertEqual(g1["status"], "approved")
        self.assertEqual(g2["status"], "approved")
        self.assertEqual(
            sha256(TASK / "S1_spec" / "manifest.yaml"), g1["manifest_sha256"]
        )
        self.assertEqual(
            sha256(TASK / "S3_microarch" / "manifest.yaml"), g2["manifest_sha256"]
        )
        self.assertEqual(sha256(REVIEWS / "G1-review.md"), g1["review_sha256"])
        self.assertEqual(sha256(REVIEWS / "G2-review.md"), g2["review_sha256"])
        self.assertIsNone(self.gates["gates"]["G3"]["manifest_sha256"])
        self.assertIsNone(self.gates["gates"]["G3"]["review_sha256"])

    def test_no_rtl_or_tb_written_in_s4(self) -> None:
        for pattern in ("*.sv", "*.v", "*.svh", "*.vh"):
            self.assertEqual(list(TASK.rglob(pattern)), [], f"unexpected {pattern}")
        for stage in (S5, S6, S7, S8):
            names = sorted(p.name for p in stage.iterdir() if p.is_file())
            self.assertEqual(names, ["manifest.yaml"], f"{stage.name} has content: {names}")
        self.assertFalse((TASK / "rtl").exists(), "rtl tree exists before S5")


class TestCounts(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vplan = load("vplan.yaml")
        cls.coverage = load("coverage.yaml")
        cls.formal = load("formal.yaml")
        cls.signoff = load("signoff.yaml")
        cls.features = cls.vplan["features"]
        cls.scenarios = cls.vplan["scenarios"]
        cls.vcs = cls.coverage["functional_coverpoints"]
        cls.cxs = cls.coverage["cross_coverpoints"]
        cls.fps = cls.formal["properties"]
        cls.hgs = cls.signoff["hard_gates"]
        cls.functional_bins = sum(len(vc["bins"]) for vc in cls.vcs)
        cls.cross_bins = sum(int(cx["bins"]) for cx in cls.cxs)

    def test_counts(self) -> None:
        self.assertEqual(len(self.features), 31)
        self.assertEqual(len(self.scenarios), 45)
        self.assertEqual(len(self.vcs), 35)
        self.assertEqual(self.functional_bins, 154)
        self.assertEqual(len(self.cxs), 12)
        self.assertEqual(self.cross_bins, 102)
        self.assertEqual(len(self.fps), 30)
        self.assertEqual(len(self.hgs), 16)
        grill_rows = [
            line
            for line in (S4 / "grill.md").read_text(encoding="utf-8").splitlines()
            if line.startswith("| GQ-S4-")
        ]
        self.assertEqual(len(grill_rows), 28)
        self.assertEqual(
            sum(
                1
                for s in self.scenarios
                if any(
                    str(p).split("#", 1)[0].endswith(f"/{s['id']}.log")
                    for p in s.get("evidence", []) or []
                )
            ),
            45,
        )
        self.assertEqual(
            sum(
                1
                for p in self.fps
                if any(
                    str(e).split("#", 1)[0].endswith(f"/{p['id']}.log")
                    for e in p.get("evidence", []) or []
                )
            ),
            30,
        )
        self.assertEqual(
            sum(len(f.get("evidence", [])) for f in self.features), 96
        )

    def test_declared_counts_are_consistent(self) -> None:
        summary = self.coverage["summary"]
        self.assertEqual(summary["functional_coverpoints"], len(self.vcs))
        self.assertEqual(summary["functional_bins"], self.functional_bins)
        self.assertEqual(summary["cross_coverpoints"], len(self.cxs))
        self.assertEqual(summary["cross_bins"], self.cross_bins)
        self.assertEqual(summary["total_bins"], self.functional_bins + self.cross_bins)

        so = self.signoff["counts"]
        self.assertEqual(so["requirements"], 57)
        self.assertEqual(so["features"], len(self.features))
        self.assertEqual(so["scenarios"], len(self.scenarios))
        self.assertEqual(so["functional_coverpoints"], len(self.vcs))
        self.assertEqual(so["functional_bins"], self.functional_bins)
        self.assertEqual(so["cross_coverpoints"], len(self.cxs))
        self.assertEqual(so["cross_bins"], self.cross_bins)
        self.assertEqual(so["formal_properties"], len(self.fps))
        self.assertEqual(so["hard_gates"], len(self.hgs))

        vp = self.vplan["counts"]
        self.assertEqual(vp["requirements"], 57)
        self.assertEqual(vp["features"], len(self.features))
        self.assertEqual(vp["scenarios"], len(self.scenarios))
        self.assertEqual(vp["formal_properties"], len(self.fps))

        fc = self.formal["counts"]
        self.assertEqual(fc["properties"], len(self.fps))
        self.assertEqual(fc["must_pass"], sum(1 for p in self.fps if p.get("must_pass") is True))


class TestTraceability(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vplan = load("vplan.yaml")
        cls.coverage = load("coverage.yaml")
        cls.formal = load("formal.yaml")
        cls.features = cls.vplan["features"]
        cls.scenarios = cls.vplan["scenarios"]
        cls.vcs = cls.coverage["functional_coverpoints"]
        cls.cxs = cls.coverage["cross_coverpoints"]
        cls.fps = cls.formal["properties"]

        cls.vf_ids = ids(cls.features)
        cls.vs_ids = ids(cls.scenarios)
        cls.fp_ids = ids(cls.fps)
        cls.vf_set = set(cls.vf_ids)
        cls.vs_set = set(cls.vs_ids)
        cls.fp_set = set(cls.fp_ids)
        cls.f_set = {f"F-{n:03d}" for n in range(1, 58)}

        cls.mapped_f: set[str] = set()
        cls.scenario_refs: dict[str, list[str]] = {}
        cls.fp_refs: dict[str, list[str]] = {}
        for feature in cls.features:
            fid = str(feature["id"])
            reqs: list[str] = []
            if isinstance(feature.get("requirement"), str):
                reqs.append(feature["requirement"])
            reqs.extend(str(x) for x in feature.get("requirements", []) or [])
            cls.mapped_f.update(reqs)
            cls.scenario_refs[fid] = [str(x) for x in feature.get("scenarios", []) or []]
            cls.fp_refs[fid] = [
                str(x) for x in feature.get("formal_properties", []) or []
            ]

        cls.scenario_owner = {str(s["id"]): str(s["feature"]) for s in cls.scenarios}
        cls.fp_owner = {str(p["id"]): str(p["verifies"]) for p in cls.fps}

    def test_unique_ids(self) -> None:
        check_unique(self, "VF", self.vf_ids)
        check_unique(self, "VS", self.vs_ids)
        check_unique(self, "FP", self.fp_ids)
        check_unique(self, "VC", ids(self.vcs))
        check_unique(self, "CX", ids(self.cxs))
        check_unique(self, "HG", ids(load("signoff.yaml")["hard_gates"]))

    def test_f_requirements_complete(self) -> None:
        self.assertEqual(sorted(self.mapped_f), sorted(self.f_set))
        self.assertEqual(len(self.mapped_f), 57)
        for feature in self.features:
            # The YAML carries a primary `requirement` plus the full
            # `requirements` list; the primary is intentionally repeated.
            extra = [str(x) for x in feature.get("requirements", []) or []]
            self.assertEqual(
                len(extra), len(set(extra)), f"{feature['id']} duplicate F"
            )

    def test_scenario_and_fp_back_references(self) -> None:
        for vs_id, owner in self.scenario_owner.items():
            self.assertIn(owner, self.vf_set, f"{vs_id} has unknown feature {owner}")
            self.assertIn(vs_id, self.scenario_refs[owner], f"{vs_id} missing from {owner}")
        for fp_id, owner in self.fp_owner.items():
            self.assertIn(owner, self.vf_set, f"{fp_id} has unknown VF {owner}")
            self.assertIn(fp_id, self.fp_refs[owner], f"{fp_id} missing from {owner}")
        for vf in self.features:
            vid = str(vf["id"])
            self.assertTrue(
                self.scenario_refs[vid] or self.fp_refs[vid],
                f"{vid} has neither scenario nor formal property",
            )
            for vs_id in self.scenario_refs[vid]:
                self.assertIn(vs_id, self.vs_set)
            for fp_id in self.fp_refs[vid]:
                self.assertIn(fp_id, self.fp_set)
        # No orphan scenario or formal property.
        referenced_vs = {
            x for refs in self.scenario_refs.values() for x in refs
        }
        referenced_fp = {x for refs in self.fp_refs.values() for x in refs}
        self.assertEqual(self.vs_set - referenced_vs, set(), "orphan scenario")
        self.assertEqual(self.fp_set - referenced_fp, set(), "orphan formal property")

    def test_coverage_references(self) -> None:
        for vc in self.vcs:
            self.assertIn(str(vc["feature"]), self.vf_set, f"{vc['id']} unknown VF")
            self.assertTrue(vc.get("requirements"), f"{vc['id']} missing requirements")
            for req in vc["requirements"]:
                self.assertIn(str(req), self.f_set, f"{vc['id']} unknown F")
            bins = [str(x) for x in vc["bins"]]
            self.assertEqual(len(bins), len(set(bins)), f"{vc['id']} duplicate bins")
            self.assertEqual(vc["target"], f"{len(bins)} of {len(bins)}")
            self.assertIs(vc["must_close"], True)
        for cx in self.cxs:
            self.assertTrue(cx.get("features"), f"{cx['id']} missing features")
            for vf in cx["features"]:
                self.assertIn(str(vf), self.vf_set, f"{cx['id']} unknown VF")
            for req in cx["requirements"]:
                self.assertIn(str(req), self.f_set, f"{cx['id']} unknown F")
            self.assertEqual(int(cx["bins"]), len(cx["bin_list"]))
            self.assertEqual(len(cx["bin_list"]), len(set(map(str, cx["bin_list"]))))
            self.assertEqual(cx["target"], f"{cx['bins']} of {cx['bins']}")
            self.assertIs(cx["must_close"], True)
            self.assertTrue(cx.get("hypothesis"), f"{cx['id']} missing hypothesis")

    def test_formal_references(self) -> None:
        for fp in self.fps:
            self.assertIn(str(fp["verifies"]), self.vf_set, f"{fp['id']} unknown VF")
            for req in fp["requirements"]:
                self.assertIn(str(req), self.f_set, f"{fp['id']} unknown F")
            self.assertIn(fp["mode"], {"prove", "bmc", "cover"})
            self.assertIsInstance(fp["depth"], int)
            self.assertGreaterEqual(fp["depth"], 6)
            self.assertIs(fp["must_pass"], True)
            for key in ("property", "counterexample_meaning", "sby", "fallback", "reset"):
                self.assertTrue(str(fp.get(key, "")).strip(), f"{fp['id']} missing {key}")
            self.assertTrue(fp.get("assumptions"), f"{fp['id']} missing assumptions")


class TestEvidence(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vplan = load("vplan.yaml")
        cls.signoff = load("signoff.yaml")
        cls.manifest = load("manifest.yaml")
        cls.features = cls.vplan["features"]
        cls.scenarios = cls.vplan["scenarios"]
        cls.hgs = cls.signoff["hard_gates"]

    def test_each_must_pass_feature_and_hard_gate_has_evidence(self) -> None:
        for vf in self.features:
            if vf.get("must_pass") is True:
                self.assertTrue(vf.get("evidence"), f"{vf['id']} has no evidence path")
                for path in vf["evidence"]:
                    self.assertIn("flow/tasks/AXI_LITE_REGFILE/", str(path))
        for hg in self.hgs:
            if hg.get("must_pass") is True:
                self.assertTrue(hg.get("evidence"), f"{hg['id']} has no evidence path")
                for path in hg["evidence"]:
                    s = str(path)
                    self.assertTrue(
                        s.startswith("flow/tasks/AXI_LITE_REGFILE/")
                        or s.startswith("deliver/AXI_LITE_REGFILE/"),
                        f"{hg['id']} evidence outside task/deliver: {s}",
                    )
        for evidence in self.manifest.get("evidence", []):
            self.assertTrue((S4 / evidence["path"]).exists(), f"missing {evidence['path']}")

    def test_per_item_evidence_complete(self) -> None:
        """Every VS/FP must have its own log, and every VF must cite all refs.

        The aggregate full_summary/formal_summary indexes are allowed only as
        aggregate artifacts, never as per-item evidence.
        """
        formal = load("formal.yaml")
        fps = formal["properties"]
        fp_map = {str(p["id"]): p for p in fps}
        vs_expected = {
            s["id"]: f"flow/tasks/AXI_LITE_REGFILE/S6_tb/sim/results/{s['id']}.log"
            for s in self.scenarios
        }
        fp_expected = {
            p["id"]: f"flow/tasks/AXI_LITE_REGFILE/S6_tb/formal/{p['id']}.log"
            for p in fps
        }

        def assert_item_evidence(owner: str, paths: Any, expected: str) -> None:
            self.assertTrue(paths, f"{owner}: missing evidence")
            cleaned = [str(p).split("#", 1)[0] for p in paths]
            self.assertIn(expected, cleaned, f"{owner}: missing {expected}")
            self.assertEqual(len(cleaned), len(set(cleaned)), f"{owner}: duplicate path")
            for path in cleaned:
                self.assertTrue(
                    path.startswith("flow/tasks/AXI_LITE_REGFILE/"),
                    f"{owner}: path outside task tree: {path}",
                )
                self.assertFalse(
                    path.endswith("full_summary.log")
                    or path.endswith("formal_summary.log"),
                    f"{owner}: aggregate summary used as per-item evidence",
                )

        for scenario in self.scenarios:
            sid = str(scenario["id"])
            assert_item_evidence(sid, scenario.get("evidence"), vs_expected[sid])
        for fp in fps:
            pid = str(fp["id"])
            assert_item_evidence(pid, fp.get("evidence"), fp_expected[pid])

        self.assertTrue(
            any(
                str(p).split("#", 1)[0].endswith("reference_functions_review.md")
                for p in fp_map["FP-026"]["evidence"]
            ),
            "FP-026 missing reference_functions_review.md",
        )
        self.assertTrue(
            any(
                str(p).split("#", 1)[0].endswith("monitor_independence_review.md")
                for p in fp_map["FP-009"]["evidence"]
            ),
            "FP-009 missing monitor_independence_review.md",
        )

        links = 0
        for vf in self.features:
            vid = str(vf["id"])
            cleaned = [str(p).split("#", 1)[0] for p in vf.get("evidence", [])]
            self.assertTrue(cleaned, f"{vid}: no evidence")
            self.assertEqual(len(cleaned), len(set(cleaned)), f"{vid}: duplicate evidence")
            for path in cleaned:
                self.assertTrue(
                    path.startswith("flow/tasks/AXI_LITE_REGFILE/"),
                    f"{vid}: path outside task tree: {path}",
                )
                self.assertFalse(
                    path.endswith("full_summary.log")
                    or path.endswith("formal_summary.log"),
                    f"{vid}: aggregate summary used as VF evidence",
                )
            for ref in vf.get("scenarios", []) or []:
                self.assertIn(vs_expected[ref], cleaned, f"{vid}: missing {ref} log")
            for ref in vf.get("formal_properties", []) or []:
                self.assertIn(fp_expected[ref], cleaned, f"{vid}: missing {ref} log")
            links += len(cleaned)
        self.assertEqual(links, 96, "VF evidence link count changed")
        self.assertEqual(
            sum(
                1
                for s in self.scenarios
                if any(
                    str(p).split("#", 1)[0].endswith(f"/{s['id']}.log")
                    for p in s.get("evidence", []) or []
                )
            ),
            45,
        )
        self.assertEqual(
            sum(
                1
                for p in fps
                if any(
                    str(e).split("#", 1)[0].endswith(f"/{p['id']}.log")
                    for e in p.get("evidence", []) or []
                )
            ),
            30,
        )


class TestFormalQuality(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.formal = load("formal.yaml")
        cls.props = {p["id"]: p for p in cls.formal["properties"]}

    def test_modes_and_depths(self) -> None:
        self.assertEqual(len(self.props), 30)
        bmc = {pid for pid, p in self.props.items() if p["mode"] == "bmc"}
        prove = {pid for pid, p in self.props.items() if p["mode"] == "prove"}
        self.assertEqual(bmc, {"FP-016", "FP-017", "FP-029"})
        self.assertEqual(len(prove), 27)
        for pid, p in self.props.items():
            expected_mode = "mode prove" if p["mode"] == "prove" else "mode bmc"
            self.assertIn(expected_mode, p["sby"], f"{pid} sby/mode mismatch")
            self.assertGreaterEqual(p["depth"], 6)
            self.assertLessEqual(p["depth"], 16)

    def test_no_preapproved_waiver_or_downgrade(self) -> None:
        self.assertEqual(self.formal.get("waivers"), [])
        self.assertEqual(load("coverage.yaml").get("waivers"), [])
        self.assertEqual(load("signoff.yaml")["coverage_closure"].get("waivers"), [])
        policy = str(self.formal.get("downgrade_policy", ""))
        self.assertIn("G3", policy)
        self.assertIn("ACCEPT", policy)
        self.assertIn("agent 不得自行批准", policy)

    def test_2cycle_core_properties(self) -> None:
        joined = "\n".join(str(p["property"]) for p in self.props.values())
        for needle in (
            "bvalid", "rvalid", "##1", "##2", "bvalid_d1_q", "rvalid_s1_q",
            "rd_valid", "wr_busy_q", "rd_busy_q",
        ):
            self.assertIn(needle, joined, f"formal plan missing {needle}")

    def test_irq_error_and_reset_properties(self) -> None:
        joined = "\n".join(str(p["property"]) for p in self.props.values())
        for needle in (
            "irq_rising", "irq_clear", "irq_status_q", "irq_enable_q", "irq_o",
            "armed_q", "ff2_q", "wr_mapped", "wr_ro", "DECERR", "SLVERR",
            "arst_ni", "rst_n", "q1_q",
        ):
            self.assertIn(needle, joined, f"formal plan missing {needle}")

    def test_prior_findings_fixed(self) -> None:
        """Assert the specific prior FAIL findings are now implemented."""
        p20 = str(self.props["FP-020"]["property"])
        p23 = str(self.props["FP-023"]["property"])
        p27 = str(self.props["FP-027"]["property"])
        p26 = self.props["FP-026"]
        p09 = self.props["FP-009"]

        self.assertRegex(
            p20,
            r"armed_q\[i\]\s*\|=>\s*armed_q\[i\]",
            "FP-020 missing armed stickiness",
        )
        self.assertRegex(
            p23,
            r"\$rose\(arst_ni\)[\s\S]*##1\s*\(\s*!rst_n",
            "FP-023 missing first-edge !rst_n assertion",
        )
        self.assertRegex(
            p27,
            r"rresp\s*==\s*2'b00\s*\|\|\s*rresp\s*==\s*2'b11",
            "FP-027 missing OKAY/DECERR-only read-response assertion",
        )
        self.assertIn("reference_function_policy", self.formal)
        self.assertTrue(
            str(p26.get("reference_function_policy", "")).strip(),
            "FP-026 missing reference-function policy",
        )
        self.assertIn("monitor_independence", p09)
        self.assertIn(
            "monitor_independence_review.md",
            " ".join(str(p) for p in p09.get("evidence", [])),
        )

        # The only remaining observations are review gates, not missing plan
        # content: the reference-function and monitor-independence reviews must
        # be produced and signed off in S6/S8.
        print("\nREMAINING REVIEW GATES")
        print("  - FP-026 reference_functions_review.md must be produced and reviewed in S6/S8.")
        print("  - FP-009 monitor_independence_review.md must be produced and reviewed in S6/S8.")
        print("  - FP-002/FP-003 remain intentionally redundant READY checks; non-blocking.")


class TestCoverageAndPlan(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.vplan = load("vplan.yaml")
        cls.coverage = load("coverage.yaml")
        cls.signoff = load("signoff.yaml")
        cls.grill = (S4 / "grill.md").read_text(encoding="utf-8")

    def test_cross_coverage_interactions(self) -> None:
        cx_text = yaml.safe_dump(self.coverage["cross_coverpoints"], allow_unicode=True)
        for needle in (
            "awfirst", "wfirst", "concurrent", "b_ready", "r_ready",
            "misaligned", "unmapped", "ro_", "prot0", "prot7",
            "enable0", "enable1", "set_and_clear_same_bit", "assert_at_write_t",
            "assert_at_read_t", "read_t1_no_rvalid", "read_t2_rvalid",
        ):
            self.assertIn(needle, cx_text, f"cross coverage missing {needle}")

    def test_two_cycle_scenarios_and_signoff(self) -> None:
        vp = yaml.safe_dump(self.vplan, allow_unicode=True).lower()
        strings = [
            "side effect at t", "bvalid", "bvalid=1 at t+2", "next write at t+3",
            "rdata sampled at t+1", "rvalid", "rvalid=1 at t+2", "next ar at t+3",
            "no rvalid at t+1 or t+3", "one-cycle", "no alias",
            "read-after-write", "pre-edge",
        ]
        for needle in strings:
            if needle == "no rvalid at t+1 or t+3":
                self.assertRegex(vp, r"no rvalid at t\+1 or\s+t\+3")
            else:
                self.assertIn(needle, vp, f"vplan missing {needle}")
        so = yaml.safe_dump(self.signoff, allow_unicode=True).lower()
        for needle in ("t+1", "t+2", "t+3", "read-after-write", "pre-edge"):
            self.assertIn(needle, so, f"signoff missing {needle}")

    def test_reset_irq_error_plan(self) -> None:
        vp = yaml.safe_dump(self.vplan, allow_unicode=True)
        so = yaml.safe_dump(self.signoff, allow_unicode=True)
        for needle in (
            "VS-003", "VS-004", "VS-006", "VS-007", "VS-041",
            "VS-024", "VS-025", "VS-026", "VS-027", "VS-039",
            "VS-031", "VS-032", "VS-033", "VS-034", "VS-035", "VS-036",
            "VS-037", "VS-038",
        ):
            self.assertIn(needle, vp, f"vplan missing scenario {needle}")
        for needle in ("HG-010", "HG-011", "HG-012", "HG-013", "HG-014"):
            self.assertIn(needle, so, f"signoff missing {needle}")

    def test_grill_substance(self) -> None:
        rows = [
            line for line in self.grill.splitlines() if line.startswith("| GQ-S4-")
        ]
        self.assertEqual(len(rows), 28)
        for row in rows:
            cells = [c.strip() for c in row.strip().strip("|").split("|")]
            self.assertGreaterEqual(len(cells), 6)
            self.assertEqual(cells[-2].lower(), "resolved", f"unresolved: {cells[0]}")
        for topic in (
            "2-cycle", "read-after-write", "W1C", "arming", "must-pass",
            "evidence", "waiver", "4 核", "3 GB", "off-by-one", "T+3",
            "高穿复位", "set-wins", "PROT", "ENABLE",
        ):
            self.assertIn(topic, self.grill, f"grill missing {topic}")
        gq01 = next(row for row in rows if row.startswith("| GQ-S4-01"))
        for token in ("VS-018", "FP-011", "FP-012", "9 条", "per-item"):
            self.assertIn(token, gq01, f"GQ-S4-01 missing {token}")

    def test_formal_budget_consistent(self) -> None:
        formal = load("formal.yaml")
        signoff = load("signoff.yaml")
        vplan = load("vplan.yaml")
        tool_budget = str(formal["toolchain"]["budget"])
        self.assertIn("120 s", tool_budget)
        self.assertIn("60 分钟", tool_budget)
        full_budget = str(signoff["regression"]["tiers"]["full"]["budget"])
        self.assertIn("60 分钟", full_budget)
        self.assertIn("1 小时 35", full_budget)
        self.assertIn("25 分钟", full_budget)
        self.assertEqual(signoff["formal_closure"]["per_proof_budget_s"], 120)
        self.assertEqual(signoff["formal_closure"]["tier_budget_min"], 60)
        self.assertIn("120 s", str(signoff["regression"]["budget_note"]))
        self.assertIn("60 分钟", str(signoff["regression"]["budget_note"]))
        self.assertIn("120 s", str(signoff["residual_risks"][-1]["text"]))
        self.assertIn("60 分钟", str(signoff["residual_risks"][-1]["text"]))
        vfull = str(vplan["regression"]["tiers"]["full"]["budget"])
        self.assertIn("60 分钟", vfull)
        self.assertIn("1 小时 35", vfull)
        self.assertEqual(30 * 120, 60 * 60, "30 proofs x 120 s must equal 60 min")

    def test_hard_gates_measurable(self) -> None:
        hgs = self.signoff["hard_gates"]
        self.assertEqual(len(hgs), 16)
        for hg in hgs:
            for key in ("id", "name", "criterion", "measurement", "owner", "evidence"):
                self.assertTrue(str(hg.get(key, "")).strip(), f"{hg.get('id')} missing {key}")
            self.assertIs(hg["must_pass"], True)
        hg_text = yaml.safe_dump(hgs, allow_unicode=True)
        for needle in ("0 failures", "0 timeouts", "154", "102", "30 个", "0 errors",
                       "latch", "multi-driver", "undriven", "SHA256SUMS"):
            self.assertIn(needle, hg_text, f"hard gates missing {needle}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
