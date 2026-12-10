"""Independent ACCEPT audit for SPI_MASTER (gate-reviewer, read-only).

Run with:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER/reviews \
      -p 'accept_audit_test.py' -v

This script is reviewer-owned evidence. It reads S0-S8 manifests, S8/S6
evidence, and gates.yaml; it writes nothing outside reviews/__pycache__.
"""

from __future__ import annotations

import hashlib
import re
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[4]
TASK = ROOT / "flow" / "tasks" / "SPI_MASTER"
STAGES = [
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


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class AcceptAudit(unittest.TestCase):
    def test_manifest_outputs_and_inputs(self) -> None:
        print("\n=== independent S0-S8 manifest hash audit ===")
        output_failures: list[str] = []
        input_drift: list[str] = []
        total_out = total_in = 0
        for stage in STAGES:
            stage_dir = TASK / stage
            manifest = load(stage_dir / "manifest.yaml")
            out_ok = out_bad = out_missing = out_nohash = 0
            for item in manifest.get("outputs", []):
                if isinstance(item, str):
                    rel, expected = item, None
                elif isinstance(item, dict):
                    rel, expected = item.get("path"), item.get("sha256")
                else:
                    continue
                if expected is None:
                    out_nohash += 1
                    continue
                target = stage_dir / rel
                total_out += 1
                if not target.is_file():
                    out_missing += 1
                    output_failures.append(f"{stage}: missing output {rel}")
                elif sha256_file(target) == expected:
                    out_ok += 1
                else:
                    out_bad += 1
                    output_failures.append(f"{stage}: output hash mismatch {rel}")
            in_ok = in_bad = in_missing = 0
            for item in manifest.get("inputs", []):
                if not isinstance(item, dict):
                    continue
                rel, expected = item.get("path"), item.get("sha256")
                if expected is None:
                    continue
                target = stage_dir / rel
                total_in += 1
                if not target.exists():
                    in_missing += 1
                    input_drift.append(f"{stage}: missing input snapshot {rel}")
                elif sha256_file(target) == expected:
                    in_ok += 1
                else:
                    in_bad += 1
                    input_drift.append(f"{stage}: input snapshot drifted {rel}")
            print(
                f"{stage:<14} outputs ok={out_ok:<3} bad={out_bad:<3} "
                f"missing={out_missing:<2} no_sha={out_nohash:<2} | "
                f"inputs ok={in_ok:<2} bad={in_bad:<2} missing={in_missing:<2}"
            )
        print(f"TOTAL hashed outputs={total_out} hashed inputs={total_in}")
        if input_drift:
            print("Informational input-snapshot drift (historical, not output integrity):")
            for text in input_drift:
                print("  - " + text)
        self.assertEqual([], output_failures, "manifest output hash audit failed")

    def test_gate_hashes_and_order(self) -> None:
        print("\n=== gate hash and order audit ===")
        gates = load(TASK / "gates.yaml")["gates"]
        expected = {"G1": "S1_spec", "G2": "S3_microarch", "G3": "S4_vplan"}
        failures: list[str] = []
        for gate, stage in expected.items():
            entry = gates[gate]
            actual = sha256_file(TASK / stage / "manifest.yaml")
            ok = entry.get("status") == "approved" and entry.get("manifest_sha256") == actual
            print(
                f"{gate}: status={entry.get('status')} approved_by={entry.get('approved_by')} "
                f"manifest={'MATCH' if entry.get('manifest_sha256') == actual else 'MISMATCH'}"
            )
            if not ok:
                failures.append(f"{gate} record/hash invalid")
        g3 = gates["G3"]
        review_rel = g3.get("review_report")
        review_path = ROOT / review_rel if review_rel else None
        review_ok = (
            review_path is not None
            and review_path.is_file()
            and sha256_file(review_path) == g3.get("review_sha256")
        )
        print(f"G3 review: {'MATCH' if review_ok else 'MISMATCH'} path={review_rel}")
        if not review_ok:
            failures.append("G3 review report hash invalid")
        accept = gates["ACCEPT"]
        print(f"ACCEPT: status={accept.get('status')} approved_by={accept.get('approved_by')}")
        if accept.get("status") != "pending":
            failures.append("ACCEPT is not pending")
        self.assertEqual([], failures, "gate audit failed")

    def test_manifest_questions_and_blockers(self) -> None:
        print("\n=== open question / blocker audit ===")
        failures: list[str] = []
        for stage in STAGES:
            manifest = load(TASK / stage / "manifest.yaml")
            questions = manifest.get("open_questions") or []
            no_human = []
            for question in questions:
                qid = question.get("id")
                status = question.get("status")
                human = question.get("resolved_by") or question.get("waived_by")
                if status == "open":
                    failures.append(f"{stage}: {qid} is still open")
                elif status in {"resolved", "waived"} and not human:
                    no_human.append(qid)
            blockers = manifest.get("blockers") or []
            print(
                f"{stage:<14} questions={len(questions)} "
                f"no_human_field={no_human} blockers={len(blockers)}"
            )
            if blockers:
                failures.append(f"{stage}: {len(blockers)} blocker(s)")
        self.assertEqual([], failures, "open question/blocker audit failed")

    def test_raw_evidence_counts(self) -> None:
        print("\n=== raw evidence count cross-check ===")
        ev = TASK / "S8_signoff" / "evidence"
        smoke = (ev / "sim_smoke" / "smoke.log").read_text(encoding="utf-8")
        full = (ev / "sim_full" / "full.log").read_text(encoding="utf-8")
        formal = (ev / "formal_rerun.log").read_text(encoding="utf-8")
        func = (TASK / "S6_tb" / "sim" / "results" / "coverage_functional.txt").read_text(
            encoding="utf-8"
        )
        cross = (TASK / "S6_tb" / "sim" / "results" / "coverage_cross.txt").read_text(
            encoding="utf-8"
        )
        line_toggle = (ev / "coverage" / "coverage_line_toggle.txt").read_text(encoding="utf-8")
        assertions = (TASK / "S6_tb" / "sim" / "results" / "assertions.log").read_text(
            encoding="utf-8"
        )

        smoke_seeds = len(re.findall(r"TESTS=7 PASS=7 FAIL=0 SKIP=0", smoke))
        directed = re.search(r"TESTS=38 PASS=38 FAIL=0 SKIP=0", full)
        seed_pass = len(re.findall(r"^PASS seed \d+$", full, re.MULTILINE))
        full_pass = re.findall(r"^FULL: PASS.*$", full, re.MULTILINE)
        formal_pass = len(re.findall(r"^== FP-.*\.sby: pass$", formal, re.MULTILINE))
        func_hit = len(re.findall(r": hit$", func, re.MULTILINE))
        cross_hit = len(re.findall(r": hit$", cross, re.MULTILINE))
        cross_waived = len(re.findall(r": waived$", cross, re.MULTILINE))
        line_match = re.search(r"line\s*:\s*([0-9.]+)% \(\s*(\d+)/\s*(\d+)\)", line_toggle)
        toggle_match = re.search(r"toggle\s*:\s*([0-9.]+)% \(\s*(\d+)/\s*(\d+)\)", line_toggle)
        assertion_errors = len(re.findall(r"AssertionError", assertions))
        declared_assertion_errors = re.search(
            r"AssertionError occurrences:\s*(\d+)", assertions
        )
        declared_failure_markers = re.search(
            r"Test failure-marker occurrences:\s*(\d+)", assertions
        )

        print(f"smoke seeds with 7/7 pass: {smoke_seeds}")
        print(f"full directed 38/38: {'yes' if directed else 'no'}")
        print(f"full seed PASS lines: {seed_pass}")
        print(f"full combined PASS lines: {len(full_pass)}")
        print(f"formal '== FP-*.sby: pass' lines: {formal_pass}")
        print(f"functional bins hit: {func_hit}")
        print(f"cross bins hit/waived: {cross_hit}/{cross_waived}")
        print(f"line coverage: {line_match.groups() if line_match else 'missing'}")
        print(f"toggle coverage: {toggle_match.groups() if toggle_match else 'missing'}")
        print(f"assertion inventory 'AssertionError' mentions: {assertion_errors}")
        print(
            "assertion inventory declared counts: "
            f"AssertionError={declared_assertion_errors.group(1) if declared_assertion_errors else 'missing'} "
            f"failure_markers={declared_failure_markers.group(1) if declared_failure_markers else 'missing'}"
        )

        self.assertEqual(10, smoke_seeds, "smoke seed count != 10")
        self.assertIsNotNone(directed, "full directed 38/38 missing")
        self.assertEqual(120, seed_pass, "full seed PASS count != 120")
        self.assertEqual(1, len(full_pass), "combined FULL: PASS missing")
        self.assertEqual(24, formal_pass, "formal pass count != 24")
        self.assertEqual(217, func_hit, "functional hit count != 217")
        self.assertEqual(102, cross_hit, "cross hit count != 102")
        self.assertEqual(2, cross_waived, "cross waived count != 2")
        self.assertIsNotNone(line_match, "line coverage missing")
        self.assertIsNotNone(toggle_match, "toggle coverage missing")
        self.assertGreaterEqual(float(line_match.group(1)), 95.0)
        self.assertGreaterEqual(float(toggle_match.group(1)), 85.0)
        self.assertIsNotNone(declared_assertion_errors, "assertion count line missing")
        self.assertIsNotNone(declared_failure_markers, "failure-marker count line missing")
        self.assertEqual("0", declared_assertion_errors.group(1))
        self.assertEqual("0", declared_failure_markers.group(1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
