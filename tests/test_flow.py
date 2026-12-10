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
from rtlctl.gates import approve_gate, load_gates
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
        approve_gate(task, gate, approved_by="reviewer", root=self.root)

    def _init(self, task: str = "SPI_TEST", **kwargs: object) -> Path:
        kwargs.setdefault("doc_language", "zh-CN")
        return init_task(task, root=self.root, **kwargs)  # type: ignore[arg-type]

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


if __name__ == "__main__":
    unittest.main()
