from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from rtlctl.models import (
    AGENT_ORDER,
    apply_assignments,
    assignment_status,
    discover_models,
    recommend,
    skip_assignments,
    with_strongest_variant,
)

MODELS = [
    "opencode-go/gpt-6-luna",
    "opencode-go/deepseek-v4.1-flash",
    "opencode-go/deepseek-v4-pro",
    "opencode-go/minimax-m4",
    "opencode-go/qwen4-max",
    "opencode-go/kimi-k3.1-pro",
    "opencode-go/claude-haiku-5-5",
    "opencode-go/glm-5.4",
]


class ModelAssignmentTest(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / ".opencode").mkdir(parents=True)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_discover_models_from_file(self) -> None:
        path = self.root / "models.txt"
        path.write_text(
            "# provider/model\n"
            + "\n".join(MODELS)
            + "\nnot-a-model\n",
            encoding="utf-8",
        )
        self.assertEqual(discover_models(models_file=path), MODELS)

    def test_recommend_uses_ordered_preferences(self) -> None:
        rows = recommend(MODELS)
        self.assertEqual(
            rows["design-interviewer"]["model"], "opencode-go/gpt-6-luna#max"
        )
        self.assertEqual(
            rows["spec-modeler"]["model"], "opencode-go/qwen4-max#xhigh"
        )
        self.assertEqual(
            rows["rtl-designer"]["model"],
            "opencode-go/deepseek-v4.1-flash#max",
        )
        self.assertEqual(
            rows["debug-engineer"]["model"], "opencode-go/deepseek-v4-pro#max"
        )
        self.assertEqual(
            rows["hls-engineer"]["model"],
            "opencode-go/deepseek-v4.1-flash#max",
        )
        self.assertTrue(rows["spec-modeler"]["available"])

    def test_recommend_marks_missing_preference(self) -> None:
        rows = recommend(["opencode-go/glm-5.4"])
        self.assertIsNone(rows["rtl-designer"]["model"])
        self.assertFalse(rows["rtl-designer"]["available"])

    def test_strongest_variant_is_model_specific(self) -> None:
        self.assertEqual(
            with_strongest_variant("opencode-go/deepseek-v4.1-flash"),
            "opencode-go/deepseek-v4.1-flash#max",
        )
        self.assertEqual(
            with_strongest_variant("opencode-go/step-5"),
            "opencode-go/step-5#max",
        )
        self.assertEqual(
            with_strongest_variant("opencode-go/qwen4-max"),
            "opencode-go/qwen4-max#xhigh",
        )
        self.assertEqual(
            with_strongest_variant("unknown/model"), "unknown/model"
        )

    def test_apply_variant_and_reject_invalid_variant(self) -> None:
        apply_assignments(
            {"rtl-designer": "opencode-go/deepseek-v4.1-flash#max"},
            root=self.root,
        )
        data = json.loads(
            (self.root / ".opencode" / "opencode.json").read_text(encoding="utf-8")
        )
        self.assertEqual(
            data["agents"]["rtl-designer"]["model"],
            "opencode-go/deepseek-v4.1-flash#max",
        )
        with self.assertRaisesRegex(ValueError, "invalid reasoning variant"):
            apply_assignments(
                {"rtl-designer": "opencode-go/deepseek-v4.1-flash#ultra"},
                root=self.root,
            )

    def test_apply_writes_local_config_and_status(self) -> None:
        config = self.root / ".opencode" / "opencode.json"
        config.write_text(
            json.dumps(
                {
                    "$schema": "https://opencode.ai/config.json",
                    "agents": {"build": {"permissions": []}},
                }
            ),
            encoding="utf-8",
        )
        mapping = {
            "spec-modeler": "opencode-go/gpt-6-luna",
            "rtl-designer": "opencode-go/deepseek-v4-pro",
        }
        record = apply_assignments(mapping, root=self.root)
        self.assertEqual(record["status"], "assigned")

        data = json.loads(config.read_text(encoding="utf-8"))
        self.assertEqual(data["agents"]["build"]["permissions"], [])
        self.assertEqual(
            data["agents"]["spec-modeler"]["model"], "opencode-go/gpt-6-luna"
        )
        status = assignment_status(self.root)
        self.assertTrue(status["assigned"])
        self.assertEqual(status["models"], mapping)

    def test_skip_clears_workflow_models_and_records_status(self) -> None:
        apply_assignments(
            {"spec-modeler": "opencode-go/gpt-6-luna"}, root=self.root
        )
        record = skip_assignments(root=self.root)
        self.assertEqual(record["status"], "skipped")
        status = assignment_status(self.root)
        self.assertFalse(status["assigned"])
        self.assertEqual(status["status"], "skipped")
        self.assertEqual(status["models"], {})

    def test_apply_rejects_unknown_agent_and_bad_model(self) -> None:
        with self.assertRaisesRegex(ValueError, "unknown agent"):
            apply_assignments({"not-an-agent": "opencode-go/gpt-6-luna"}, root=self.root)
        with self.assertRaisesRegex(ValueError, "invalid model"):
            apply_assignments({"spec-modeler": "not-a-model"}, root=self.root)

    def test_agent_order_has_no_duplicates(self) -> None:
        self.assertEqual(len(AGENT_ORDER), len(set(AGENT_ORDER)))
        self.assertIn("design-interviewer", AGENT_ORDER)
        self.assertIn("gate-reviewer", AGENT_ORDER)


if __name__ == "__main__":
    unittest.main()
