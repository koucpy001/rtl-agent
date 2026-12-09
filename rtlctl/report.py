"""Status and signoff report generation."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from .contract import (
    GATE_ORDER,
    load_yaml,
    manifest_path,
    relative,
    task_dir,
)
from .gates import load_gates
from .manifest import open_blockers, stage_summary, unresolved_questions


def _duration(start: str | None, end: str | None) -> str:
    if not start or not end:
        return "-"
    try:
        delta = datetime.fromisoformat(end) - datetime.fromisoformat(start)
    except ValueError:
        return "-"
    seconds = int(delta.total_seconds())
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)
    if hours:
        return f"{hours}h{minutes:02d}m"
    if minutes:
        return f"{minutes}m{seconds:02d}s"
    return f"{seconds}s"


def metrics(task: str, root: Path | None = None) -> dict[str, Any]:
    gates = load_gates(task, root)
    rows: list[dict[str, Any]] = []
    for gate in GATE_ORDER:
        record = gates["gates"].get(gate, {})
        from .contract import GATE_STAGE

        stage_id = GATE_STAGE[gate]
        path = manifest_path(task, stage_id, root)
        created = None
        if path.exists():
            try:
                created = load_yaml(path).get("created_at")
            except Exception:  # noqa: BLE001
                created = None
        rows.append(
            {
                "gate": gate,
                "stage": stage_id,
                "status": record.get("status", "pending"),
                "approved_by": record.get("approved_by"),
                "approved_at": record.get("approved_at"),
                "duration": _duration(created, record.get("approved_at")),
            }
        )
    return {"task": task, "gates": rows}


def build_report(task: str, root: Path | None = None) -> str:
    tdir = task_dir(task, root)
    task_info = load_yaml(tdir / "task.yaml") if (tdir / "task.yaml").exists() else {}
    metrics_data = metrics(task, root)
    rows = stage_summary(task, root)
    gates = load_gates(task, root)

    lines: list[str] = []
    lines.append(f"# {task} flow report")
    lines.append("")
    lines.append(f"- Title: {task_info.get('title', '-')}")
    lines.append(f"- Type: {task_info.get('type', '-')}")
    lines.append(f"- Owner: {task_info.get('owner', '-')}")
    lines.append(f"- Generated: {datetime.now().isoformat(timespec='seconds')}")
    lines.append("")
    lines.append("## Stages")
    lines.append("")
    lines.append("| Stage | Owner | Status | Gate | Open questions | Blockers | Updated |")
    lines.append("|---|---|---|---|---:|---:|---|")
    for row in rows:
        lines.append(
            "| {stage} | {owner} | {status} | {gate} | {open_questions} | {blockers} | {updated_at} |".format(
                **row
            )
        )
    lines.append("")
    lines.append("## Gates")
    lines.append("")
    lines.append("| Gate | Status | Approved by | Approved at | Duration |")
    lines.append("|---|---|---|---|---|")
    for item in metrics_data["gates"]:
        lines.append(
            "| {gate} | {status} | {approved_by} | {approved_at} | {duration} |".format(
                **{key: (value if value is not None else "-") for key, value in item.items()}
            )
        )
    lines.append("")
    lines.append("## Open items")
    lines.append("")
    any_open = False
    for row in rows:
        stage_id = row["stage"]
        path = manifest_path(task, stage_id, root)
        if not path.exists():
            continue
        try:
            data = load_yaml(path)
        except Exception:  # noqa: BLE001
            continue
        questions = unresolved_questions(data)
        blockers = open_blockers(data)
        if questions or blockers:
            any_open = True
            lines.append(f"### {stage_id}")
            for question in questions:
                lines.append(f"- Question: {question}")
            for blocker in blockers:
                lines.append(f"- Blocker: {blocker}")
            lines.append("")
    if not any_open:
        lines.append("None.")
    lines.append("")
    lines.append("## Gate evidence")
    lines.append("")
    for gate in GATE_ORDER:
        record = gates["gates"][gate]
        lines.append(
            f"- {gate}: {record.get('status')} "
            f"(by {record.get('approved_by') or '-'}, at {record.get('approved_at') or '-'})"
        )
    lines.append("")
    return "\n".join(lines)


def write_report(task: str, root: Path | None = None) -> Path:
    path = task_dir(task, root) / "report.md"
    path.write_text(build_report(task, root), encoding="utf-8")
    return path
