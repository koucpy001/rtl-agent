#!/usr/bin/env python3
"""Deterministic consistency check for the AXI_LITE_REGFILE S4 plan.

Checks traceability, ID uniqueness, bin arithmetic, formal/signoff counts,
evidence-path syntax, and grill closure.  It does not need the RTL or TB.

Usage:
    python3 check_plan.py [--log plan_check.log]
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path
from typing import Any

import yaml

HERE = Path(__file__).resolve().parent
STAGE = HERE.parent
TASK_ROOT = STAGE.parent

F_RE = re.compile(r"^F-\d{3}$")
ID_RE = re.compile(r"^(VF|VS|VC|CX|FP|HG)-\d{3}$")
PATH_RE = re.compile(r"^(flow/tasks/AXI_LITE_REGFILE/|deliver/AXI_LITE_REGFILE/|\.\./)[A-Za-z0-9_./#-]+$")

FEATURE_METHODS = {"directed", "random", "assertion", "formal", "analysis"}
SCENARIO_KINDS = {"directed", "random", "stress", "error", "reset"}
FP_MODES = {"prove", "bmc", "cover"}
GRILL_OK = {"resolved"}


class Checker:
    def __init__(self) -> None:
        self.errors: list[str] = []
        self.notes: list[str] = []
        self.counts: dict[str, int] = {}

    def fail(self, message: str) -> None:
        self.errors.append(message)

    def load(self, name: str) -> dict[str, Any]:
        path = STAGE / name
        if not path.is_file():
            self.fail(f"missing file: {name}")
            return {}
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            self.fail(f"cannot parse {name}: {exc}")
            return {}
        if not isinstance(data, dict):
            self.fail(f"{name}: top level must be a mapping")
            return {}
        return data

    @staticmethod
    def items(data: dict[str, Any], key: str) -> list[Any]:
        value = data.get(key)
        return value if isinstance(value, list) else []

    def unique(self, label: str, values: list[str]) -> None:
        seen: set[str] = set()
        for value in values:
            if value in seen:
                self.fail(f"duplicate {label}: {value}")
            seen.add(value)
            if not ID_RE.match(value):
                self.fail(f"invalid {label} format: {value}")

    def check_evidence(self, owner: str, paths: list[Any]) -> None:
        if not paths:
            self.fail(f"{owner}: no evidence path")
            return
        for path in paths:
            if not isinstance(path, str) or not path:
                self.fail(f"{owner}: evidence path is not a string")
                continue
            if " " in path or "\\" in path:
                self.fail(f"{owner}: evidence path contains space/backslash: {path}")
            clean = path.split("#", 1)[0]
            if not PATH_RE.match(clean):
                self.fail(f"{owner}: invalid evidence path syntax: {path}")

    @staticmethod
    def clean_path(path: str) -> str:
        return path.split("#", 1)[0]

    def check_item_evidence(
        self, owner: str, paths: Any, expected: str | None
    ) -> list[str]:
        """Validate per-item VS/FP evidence or a VF's aggregated list."""
        if not isinstance(paths, list) or not paths:
            self.fail(f"{owner}: missing evidence list")
            return []
        cleaned: list[str] = []
        for path in paths:
            if not isinstance(path, str) or not path:
                self.fail(f"{owner}: evidence path is not a string")
                continue
            if " " in path or "\\" in path:
                self.fail(f"{owner}: evidence path contains space/backslash: {path}")
            clean = self.clean_path(path)
            if not clean.startswith("flow/tasks/AXI_LITE_REGFILE/"):
                self.fail(f"{owner}: evidence path not under the task tree: {path}")
            if clean.endswith("full_summary.log") or clean.endswith("formal_summary.log"):
                self.fail(f"{owner}: aggregate summary cannot be per-item evidence: {path}")
            cleaned.append(clean)
        if len(set(cleaned)) != len(cleaned):
            self.fail(f"{owner}: duplicate evidence path")
        if expected is not None and expected not in cleaned:
            self.fail(f"{owner}: missing required per-item evidence {expected}")
        return cleaned

    def run(self) -> None:
        vplan = self.load("vplan.yaml")
        coverage = self.load("coverage.yaml")
        formal = self.load("formal.yaml")
        signoff = self.load("signoff.yaml")
        grill = (STAGE / "grill.md")
        if not grill.is_file():
            self.fail("missing grill.md")

        features = [f for f in self.items(vplan, "features") if isinstance(f, dict)]
        scenarios = [s for s in self.items(vplan, "scenarios") if isinstance(s, dict)]
        vcs = [c for c in self.items(coverage, "functional_coverpoints") if isinstance(c, dict)]
        cxs = [c for c in self.items(coverage, "cross_coverpoints") if isinstance(c, dict)]
        fps = [p for p in self.items(formal, "properties") if isinstance(p, dict)]
        hgs = [g for g in self.items(signoff, "hard_gates") if isinstance(g, dict)]

        f_ids = [str(f.get("id", "")) for f in features]
        s_ids = [str(s.get("id", "")) for s in scenarios]
        vc_ids = [str(c.get("id", "")) for c in vcs]
        cx_ids = [str(c.get("id", "")) for c in cxs]
        fp_ids = [str(p.get("id", "")) for p in fps]
        hg_ids = [str(g.get("id", "")) for g in hgs]

        self.unique("VF id", f_ids)
        self.unique("VS id", s_ids)
        self.unique("VC id", vc_ids)
        self.unique("CX id", cx_ids)
        self.unique("FP id", fp_ids)
        self.unique("HG id", hg_ids)

        expected_f = {f"F-{n:03d}" for n in range(1, 58)}
        mapped_f: set[str] = set()
        vf_set = set(f_ids)
        vs_paths = {
            sid: f"flow/tasks/AXI_LITE_REGFILE/S6_tb/sim/results/{sid}.log"
            for sid in s_ids
        }
        fp_paths = {
            fid: f"flow/tasks/AXI_LITE_REGFILE/S6_tb/formal/{fid}.log"
            for fid in fp_ids
        }

        for feature in features:
            fid = str(feature.get("id", ""))
            reqs = []
            primary = feature.get("requirement")
            if isinstance(primary, str):
                reqs.append(primary)
            extra = feature.get("requirements")
            if isinstance(extra, list):
                reqs.extend(str(x) for x in extra)
            if not reqs:
                self.fail(f"{fid}: no requirement/requirements")
            for req in reqs:
                if not F_RE.match(req):
                    self.fail(f"{fid}: invalid requirement id {req}")
                mapped_f.add(req)
            if feature.get("method") not in FEATURE_METHODS:
                self.fail(f"{fid}: invalid method {feature.get('method')!r}")
            if feature.get("must_pass") is not True:
                self.fail(f"{fid}: must_pass is not true")
            support = feature.get("supporting_methods", [])
            if support is not None and not isinstance(support, list):
                self.fail(f"{fid}: supporting_methods must be a list")
            scenario_refs = feature.get("scenarios")
            fp_refs = feature.get("formal_properties")
            if not scenario_refs and not fp_refs:
                self.fail(f"{fid}: has neither scenarios nor formal_properties")
            if scenario_refs is not None and not isinstance(scenario_refs, list):
                self.fail(f"{fid}: scenarios must be a list")
            if fp_refs is not None and not isinstance(fp_refs, list):
                self.fail(f"{fid}: formal_properties must be a list")
            evidence = self.check_item_evidence(fid, feature.get("evidence"), None)
            referenced: list[str] = []
            for ref in scenario_refs or []:
                if ref in vs_paths:
                    referenced.append(vs_paths[ref])
            for ref in fp_refs or []:
                if ref in fp_paths:
                    referenced.append(fp_paths[ref])
            for ref in referenced:
                if ref not in evidence:
                    self.fail(f"{fid}: evidence is missing referenced item {ref}")

        missing = sorted(expected_f - mapped_f)
        if missing:
            self.fail("unmapped requirements: " + ", ".join(missing))
        unknown = sorted(mapped_f - expected_f)
        if unknown:
            self.fail("unknown requirements: " + ", ".join(unknown))

        scenario_set = set(s_ids)
        for scenario in scenarios:
            sid = str(scenario.get("id", ""))
            if scenario.get("feature") not in vf_set:
                self.fail(f"{sid}: unknown feature {scenario.get('feature')!r}")
            if scenario.get("kind") not in SCENARIO_KINDS:
                self.fail(f"{sid}: invalid kind {scenario.get('kind')!r}")
            for field in ("description", "expected", "pass_criteria"):
                if not isinstance(scenario.get(field), str) or not scenario.get(field):
                    self.fail(f"{sid}: missing {field}")
            if scenario.get("must_pass") is not True:
                self.fail(f"{sid}: must_pass is not true")
            if "seed" not in scenario:
                self.fail(f"{sid}: missing seed field")
            self.check_item_evidence(sid, scenario.get("evidence"), vs_paths[sid])

        for feature in features:
            fid = str(feature.get("id", ""))
            for ref in feature.get("scenarios", []) or []:
                if ref not in scenario_set:
                    self.fail(f"{fid}: references unknown scenario {ref}")
            for ref in feature.get("formal_properties", []) or []:
                if ref not in set(fp_ids):
                    self.fail(f"{fid}: references unknown formal property {ref}")

        fp_set = set(fp_ids)
        for prop in fps:
            pid = str(prop.get("id", ""))
            if prop.get("verifies") not in vf_set:
                self.fail(f"{pid}: unknown verifies feature {prop.get('verifies')!r}")
            reqs = prop.get("requirements")
            if not isinstance(reqs, list) or not reqs:
                self.fail(f"{pid}: missing requirements list")
            else:
                for req in reqs:
                    if req not in expected_f:
                        self.fail(f"{pid}: unknown requirement {req}")
            if prop.get("mode") not in FP_MODES:
                self.fail(f"{pid}: invalid mode {prop.get('mode')!r}")
            depth = prop.get("depth")
            if not isinstance(depth, int) or depth < 6:
                self.fail(f"{pid}: invalid depth {depth!r}")
            for field in ("property", "counterexample_meaning", "sby", "fallback", "reset"):
                if not isinstance(prop.get(field), str) or not prop.get(field):
                    self.fail(f"{pid}: missing {field}")
            assumptions = prop.get("assumptions")
            if not isinstance(assumptions, list) or not assumptions:
                self.fail(f"{pid}: missing assumptions")
            if prop.get("must_pass") is not True:
                self.fail(f"{pid}: must_pass is not true")
            fp_ev = self.check_item_evidence(pid, prop.get("evidence"), fp_paths[pid])
            if pid == "FP-026" and not any(
                p.endswith("reference_functions_review.md") for p in fp_ev
            ):
                self.fail("FP-026: missing reference_functions_review.md evidence")
            if pid == "FP-009" and not any(
                p.endswith("monitor_independence_review.md") for p in fp_ev
            ):
                self.fail("FP-009: missing monitor_independence_review.md evidence")

        vf_has_fp = {
            str(f.get("id", ""))
            for f in features
            if isinstance(f.get("formal_properties"), list) and f.get("formal_properties")
        }
        # Every FP must be reachable from at least one VF.
        referenced_fps: set[str] = set()
        for feature in features:
            referenced_fps.update(feature.get("formal_properties", []) or [])
        orphan_fps = sorted(fp_set - referenced_fps)
        if orphan_fps:
            self.fail("formal properties not referenced by any VF: " + ", ".join(orphan_fps))
        # Every VF with FPs must be in vf_has_fp; sanity on set construction.
        if len(vf_has_fp) != len([f for f in features if f.get("formal_properties")]):
            self.fail("VF formal_properties consistency error")

        total_functional_bins = 0
        for vc in vcs:
            vid = str(vc.get("id", ""))
            if vc.get("feature") not in vf_set:
                self.fail(f"{vid}: unknown feature {vc.get('feature')!r}")
            req = vc.get("requirements")
            if not isinstance(req, list) or not req:
                self.fail(f"{vid}: missing requirements")
            elif any(r not in expected_f for r in req):
                self.fail(f"{vid}: unknown requirement")
            bins = vc.get("bins")
            if not isinstance(bins, list) or not bins:
                self.fail(f"{vid}: bins must be a non-empty list")
                continue
            if len(set(map(str, bins))) != len(bins):
                self.fail(f"{vid}: duplicate bins")
            total_functional_bins += len(bins)
            target = str(vc.get("target", ""))
            if target != f"{len(bins)} of {len(bins)}":
                self.fail(f"{vid}: target {target!r} does not match {len(bins)} bins")
            if vc.get("must_close") is not True:
                self.fail(f"{vid}: must_close is not true")

        total_cross_bins = 0
        for cx in cxs:
            cid = str(cx.get("id", ""))
            feats = cx.get("features")
            if not isinstance(feats, list) or not feats:
                self.fail(f"{cid}: missing features list")
            elif any(f not in vf_set for f in feats):
                self.fail(f"{cid}: unknown feature in features")
            reqs = cx.get("requirements")
            if not isinstance(reqs, list) or not reqs:
                self.fail(f"{cid}: missing requirements")
            elif any(r not in expected_f for r in reqs):
                self.fail(f"{cid}: unknown requirement")
            declared = cx.get("bins")
            blist = cx.get("bin_list")
            if not isinstance(declared, int) or declared < 1:
                self.fail(f"{cid}: bins must be a positive integer")
                continue
            if not isinstance(blist, list) or not blist:
                self.fail(f"{cid}: bin_list must be a non-empty list")
                continue
            if len(blist) != declared:
                self.fail(f"{cid}: bin_list has {len(blist)} bins, declared {declared}")
            if len(set(map(str, blist))) != len(blist):
                self.fail(f"{cid}: duplicate cross bins")
            total_cross_bins += declared
            target = str(cx.get("target", ""))
            if target != f"{declared} of {declared}":
                self.fail(f"{cid}: target {target!r} does not match {declared}")
            if cx.get("must_close") is not True:
                self.fail(f"{cid}: must_close is not true")
            if not isinstance(cx.get("hypothesis"), str) or not cx.get("hypothesis"):
                self.fail(f"{cid}: missing hypothesis")

        summary = coverage.get("summary") if isinstance(coverage.get("summary"), dict) else {}
        expected_summary = {
            "functional_coverpoints": len(vcs),
            "functional_bins": total_functional_bins,
            "cross_coverpoints": len(cxs),
            "cross_bins": total_cross_bins,
            "total_bins": total_functional_bins + total_cross_bins,
        }
        for key, value in expected_summary.items():
            if summary.get(key) != value:
                self.fail(f"coverage.summary.{key}={summary.get(key)!r}, computed {value}")

        code_cov = coverage.get("code_coverage") if isinstance(coverage.get("code_coverage"), dict) else {}
        if code_cov.get("line") != ">= 95%":
            self.fail("code_coverage.line must be '>= 95%'")
        if code_cov.get("toggle") != ">= 85%":
            self.fail("code_coverage.toggle must be '>= 85%'")
        branch_text = str(code_cov.get("branch", ""))
        if "report" not in branch_text.lower() and "只报告" not in branch_text:
            self.fail("code_coverage.branch must be report-only")
        if coverage.get("waivers") not in ([], None):
            self.fail("coverage.waivers must be empty at G3 (no pre-approved waiver)")

        # Evidence-index policy must be explicit and per-item authoritative.
        ev_policy = vplan.get("evidence_policy")
        if not isinstance(ev_policy, dict):
            self.fail("vplan.evidence_policy is missing")
        else:
            for key in ("per_item_authoritative", "aggregate_indexes", "vf_rule"):
                if not isinstance(ev_policy.get(key), str) or not ev_policy.get(key):
                    self.fail(f"vplan.evidence_policy.{key} is missing")
            blob = " ".join(str(v) for v in ev_policy.values())
            for token in ("VS-xxx.log", "FP-xxx.log", "full_summary.log", "formal_summary.log"):
                if token not in blob:
                    self.fail(f"vplan.evidence_policy does not mention {token}")

        # Formal-side counts and evidence policy.
        formal_counts = formal.get("counts") if isinstance(formal.get("counts"), dict) else {}
        if formal_counts.get("properties") != len(fps):
            self.fail(f"formal.counts.properties={formal_counts.get('properties')!r}, computed {len(fps)}")
        if formal_counts.get("must_pass") != sum(1 for p in fps if p.get("must_pass") is True):
            self.fail("formal.counts.must_pass mismatch")
        if formal.get("waivers") not in ([], None):
            self.fail("formal.waivers must be empty at G3")

        ev_index = formal.get("evidence_index")
        if not isinstance(ev_index, dict) or not isinstance(ev_index.get("per_item"), str):
            self.fail("formal.evidence_index.per_item is missing")
        ref_policy = formal.get("reference_function_policy")
        if not isinstance(ref_policy, dict):
            self.fail("formal.reference_function_policy is missing")
        else:
            for key in ("source", "independence", "review_evidence"):
                if not isinstance(ref_policy.get(key), str) or not ref_policy.get(key):
                    self.fail(f"formal.reference_function_policy.{key} is missing")
        tool_budget = str(
            (formal.get("toolchain") or {}).get("budget", "")
            if isinstance(formal.get("toolchain"), dict)
            else ""
        )
        for token in ("120 s", "60 分钟"):
            if token not in tool_budget:
                self.fail(f"formal.toolchain.budget must mention {token}")

        # Signoff hard gates and counts.
        for hg in hgs:
            hid = str(hg.get("id", ""))
            for field in ("name", "criterion", "measurement", "owner"):
                if not isinstance(hg.get(field), str) or not hg.get(field):
                    self.fail(f"{hid}: missing {field}")
            if hg.get("must_pass") is not True:
                self.fail(f"{hid}: must_pass is not true")
            self.check_evidence(hid, hg.get("evidence"))

        so_counts = signoff.get("counts") if isinstance(signoff.get("counts"), dict) else {}
        expected_signoff = {
            "requirements": 57,
            "features": len(features),
            "scenarios": len(scenarios),
            "functional_coverpoints": len(vcs),
            "functional_bins": total_functional_bins,
            "cross_coverpoints": len(cxs),
            "cross_bins": total_cross_bins,
            "formal_properties": len(fps),
            "hard_gates": len(hgs),
        }
        for key, value in expected_signoff.items():
            if so_counts.get(key) != value:
                self.fail(f"signoff.counts.{key}={so_counts.get(key)!r}, computed {value}")
        if so_counts.get("requirements") != len(expected_f):
            self.fail("signoff.counts.requirements must be 57")

        vplan_counts = vplan.get("counts") if isinstance(vplan.get("counts"), dict) else {}
        if vplan_counts:
            if vplan_counts.get("features") != len(features):
                self.fail("vplan.counts.features mismatch")
            if vplan_counts.get("scenarios") != len(scenarios):
                self.fail("vplan.counts.scenarios mismatch")
            if vplan_counts.get("formal_properties") != len(fps):
                self.fail("vplan.counts.formal_properties mismatch")
            if vplan_counts.get("requirements") != 57:
                self.fail("vplan.counts.requirements mismatch")

        # Regression tiers and seeds.
        regression = signoff.get("regression") if isinstance(signoff.get("regression"), dict) else {}
        tiers = regression.get("tiers") if isinstance(regression.get("tiers"), dict) else {}
        for tier in ("smoke", "full"):
            if not isinstance(tiers.get(tier), dict):
                self.fail(f"signoff.regression.tiers.{tier} missing")
                continue
            if not isinstance(tiers[tier].get("content"), str) or not tiers[tier]["content"]:
                self.fail(f"signoff.regression.tiers.{tier}.content missing")
            if not isinstance(tiers[tier].get("budget"), str) or not tiers[tier]["budget"]:
                self.fail(f"signoff.regression.tiers.{tier}.budget missing")
        if "10" not in str(tiers.get("smoke", {}).get("content", "")):
            self.fail("smoke tier does not mention 10 seeds")
        if "120" not in str(tiers.get("full", {}).get("content", "")) and "100+" not in str(
            tiers.get("full", {}).get("content", "")
        ):
            self.fail("full tier does not mention 120 or 100+ seeds")
        seeds = regression.get("seeds") if isinstance(regression.get("seeds"), dict) else {}
        if seeds.get("smoke") != "1..10（10 个）":
            self.fail("unexpected smoke seed range")
        if seeds.get("full") != "1001..1120（120 个）；每个 seed 跑全部 random 场景。":
            self.fail("unexpected full seed range")
        full_budget = str(tiers.get("full", {}).get("budget", ""))
        for token in ("60 分钟", "1 小时 35"):
            if token not in full_budget:
                self.fail(f"full tier budget must mention {token}")
        budget_note = str(regression.get("budget_note", ""))
        for token in ("120 s", "60 分钟"):
            if token not in budget_note:
                self.fail(f"regression.budget_note must mention {token}")

        # Waiver policy must stay non-pre-approved.
        closure = signoff.get("coverage_closure") if isinstance(signoff.get("coverage_closure"), dict) else {}
        if closure.get("waivers") not in ([], None):
            self.fail("signoff.coverage_closure.waivers must be empty at G3")
        if "open" not in str(closure.get("waiver_policy", "")):
            self.fail("waiver policy must keep unresolved waivers open")

        formal_closure = (
            signoff.get("formal_closure")
            if isinstance(signoff.get("formal_closure"), dict)
            else {}
        )
        if formal_closure.get("per_proof_budget_s") != 120:
            self.fail("signoff.formal_closure.per_proof_budget_s must be 120")
        if formal_closure.get("tier_budget_min") != 60:
            self.fail("signoff.formal_closure.tier_budget_min must be 60")
        for key in ("reference_functions", "monitor_independence", "evidence_index"):
            if not isinstance(formal_closure.get(key), str) or not formal_closure.get(key):
                self.fail(f"signoff.formal_closure.{key} is missing")
        risk_ids = {
            str(r.get("id", "")): r
            for r in self.items(signoff, "residual_risks")
            if isinstance(r, dict)
        }
        r006 = risk_ids.get("R-006")
        if not isinstance(r006, dict):
            self.fail("signoff.residual_risks R-006 is missing")
        else:
            text = str(r006.get("text", ""))
            for token in ("120 s", "60 分钟"):
                if token not in text:
                    self.fail(f"R-006 must mention {token}")

        # Grill closure.
        question_ids: list[str] = []
        statuses: list[str] = []
        gq01_text = ""
        if grill.is_file():
            for line in grill.read_text(encoding="utf-8").splitlines():
                if not line.startswith("| GQ-S4-"):
                    continue
                cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
                if len(cells) < 6:
                    self.fail(f"grill row has too few columns: {line[:80]}")
                    continue
                question_ids.append(cells[0])
                # Status/owner are always the last two cells; escaped `\|` may
                # still split inside a formula, so do not use a fixed index.
                statuses.append(cells[-2].lower())
                if cells[0] == "GQ-S4-01":
                    gq01_text = " ".join(cells)
        if len(question_ids) < 20:
            self.fail(f"grill has {len(question_ids)} GQ-S4 rows, need at least 20")
        if len(set(question_ids)) != len(question_ids):
            self.fail("duplicate GQ-S4 ids")
        for qid, status in zip(question_ids, statuses):
            if status not in GRILL_OK:
                self.fail(f"{qid}: unresolved grill status {status!r}")
        for token in ("VS-018", "FP-011", "FP-012"):
            if token not in gq01_text:
                self.fail(f"GQ-S4-01 must mention {token} after the evidence-index fix")

        self.counts = {
            "requirements": len(expected_f),
            "features": len(features),
            "scenarios": len(scenarios),
            "functional_coverpoints": len(vcs),
            "functional_bins": total_functional_bins,
            "cross_coverpoints": len(cxs),
            "cross_bins": total_cross_bins,
            "formal_properties": len(fps),
            "hard_gates": len(hgs),
            "grill_questions": len(question_ids),
            "vs_evidence": len(s_ids),
            "fp_evidence": len(fp_ids),
            "vf_evidence_links": sum(
                len(f.get("evidence", [])) for f in features if isinstance(f.get("evidence"), list)
            ),
        }

    def report(self) -> str:
        lines: list[str] = []
        lines.append("AXI_LITE_REGFILE S4 plan check")
        lines.append("stage: flow/tasks/AXI_LITE_REGFILE/S4_vplan")
        lines.append("inputs: vplan.yaml coverage.yaml formal.yaml signoff.yaml grill.md")
        lines.append("")
        labels = [
            ("requirements", "F"),
            ("features", "VF"),
            ("scenarios", "VS"),
            ("functional_coverpoints", "VC"),
            ("functional_bins", "functional bins"),
            ("cross_coverpoints", "CX"),
            ("cross_bins", "cross bins"),
            ("formal_properties", "FP"),
            ("hard_gates", "HG"),
            ("grill_questions", "GQ-S4"),
            ("vs_evidence", "VS per-item evidence"),
            ("fp_evidence", "FP per-item evidence"),
            ("vf_evidence_links", "VF evidence links"),
        ]
        for key, label in labels:
            lines.append(f"count.{key}: {self.counts.get(key, 0)}")
        lines.append("")
        if self.errors:
            lines.append(f"FAIL: {len(self.errors)} error(s)")
            for error in self.errors:
                lines.append(f"- {error}")
        else:
            lines.append("PASS: all deterministic S4 plan checks")
        return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--log", default=None, help="write the report to this path")
    args = parser.parse_args()

    checker = Checker()
    checker.run()
    report = checker.report()
    sys.stdout.write(report)
    if args.log:
        log_path = Path(args.log)
        if not log_path.is_absolute():
            log_path = HERE / log_path
        log_path.write_text(report, encoding="utf-8")
    return 0 if not checker.errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
