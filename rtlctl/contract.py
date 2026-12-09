"""Shared contract definitions for the RTL agent flow."""

from __future__ import annotations

import hashlib
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

STAGES: list[dict[str, Any]] = [
    {
        "id": "S0_intake",
        "title": "Task intake and classification",
        "owners": ["rtl-orchestrator"],
        "gate": None,
        "required_outputs": [],
    },
    {
        "id": "S1_spec",
        "title": "Spec modeling",
        "owners": ["spec-modeler"],
        "gate": "G1",
        "required_outputs": ["spec.md", "regmap.yaml", "model.py", "open_questions.md"],
    },
    {
        "id": "S2_arch",
        "title": "Architecture exploration",
        "owners": ["arch-explorer"],
        "gate": None,
        "required_outputs": ["architecture.md", "decision.md"],
    },
    {
        "id": "S3_microarch",
        "title": "Microarchitecture",
        "owners": ["microarchitect"],
        "gate": "G2",
        "required_outputs": ["microarch.md", "fsm.md", "timing.md", "coding_plan.md"],
    },
    {
        "id": "S4_vplan",
        "title": "Verification plan",
        "owners": ["verif-planner"],
        "gate": "G3",
        "required_outputs": ["vplan.yaml", "coverage.yaml", "formal.yaml", "signoff.yaml"],
    },
    {
        "id": "S5_rtl",
        "title": "RTL implementation",
        "owners": ["rtl-designer"],
        "gate": None,
        "required_outputs": ["rtl/core"],
    },
    {
        "id": "S6_tb",
        "title": "Verification environment",
        "owners": ["tb-engineer"],
        "gate": None,
        "required_outputs": ["tb"],
    },
    {
        "id": "S7_debug",
        "title": "Regression and debug",
        "owners": ["debug-engineer"],
        "gate": None,
        "required_outputs": ["triage.md", "failures.yaml", "patches"],
    },
    {
        "id": "S8_signoff",
        "title": "Signoff and handoff",
        "owners": ["signoff-auditor"],
        "gate": "ACCEPT",
        "required_outputs": ["signoff.md", "evidence.md", "tool_report.md"],
    },
]

STAGE_BY_ID = {stage["id"]: stage for stage in STAGES}
GATE_STAGE = {
    "G1": "S1_spec",
    "G2": "S3_microarch",
    "G3": "S4_vplan",
    "ACCEPT": "S8_signoff",
}
GATE_ORDER = ["G1", "G2", "G3", "ACCEPT"]
STATUSES = {
    "draft",
    "in_progress",
    "ready_for_review",
    "approved",
    "blocked",
    "superseded",
}
TASK_TYPES = {"greenfield", "legacy", "ip_reuse", "hls"}


def project_root() -> Path:
    """Return the project root, honoring RTLCTL_ROOT for tests."""
    env = os.environ.get("RTLCTL_ROOT")
    if env:
        return Path(env).expanduser().resolve()
    here = Path.cwd().resolve()
    for candidate in (here, *here.parents):
        if (candidate / "flow" / "templates").is_dir() or (candidate / "rtlctl").is_dir():
            return candidate
    return here


def task_dir(task: str, root: Path | None = None) -> Path:
    return (root or project_root()) / "flow" / "tasks" / task


def stage_dir(task: str, stage_id: str, root: Path | None = None) -> Path:
    return task_dir(task, root) / stage_id


def manifest_path(task: str, stage_id: str, root: Path | None = None) -> Path:
    return stage_dir(task, stage_id, root) / "manifest.yaml"


def load_yaml(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError(f"{path}: expected a YAML mapping")
    return data


def write_yaml(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        yaml.safe_dump(data, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def relative(path: Path, root: Path | None = None) -> str:
    try:
        return str(path.resolve().relative_to((root or project_root()).resolve()))
    except ValueError:
        return str(path)
