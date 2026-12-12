"""Task creation."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from .contract import (
    GATE_ORDER,
    STAGES,
    TASK_TYPES,
    now_iso,
    task_dir,
    write_yaml,
)
from .gates import default_gates
from .manifest import new_manifest

TASK_ID_RE = re.compile(r"^[A-Z][A-Z0-9_]{1,63}$")


def init_task(
    task: str,
    task_type: str = "greenfield",
    title: str | None = None,
    brief: str = "",
    doc_language: str | None = None,
    root: Path | None = None,
) -> Path:
    if not TASK_ID_RE.match(task):
        raise ValueError("task id must match ^[A-Z][A-Z0-9_]{1,63}$")
    if task_type not in TASK_TYPES:
        raise ValueError(f"task type must be one of {sorted(TASK_TYPES)}")
    if doc_language is None:
        raise ValueError(
            "doc_language is required: ask the user whether the RTL design "
            "documents should be zh-CN or en, then pass --doc-language"
        )
    if doc_language not in {"zh-CN", "en"}:
        raise ValueError("doc_language must be 'zh-CN' or 'en'")

    tdir = task_dir(task, root)
    if tdir.exists() and any(tdir.iterdir()):
        raise ValueError(f"task directory already exists and is not empty: {tdir}")

    for stage in STAGES:
        (tdir / stage["id"]).mkdir(parents=True, exist_ok=True)

    stamp = now_iso()
    task_yaml: dict[str, Any] = {
        "id": task,
        "title": title or task.replace("_", " ").title(),
        "type": task_type,
        "brief": brief,
        "created_at": stamp,
        "owner": "rtl-orchestrator",
        "doc_language": {
            "design": doc_language,
            "workflow": "en",
            "code": "en",
            "review": "en",
            "user_facing": doc_language,
        },
        "review_policy": {
            "design_grilling": True,
            "design_interview": True,
            "design_interview_min_questions": 5,
            "strict_evidence": True,
        },
        "inherits": [],
        "scope": {},
        "constraints": {},
        "dod": [],
    }
    write_yaml(tdir / "task.yaml", task_yaml)

    for stage in STAGES:
        manifest = new_manifest(task, stage["id"])
        if stage["id"] == "S0_intake":
            manifest["status"] = "in_progress"
        write_yaml(tdir / stage["id"] / "manifest.yaml", manifest)

    gates = default_gates()
    gates["task"] = task
    gates["created_at"] = stamp
    write_yaml(tdir / "gates.yaml", gates)

    if doc_language == "en":
        readme = (
            f"# {task}\n\n"
            f"Type: `{task_type}`\n\n"
            "Each stage directory has exactly one owner. Gate order: "
            f"{' -> '.join(GATE_ORDER)}.\n\n"
            f"Run `python -m rtlctl status {task}` for the current state.\n"
        )
    else:
        readme = (
            f"# {task}\n\n"
            f"类型：`{task_type}`\n\n"
            "每个阶段目录只有一个 owner；gate 顺序："
            f"{' -> '.join(GATE_ORDER)}。\n\n"
            f"运行 `python -m rtlctl status {task}` 查看当前状态。\n"
        )
    (tdir / "README.md").write_text(readme, encoding="utf-8")
    return tdir
