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
    root: Path | None = None,
) -> Path:
    if not TASK_ID_RE.match(task):
        raise ValueError("task id must match ^[A-Z][A-Z0-9_]{1,63}$")
    if task_type not in TASK_TYPES:
        raise ValueError(f"task type must be one of {sorted(TASK_TYPES)}")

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

    readme = (
        f"# {task}\n\n"
        f"Type: `{task_type}`\n\n"
        f"Stage directories are owned by one agent each. "
        f"Gate order: {' -> '.join(GATE_ORDER)}.\n\n"
        "Run `python -m rtlctl status %s` for the current state.\n" % task
    )
    (tdir / "README.md").write_text(readme, encoding="utf-8")
    return tdir
