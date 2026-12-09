"""Manifest creation and validation."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .contract import (
    STAGE_BY_ID,
    STAGES,
    STATUSES,
    load_yaml,
    manifest_path,
    now_iso,
    relative,
    sha256_file,
    stage_dir,
    task_dir,
    write_yaml,
)

REQUIRED_FIELDS = [
    "task",
    "stage",
    "owner",
    "status",
    "gate",
    "version",
    "created_at",
    "updated_at",
    "inputs",
    "outputs",
    "assumptions",
    "open_questions",
    "evidence",
    "blockers",
]


def new_manifest(task: str, stage_id: str, owner: str | None = None) -> dict[str, Any]:
    stage = STAGE_BY_ID[stage_id]
    stamp = now_iso()
    return {
        "task": task,
        "stage": stage_id,
        "owner": owner or stage["owners"][0],
        "status": "draft",
        "gate": stage["gate"],
        "version": 1,
        "created_at": stamp,
        "updated_at": stamp,
        "inputs": [],
        "outputs": [],
        "assumptions": [],
        "open_questions": [],
        "evidence": [],
        "blockers": [],
    }


def _items(value: Any) -> list[Any]:
    return value if isinstance(value, list) else []


def output_paths(data: dict[str, Any]) -> list[str]:
    paths: list[str] = []
    for item in _items(data.get("outputs")):
        if isinstance(item, str):
            paths.append(item)
        elif isinstance(item, dict) and isinstance(item.get("path"), str):
            paths.append(item["path"])
    return paths


def unresolved_questions(data: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for item in _items(data.get("open_questions")):
        if isinstance(item, str):
            result.append(item)
        elif isinstance(item, dict):
            status = str(item.get("status", "open")).lower()
            if status == "waived" and not item.get("waived_by"):
                label = item.get("id") or item.get("question") or "unnamed waiver"
                result.append(str(label))
            elif status not in {"resolved", "closed", "waived"}:
                label = item.get("id") or item.get("question") or "unnamed question"
                result.append(str(label))
    return result


def open_blockers(data: dict[str, Any]) -> list[str]:
    result: list[str] = []
    for item in _items(data.get("blockers")):
        if isinstance(item, dict) and str(item.get("status", "open")).lower() == "open":
            label = item.get("id") or item.get("reason") or "unnamed blocker"
            result.append(str(label))
    return result


def validate_manifest_data(
    data: dict[str, Any], task: str, stage_id: str
) -> list[str]:
    errors: list[str] = []
    if stage_id not in STAGE_BY_ID:
        return [f"unknown stage: {stage_id}"]

    for field in REQUIRED_FIELDS:
        if field not in data:
            errors.append(f"missing field: {field}")

    if data.get("task") != task:
        errors.append(f"task mismatch: {data.get('task')!r} != {task!r}")
    if data.get("stage") != stage_id:
        errors.append(f"stage mismatch: {data.get('stage')!r} != {stage_id!r}")

    stage = STAGE_BY_ID[stage_id]
    owner = data.get("owner")
    if owner not in stage["owners"]:
        errors.append(
            f"owner {owner!r} is not allowed for {stage_id}; expected one of {stage['owners']}"
        )

    if data.get("gate") != stage["gate"]:
        errors.append(f"gate mismatch: {data.get('gate')!r} != {stage['gate']!r}")

    status = data.get("status")
    if status not in STATUSES:
        errors.append(f"invalid status: {status!r}")

    if not isinstance(data.get("version"), int) or data.get("version", 0) < 1:
        errors.append("version must be a positive integer")

    for field in ("inputs", "outputs", "assumptions", "open_questions", "evidence", "blockers"):
        if not isinstance(data.get(field), list):
            errors.append(f"{field} must be a list")

    for item in data.get("open_questions", []):
        if isinstance(item, dict) and str(item.get("status", "open")).lower() == "waived":
            if not item.get("waived_by"):
                errors.append(
                    "waived question must record a human waived_by: "
                    f"{item.get('id', 'unnamed')}"
                )

    for stamp in ("created_at", "updated_at"):
        if not isinstance(data.get(stamp), str) or not data.get(stamp):
            errors.append(f"{stamp} must be a non-empty string")

    return errors


def validate_manifest_file(task: str, stage_id: str, root: Path | None = None) -> list[str]:
    path = manifest_path(task, stage_id, root)
    if not path.exists():
        return [f"missing manifest: {relative(path, root)}"]
    try:
        data = load_yaml(path)
    except Exception as exc:  # noqa: BLE001 - report the parser error verbatim
        return [f"cannot parse {relative(path, root)}: {exc}"]
    return validate_manifest_data(data, task, stage_id)


def validate_task(task: str, root: Path | None = None) -> list[str]:
    errors: list[str] = []
    tdir = task_dir(task, root)
    if not tdir.is_dir():
        return [f"task directory not found: {relative(tdir, root)}"]
    if not (tdir / "task.yaml").exists():
        errors.append("missing task.yaml")

    for stage in STAGES:
        stage_path = stage_dir(task, stage["id"], root)
        if not stage_path.is_dir():
            errors.append(f"missing stage directory: {relative(stage_path, root)}")
            continue
        stage_errors = validate_manifest_file(task, stage["id"], root)
        errors.extend(stage_errors)
        if stage_errors:
            continue

        data = load_yaml(manifest_path(task, stage["id"], root))
        status = data.get("status")
        if status in {"ready_for_review", "approved"}:
            for item in data.get("outputs", []):
                if isinstance(item, str):
                    rel = item
                    expected = None
                elif isinstance(item, dict):
                    rel = item.get("path")
                    expected = item.get("sha256")
                else:
                    continue
                if not isinstance(rel, str):
                    errors.append(f"{stage['id']}: output entry has no path")
                    continue
                target = stage_path / rel
                if not target.exists():
                    errors.append(
                        f"{stage['id']}: {status} output does not exist: "
                        f"{relative(target, root)}"
                    )
                    continue
                if target.is_file():
                    if not expected:
                        errors.append(
                            f"{stage['id']}: output hash missing: {rel}"
                        )
                    elif sha256_file(target) != expected:
                        errors.append(
                            f"{stage['id']}: output hash mismatch: {rel}"
                        )
            for blocker in open_blockers(data):
                errors.append(f"{stage['id']}: approved stage still has open blocker: {blocker}")

    return errors


def stage_summary(task: str, root: Path | None = None) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for stage in STAGES:
        path = manifest_path(task, stage["id"], root)
        row: dict[str, Any] = {
            "stage": stage["id"],
            "title": stage["title"],
            "gate": stage["gate"] or "-",
            "owner": stage["owners"][0],
            "status": "missing",
            "updated_at": "-",
            "open_questions": 0,
            "blockers": 0,
            "manifest": relative(path, root),
        }
        if path.exists():
            try:
                data = load_yaml(path)
            except Exception:  # noqa: BLE001 - summary should not crash on bad YAML
                row["status"] = "invalid"
            else:
                row.update(
                    {
                        "owner": data.get("owner", row["owner"]),
                        "status": data.get("status", "unknown"),
                        "updated_at": data.get("updated_at", "-"),
                        "open_questions": len(unresolved_questions(data)),
                        "blockers": len(open_blockers(data)),
                    }
                )
        rows.append(row)
    return rows


def update_manifest(
    task: str,
    stage_id: str,
    root: Path | None = None,
    **changes: Any,
) -> dict[str, Any]:
    path = manifest_path(task, stage_id, root)
    data = load_yaml(path)
    data.update(changes)
    data["version"] = int(data.get("version", 1)) + 1
    data["updated_at"] = now_iso()
    write_yaml(path, data)
    return data


def record_output(task: str, stage_id: str, root: Path | None = None) -> list[dict[str, Any]]:
    """Return existing manifest outputs with hashes for evidence."""
    stage_path = stage_dir(task, stage_id, root)
    data = load_yaml(manifest_path(task, stage_id, root))
    records: list[dict[str, Any]] = []
    for rel in output_paths(data):
        target = stage_path / rel
        if not target.exists():
            continue
        if target.is_file():
            records.append({"path": rel, "sha256": sha256_file(target)})
        else:
            records.append({"path": rel, "sha256": None})
    return records
