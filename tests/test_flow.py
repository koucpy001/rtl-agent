from __future__ import annotations

import hashlib
import io
import os
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path

from rtlctl.contract import (
    load_yaml,
    manifest_path,
    stage_dir,
    task_dir,
    write_yaml,
)
from rtlctl.gates import approve_gate, inherit_gates, load_gates
from rtlctl.interview import validate_interview
from rtlctl.manifest import validate_task
from rtlctl.review import write_review
from rtlctl.tasks import init_task

S1_FILES = ["spec.md", "regmap.yaml", "model.py", "open_questions.md"]
S3_FILES = ["microarch.md", "fsm.md", "timing.md", "coding_plan.md"]
S4_FILES = ["vplan.yaml", "coverage.yaml", "formal.yaml", "signoff.yaml"]


class FlowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "flow" / "templates").mkdir(parents=True)
        os.environ["RTLCTL_ROOT"] = str(self.root)

    def tearDown(self) -> None:
        os.environ.pop("RTLCTL_ROOT", None)
        self.tmp.cleanup()

    def _ready(self, task: str, stage: str, files: list[str]) -> None:
        interview = task_dir(task, self.root) / "S0_intake" / "interview.md"
        if not interview.exists():
            self._write_interview(task)
        directory = stage_dir(task, stage, self.root)
        entries: list[dict[str, object]] = []
        for name in files:
            target = directory / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if target.suffix:
                target.write_text(f"content of {name}\n", encoding="utf-8")
                digest = hashlib.sha256(target.read_bytes()).hexdigest()
            else:
                target.mkdir(parents=True, exist_ok=True)
                digest = None
            entries.append({"path": name, "sha256": digest})
        path = manifest_path(task, stage, self.root)
        data = load_yaml(path)
        data["status"] = "ready_for_review"
        data["outputs"] = entries
        write_yaml(path, data)

    def _approve(self, task: str, gate: str) -> None:
        approve_gate(
            task,
            gate,
            approved_by="reviewer",
            root=self.root,
            allow_no_review="unit test gate",
        )

    def _init(self, task: str = "SPI_TEST", **kwargs: object) -> Path:
        kwargs.setdefault("doc_language", "zh-CN")
        return init_task(task, root=self.root, **kwargs)  # type: ignore[arg-type]

    def _write_interview(
        self, task: str, status: str = "resolved", count: int = 5
    ) -> Path:
        rows = []
        for index in range(1, count + 1):
            decision = "waived by human" if status == "waived" else f"decision {index}"
            answer = "" if status == "open" else f"answer {index}"
            rows.append(
                f"| DI-{index:03d} | question {index}? | {answer} | {decision} | "
                f"{status} | user | S1 |"
            )
        path = task_dir(task, self.root) / "S0_intake" / "interview.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            "# design interview\n\n"
            "| ID | Question | Answer | Decision | Status | Owner | Affects |\n"
            "|---|---|---|---|---|---|---|\n"
            + "\n".join(rows)
            + "\n",
            encoding="utf-8",
        )
        return path

    def _set_inherits(self, task: str, source: str, gates: list[str]) -> None:
        path = task_dir(task, self.root) / "task.yaml"
        data = load_yaml(path)
        data["inherits"] = [
            {
                "from": source,
                "gates": gates,
                "stages": [
                    {
                        "G1": "S1_spec",
                        "G2": "S3_microarch",
                        "G3": "S4_vplan",
                    }.get(gate, "S8_signoff")
                    for gate in gates
                ],
            }
        ]
        write_yaml(path, data)

    def test_init_and_validate(self) -> None:
        self._init()
        self.assertEqual(validate_task("SPI_TEST", self.root), [])

    def test_init_writes_doc_language_defaults(self) -> None:
        self._init()
        data = load_yaml(task_dir("SPI_TEST", self.root) / "task.yaml")
        self.assertEqual(
            data.get("doc_language"),
            {
                "design": "zh-CN",
                "workflow": "en",
                "code": "en",
                "review": "en",
                "user_facing": "zh-CN",
            },
        )
        readme = (task_dir("SPI_TEST", self.root) / "README.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("gate 顺序", readme)
        self.assertTrue(data["review_policy"]["design_grilling"])
        self.assertTrue(data["review_policy"]["design_interview"])
        self.assertEqual(data["review_policy"]["design_interview_min_questions"], 5)
        self.assertTrue(data["review_policy"]["strict_evidence"])
        self.assertEqual(data["inherits"], [])

    def test_review_requires_grill_record(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)

        _, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "FAIL")
        self.assertTrue(
            any(
                check["check"] == "design grilling record"
                and check["result"] == "FAIL"
                for check in result["checks"]
            )
        )

        (stage_dir("SPI_TEST", "S1_spec", self.root) / "grill.md").write_text(
            "# grill\n", encoding="utf-8"
        )
        _, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "PASS")

    def test_review_requires_design_interview(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        interview = task_dir("SPI_TEST", self.root) / "S0_intake" / "interview.md"
        interview.unlink()

        _, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "FAIL")
        self.assertTrue(
            any(
                check["check"] == "design interview record"
                and check["result"] == "FAIL"
                for check in result["checks"]
            )
        )

        self._write_interview("SPI_TEST")
        (stage_dir("SPI_TEST", "S1_spec", self.root) / "grill.md").write_text(
            "# grill\n", encoding="utf-8"
        )
        _, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "PASS")

    def test_review_rejects_open_design_interview(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        self._write_interview("SPI_TEST", status="open")

        _, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "FAIL")
        detail = next(
            check["detail"]
            for check in result["checks"]
            if check["check"] == "design interview record"
        )
        self.assertIn("must be resolved or waived", detail)

    def test_interview_waiver_needs_human_owner_and_reason(self) -> None:
        self._init()
        path = self._write_interview("SPI_TEST", status="waived", count=1)
        errors = validate_interview(path, min_questions=1)
        self.assertEqual(errors, [])

        path.write_text(
            "# design interview\n\n"
            "| ID | Question | Answer | Decision | Status | Owner | Affects |\n"
            "|---|---|---|---|---|---|---|\n"
            "| DI-001 | q? | a | none | waived | TBD | S1 |\n",
            encoding="utf-8",
        )
        errors = validate_interview(path, min_questions=1)
        self.assertTrue(any("human Owner" in error for error in errors))
        self.assertTrue(any("waiver reason" in error for error in errors))

    def test_review_skips_interview_for_legacy_task(self) -> None:
        self._init()
        task_path = task_dir("SPI_TEST", self.root) / "task.yaml"
        task = load_yaml(task_path)
        task["review_policy"].pop("design_interview")
        task["review_policy"].pop("design_interview_min_questions")
        write_yaml(task_path, task)

        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        (task_dir("SPI_TEST", self.root) / "S0_intake" / "interview.md").unlink()
        (stage_dir("SPI_TEST", "S1_spec", self.root) / "grill.md").write_text(
            "# grill\n", encoding="utf-8"
        )

        _, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "PASS")
        self.assertFalse(
            any(
                check["check"] == "design interview record"
                for check in result["checks"]
            )
        )

    def test_init_can_select_english_design_language(self) -> None:
        init_task("SPI_TEST", doc_language="en", root=self.root)
        data = load_yaml(task_dir("SPI_TEST", self.root) / "task.yaml")
        self.assertEqual(data["doc_language"]["design"], "en")
        self.assertEqual(data["doc_language"]["workflow"], "en")
        self.assertEqual(data["doc_language"]["user_facing"], "en")
        readme = (task_dir("SPI_TEST", self.root) / "README.md").read_text(
            encoding="utf-8"
        )
        self.assertIn("Gate order", readme)

    def test_init_rejects_unknown_doc_language(self) -> None:
        with self.assertRaisesRegex(ValueError, "doc_language"):
            init_task("SPI_TEST", doc_language="fr", root=self.root)

    def test_init_requires_explicit_doc_language(self) -> None:
        with self.assertRaisesRegex(ValueError, "doc_language is required"):
            init_task("SPI_TEST", root=self.root)

    def test_gate_requires_ready_status(self) -> None:
        self._init()
        with self.assertRaisesRegex(ValueError, "ready_for_review"):
            self._approve("SPI_TEST", "G1")

    def test_gate_requires_declared_outputs(self) -> None:
        self._init()
        path = manifest_path("SPI_TEST", "S1_spec", self.root)
        data = load_yaml(path)
        data["status"] = "ready_for_review"
        write_yaml(path, data)
        with self.assertRaisesRegex(ValueError, "required outputs are missing"):
            self._approve("SPI_TEST", "G1")

    def test_gate_order_and_full_chain(self) -> None:
        self._init()
        with self.assertRaisesRegex(ValueError, "requires G1"):
            self._approve("SPI_TEST", "G2")

        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        self._approve("SPI_TEST", "G1")
        self.assertEqual(load_gates("SPI_TEST", self.root)["gates"]["G1"]["status"], "approved")

        self._ready("SPI_TEST", "S3_microarch", S3_FILES)
        self._approve("SPI_TEST", "G2")

        self._ready("SPI_TEST", "S4_vplan", S4_FILES)
        self._approve("SPI_TEST", "G3")

        self._ready("SPI_TEST", "S5_rtl", ["rtl/core"])
        self._ready("SPI_TEST", "S6_tb", ["tb"])
        self._ready("SPI_TEST", "S7_debug", ["triage.md", "failures.yaml", "patches"])
        self._ready(
            "SPI_TEST",
            "S8_signoff",
            ["signoff.md", "evidence.md", "tool_report.md"],
        )
        self._approve("SPI_TEST", "ACCEPT")
        self.assertEqual(
            load_gates("SPI_TEST", self.root)["gates"]["ACCEPT"]["status"], "approved"
        )
        self.assertEqual(validate_task("SPI_TEST", self.root), [])

    def test_open_question_blocks_gate(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        path = manifest_path("SPI_TEST", "S1_spec", self.root)
        data = load_yaml(path)
        data["open_questions"] = [
            {"id": "Q1", "question": "Which SPI mode is required?", "status": "open"}
        ]
        write_yaml(path, data)
        with self.assertRaisesRegex(ValueError, "unresolved open questions"):
            self._approve("SPI_TEST", "G1")

    def test_validate_detects_missing_approved_output(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        self._approve("SPI_TEST", "G1")
        (stage_dir("SPI_TEST", "S1_spec", self.root) / "spec.md").unlink()
        errors = validate_task("SPI_TEST", self.root)
        self.assertTrue(any("approved output does not exist" in error for error in errors))

    def test_validate_detects_owner_mismatch(self) -> None:
        self._init()
        path = manifest_path("SPI_TEST", "S1_spec", self.root)
        data = load_yaml(path)
        data["owner"] = "rtl-designer"
        write_yaml(path, data)
        errors = validate_task("SPI_TEST", self.root)
        self.assertTrue(any("owner" in error for error in errors))

    def test_ready_stage_requires_output_hash(self) -> None:
        self._init()
        directory = stage_dir("SPI_TEST", "S1_spec", self.root)
        for name in S1_FILES:
            (directory / name).write_text(f"content of {name}\n", encoding="utf-8")
        path = manifest_path("SPI_TEST", "S1_spec", self.root)
        data = load_yaml(path)
        data["status"] = "ready_for_review"
        data["outputs"] = [{"path": name, "sha256": None} for name in S1_FILES]
        write_yaml(path, data)
        errors = validate_task("SPI_TEST", self.root)
        self.assertTrue(any("output hash missing" in error for error in errors))

    def test_ready_stage_detects_hash_mismatch(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        (stage_dir("SPI_TEST", "S1_spec", self.root) / "spec.md").write_text(
            "changed after the hash was recorded\n", encoding="utf-8"
        )
        errors = validate_task("SPI_TEST", self.root)
        self.assertTrue(any("output hash mismatch" in error for error in errors))

    def test_waived_question_requires_human_approval(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        path = manifest_path("SPI_TEST", "S1_spec", self.root)
        data = load_yaml(path)
        data["open_questions"] = [
            {"id": "Q1", "question": "Waive this case?", "status": "waived"}
        ]
        write_yaml(path, data)
        errors = validate_task("SPI_TEST", self.root)
        self.assertTrue(any("waived_by" in error for error in errors))

    def test_review_pass_and_gate_records_report(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        (stage_dir("SPI_TEST", "S1_spec", self.root) / "grill.md").write_text(
            "# grill\n", encoding="utf-8"
        )
        report, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "PASS")
        self.assertTrue(report.is_file())
        approve_gate(
            "SPI_TEST",
            "G1",
            approved_by="reviewer",
            root=self.root,
            review_report=str(report),
        )
        gates = load_gates("SPI_TEST", self.root)
        self.assertEqual(gates["gates"]["G1"]["status"], "approved")
        self.assertIsNotNone(gates["gates"]["G1"]["review_report"])
        self.assertEqual(len(gates["gates"]["G1"]["review_sha256"]), 64)

    def test_gate_refuses_fail_review(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        (stage_dir("SPI_TEST", "S1_spec", self.root) / "grill.md").write_text(
            "# grill\n", encoding="utf-8"
        )
        (stage_dir("SPI_TEST", "S1_spec", self.root) / "spec.md").write_text(
            "changed after the hash was recorded\n", encoding="utf-8"
        )
        report, result = write_review("SPI_TEST", "G1", root=self.root)
        self.assertEqual(result["recommendation"], "FAIL")
        with self.assertRaisesRegex(ValueError, "recommends FAIL"):
            approve_gate(
                "SPI_TEST",
                "G1",
                approved_by="reviewer",
                root=self.root,
                review_report=str(report),
            )

    def test_stage_command_cannot_bypass_gate(self) -> None:
        from rtlctl.cli import main

        self._init()
        with redirect_stderr(io.StringIO()):
            code = main(["stage", "SPI_TEST", "S1_spec", "--set", "approved"])
        self.assertEqual(code, 1)
        data = load_yaml(manifest_path("SPI_TEST", "S1_spec", self.root))
        self.assertEqual(data["status"], "draft")

    def test_gate_requires_review_report(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        with self.assertRaisesRegex(ValueError, "requires a review report"):
            approve_gate(
                "SPI_TEST", "G1", approved_by="reviewer", root=self.root
            )

    def test_gate_records_review_exception(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        approve_gate(
            "SPI_TEST",
            "G1",
            approved_by="reviewer",
            root=self.root,
            allow_no_review="legacy gate, no report exists",
        )
        record = load_gates("SPI_TEST", self.root)["gates"]["G1"]
        self.assertEqual(record["status"], "approved")
        self.assertEqual(record["review_exception"], "legacy gate, no report exists")

    def test_context_changes_do_not_break_validate(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        path = manifest_path("SPI_TEST", "S1_spec", self.root)
        data = load_yaml(path)
        data["context"] = [{"path": "../gates.yaml"}]
        write_yaml(path, data)

        self._approve("SPI_TEST", "G1")
        # The gate approval rewrote gates.yaml; context has no hash, so the
        # contract must still validate.
        self.assertEqual(validate_task("SPI_TEST", self.root), [])

    def test_missing_context_path_is_reported(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", S1_FILES)
        path = manifest_path("SPI_TEST", "S1_spec", self.root)
        data = load_yaml(path)
        data["context"] = [{"path": "../does_not_exist.yaml"}]
        write_yaml(path, data)
        errors = validate_task("SPI_TEST", self.root)
        self.assertTrue(any("context path does not exist" in error for error in errors))

    def test_strict_evidence_rejects_volatile_output(self) -> None:
        self._init()
        self._ready("SPI_TEST", "S1_spec", [*S1_FILES, "run.log"])
        errors = validate_task("SPI_TEST", self.root)
        self.assertTrue(
            any("volatile file must be evidence" in error for error in errors)
        )

    def test_inherit_requires_approved_source_gate(self) -> None:
        self._init("SOURCE_TASK")
        self._init("DERIVED_TASK")
        self._set_inherits("DERIVED_TASK", "SOURCE_TASK", ["G1", "G2", "G3"])
        with self.assertRaisesRegex(ValueError, "not approved"):
            inherit_gates("DERIVED_TASK", root=self.root)

    def test_inherited_gates_satisfy_gate_order(self) -> None:
        self._init("SOURCE_TASK")
        self._ready("SOURCE_TASK", "S1_spec", S1_FILES)
        self._approve("SOURCE_TASK", "G1")
        self._ready("SOURCE_TASK", "S3_microarch", S3_FILES)
        self._approve("SOURCE_TASK", "G2")
        self._ready("SOURCE_TASK", "S4_vplan", S4_FILES)
        self._approve("SOURCE_TASK", "G3")

        self._init("DERIVED_TASK")
        self._set_inherits("DERIVED_TASK", "SOURCE_TASK", ["G1", "G2", "G3"])
        records = inherit_gates("DERIVED_TASK", root=self.root)
        self.assertEqual([row["gate"] for row in records], ["G1", "G2", "G3"])
        gates = load_gates("DERIVED_TASK", self.root)["gates"]
        self.assertEqual(gates["G1"]["status"], "inherited")
        self.assertEqual(gates["G1"]["inherited_from"], "SOURCE_TASK")

        _, review = write_review("DERIVED_TASK", "G1", root=self.root)
        self.assertEqual(review["mode"], "inherited")
        self.assertEqual(review["recommendation"], "PASS")

        self._ready(
            "DERIVED_TASK",
            "S8_signoff",
            ["signoff.md", "evidence.md", "tool_report.md"],
        )
        self._approve("DERIVED_TASK", "ACCEPT")
        self.assertEqual(
            load_gates("DERIVED_TASK", self.root)["gates"]["ACCEPT"]["status"],
            "approved",
        )
        self.assertEqual(validate_task("DERIVED_TASK", self.root), [])

    def test_inherited_gate_staleness_is_detected(self) -> None:
        self._init("SOURCE_TASK")
        self._ready("SOURCE_TASK", "S1_spec", S1_FILES)
        self._approve("SOURCE_TASK", "G1")
        self._ready("SOURCE_TASK", "S3_microarch", S3_FILES)
        self._approve("SOURCE_TASK", "G2")
        self._ready("SOURCE_TASK", "S4_vplan", S4_FILES)
        self._approve("SOURCE_TASK", "G3")

        self._init("DERIVED_TASK")
        self._set_inherits("DERIVED_TASK", "SOURCE_TASK", ["G1", "G2", "G3"])
        inherit_gates("DERIVED_TASK", root=self.root)

        path = manifest_path("SOURCE_TASK", "S1_spec", self.root)
        data = load_yaml(path)
        data["assumptions"] = ["source changed after inheritance"]
        write_yaml(path, data)

        errors = validate_task("DERIVED_TASK", self.root)
        self.assertTrue(any("inherited G1 is STALE" in error for error in errors))

    def test_inherit_rejects_accept(self) -> None:
        self._init("SOURCE_TASK")
        self._init("DERIVED_TASK")
        self._set_inherits("DERIVED_TASK", "SOURCE_TASK", ["ACCEPT"])
        with self.assertRaisesRegex(ValueError, "ACCEPT cannot be inherited"):
            inherit_gates("DERIVED_TASK", root=self.root)


if __name__ == "__main__":
    unittest.main()
