"""Human gate state and approval rules."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from .contract import (
    GATE_ORDER,
    GATE_STAGE,
    STAGE_BY_ID,
    load_yaml,
    manifest_path,
    now_iso,
    relative,
    sha256_file,
    stage_dir,
    task_dir,
    write_yaml,
)
from .manifest import (
    open_blockers,
    output_paths,
    unresolved_questions,
    validate_manifest_data,
)


def gates_path(task: str, root: Path | None = None) -> Path:
    return task_dir(task, root) / "gates.yaml"


def default_gates() -> dict[str, Any]:
    return {
        "task": "",
        "gates": {
            gate: {
                "status": "pending",
                "approved_by": None,
                "approved_at": None,
                "note": None,
                "manifest_sha256": None,
                "review_report": None,
                "review_sha256": None,
            }
            for gate in GATE_ORDER
        },
    }


def load_gates(task: str, root: Path | None = None) -> dict[str, Any]:
    path = gates_path(task, root)
    if not path.exists():
        data = default_gates()
        data["task"] = task
        return data
    data = load_yaml(path)
    data.setdefault("task", task)
    data.setdefault("gates", {})
    for gate in GATE_ORDER:
        data["gates"].setdefault(
            gate,
            {
                "status": "pending",
                "approved_by": None,
                "approved_at": None,
                "note": None,
                "manifest_sha256": None,
                "review_report": None,
                "review_sha256": None,
            },
        )
    return data


def save_gates(task: str, data: dict[str, Any], root: Path | None = None) -> None:
    write_yaml(gates_path(task, root), data)


def approve_gate(
    task: str,
    gate: str,
    approved_by: str,
    root: Path | None = None,
    note: str | None = None,
    allow_open_questions: bool = False,
    review_report: str | None = None,
    allow_no_review: str | None = None,
) -> dict[str, Any]:
    if gate not in GATE_STAGE:
        raise ValueError(f"unknown gate: {gate}")
    if not approved_by.strip():
        raise ValueError("approved_by is required; gates cannot be self-approved anonymously")

    if review_report and allow_no_review:
        raise ValueError("use either --review-report or --allow-no-review, not both")
    if not review_report and allow_no_review is None:
        raise ValueError(
            f"{gate} requires a review report: run `rtlctl review {task} {gate}`, "
            "then pass --review-report; use --allow-no-review \"<reason>\" only "
            "for an explicit, recorded exception"
        )
    if allow_no_review is not None and not allow_no_review.strip():
        raise ValueError("--allow-no-review requires a non-empty reason")

    gates = load_gates(task, root)
    current = gates["gates"][gate].get("status")
    if current == "approved":
        raise ValueError(f"{gate} is already approved")
    if current == "inherited":
        raise ValueError(
            f"{gate} is inherited from {gates['gates'][gate].get('inherited_from')}; "
            "inheritance cannot be approved as a new gate"
        )

    index = GATE_ORDER.index(gate)
    for previous in GATE_ORDER[:index]:
        if gates["gates"][previous].get("status") not in {"approved", "inherited"}:
            raise ValueError(f"{gate} requires {previous} to be approved first")

    stage_id = GATE_STAGE[gate]
    path = manifest_path(task, stage_id, root)
    if not path.exists():
        raise ValueError(f"cannot approve {gate}: missing manifest for {stage_id}")
    data = load_yaml(path)
    errors = validate_manifest_data(data, task, stage_id)
    if errors:
        raise ValueError("; ".join(errors))

    if data.get("status") == "approved":
        raise ValueError(f"{stage_id} is already approved")
    if data.get("status") != "ready_for_review":
        raise ValueError(
            f"{stage_id} must be 'ready_for_review' before {gate}; "
            f"current status is {data.get('status')!r}"
        )

    questions = unresolved_questions(data)
    if questions and not allow_open_questions:
        raise ValueError(
            "unresolved open questions block the gate: " + ", ".join(questions)
        )

    blockers = open_blockers(data)
    if blockers:
        raise ValueError("open blockers block the gate: " + ", ".join(blockers))

    stage_path = stage_dir(task, stage_id, root)
    required = STAGE_BY_ID[stage_id]["required_outputs"]
    declared = output_paths(data)
    missing = sorted(
        {
            rel
            for rel in [*required, *declared]
            if not (stage_path / rel).exists()
        }
    )
    if missing:
        raise ValueError("required outputs are missing: " + ", ".join(missing))

    review_ref = None
    review_hash = None
    if review_report:
        report_path = Path(review_report)
        if not report_path.is_absolute():
            report_path = task_dir(task, root) / report_path
        if not report_path.is_file():
            raise ValueError(f"review report not found: {report_path}")
        report_text = report_path.read_text(encoding="utf-8")
        if "**FAIL**" in report_text:
            raise ValueError("review report recommends FAIL; resolve it before approval")
        review_ref = relative(report_path, root)
        review_hash = sha256_file(report_path)

    stamp = now_iso()
    data["status"] = "approved"
    data["approved_by"] = approved_by
    data["approved_at"] = stamp
    data["updated_at"] = stamp
    data["version"] = int(data.get("version", 1)) + 1
    write_yaml(path, data)

    gates["gates"][gate] = {
        "status": "approved",
        "approved_by": approved_by,
        "approved_at": stamp,
        "note": note,
        "manifest_sha256": sha256_file(path),
        "review_report": review_ref,
        "review_sha256": review_hash,
        "review_exception": allow_no_review.strip() if allow_no_review else None,
    }
    save_gates(task, gates, root)
    return {
        "gate": gate,
        "stage": stage_id,
        "approved_by": approved_by,
        "approved_at": stamp,
        "manifest_sha256": gates["gates"][gate]["manifest_sha256"],
        "review_report": review_ref,
        "review_sha256": review_hash,
        "review_exception": gates["gates"][gate]["review_exception"],
    }


def inherit_gates(
    task: str,
    root: Path | None = None,
    note: str | None = None,
) -> list[dict[str, Any]]:
    """Record inherited gates declared in task.yaml `inherits`.

    Inheritance is only valid for G1/G2/G3 and only while the source gate and
    its manifest/review hashes still match the approved source artifacts.
    """
    path = task_dir(task, root) / "task.yaml"
    if not path.is_file():
        raise ValueError(f"missing task.yaml: {path}")
    task_data = load_yaml(path)
    entries = task_data.get("inherits")
    if not isinstance(entries, list) or not entries:
        raise ValueError("task.yaml has no `inherits` entries")

    gates = load_gates(task, root)
    recorded: list[dict[str, Any]] = []
    stamp = now_iso()

    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError("each `inherits` entry must be a mapping")
        source = entry.get("from")
        gate_list = entry.get("gates")
        stages = entry.get("stages") or []
        if not isinstance(source, str) or not source:
            raise ValueError("inherits entry is missing `from`")
        if source == task:
            raise ValueError(f"{task} cannot inherit gates from itself")
        if not isinstance(gate_list, list) or not gate_list:
            raise ValueError(f"inherits entry for {source} has no `gates`")

        source_dir = task_dir(source, root)
        if not source_dir.is_dir():
            raise ValueError(f"source task not found: {source}")
        source_gates_path = source_dir / "gates.yaml"
        if not source_gates_path.is_file():
            raise ValueError(f"source task has no gates.yaml: {source}")
        source_gates = load_yaml(source_gates_path).get("gates", {})

        for gate in gate_list:
            if gate not in GATE_STAGE:
                raise ValueError(f"unknown inherited gate: {gate}")
            if gate == "ACCEPT":
                raise ValueError("ACCEPT cannot be inherited; it must be human-approved")
            stage_id = GATE_STAGE[gate]
            if stages and stage_id not in stages:
                raise ValueError(
                    f"inherits entry for {gate} does not list stage {stage_id}"
                )

            source_record = source_gates.get(gate, {})
            if source_record.get("status") != "approved":
                raise ValueError(
                    f"source gate {source}:{gate} is "
                    f"{source_record.get('status')!r}, not approved"
                )
            source_manifest = manifest_path(source, stage_id, root)
            if not source_manifest.is_file():
                raise ValueError(f"source manifest not found: {source_manifest}")
            source_manifest_hash = sha256_file(source_manifest)
            if source_record.get("manifest_sha256") != source_manifest_hash:
                raise ValueError(
                    f"source gate {source}:{gate} is stale: manifest changed "
                    "after approval"
                )

            source_review_hash = source_record.get("review_sha256")
            if source_review_hash:
                review_path = source_dir / "reviews" / f"{gate}-review.md"
                if not review_path.is_file():
                    raise ValueError(
                        f"source review report not found: {review_path}"
                    )
                if sha256_file(review_path) != source_review_hash:
                    raise ValueError(
                        f"source gate {source}:{gate} is stale: review report changed"
                    )

            if gates["gates"][gate].get("status") == "approved":
                raise ValueError(f"{gate} is already approved on {task}")

            gates["gates"][gate] = {
                "status": "inherited",
                "approved_by": None,
                "approved_at": None,
                "note": note,
                "manifest_sha256": None,
                "review_report": None,
                "review_sha256": source_review_hash,
                "review_exception": None,
                "inherited_from": source,
                "source_gate": gate,
                "source_manifest_sha256": source_manifest_hash,
                "source_review_sha256": source_review_hash,
                "inherited_at": stamp,
            }
            recorded.append(
                {
                    "gate": gate,
                    "inherited_from": source,
                    "source_manifest_sha256": source_manifest_hash,
                    "source_review_sha256": source_review_hash,
                    "inherited_at": stamp,
                }
            )

    save_gates(task, gates, root)
    return recorded


def block_stage(
    task: str,
    stage_id: str,
    reason: str,
    owner: str,
    root: Path | None = None,
    needed_from: str = "human",
) -> dict[str, Any]:
    path = manifest_path(task, stage_id, root)
    data = load_yaml(path)
    blocker = {
        "id": f"B{int(data.get('version', 1))}",
        "reason": reason,
        "owner": owner,
        "needed_from": needed_from,
        "status": "open",
        "created_at": now_iso(),
        "resolution": None,
    }
    data.setdefault("blockers", []).append(blocker)
    data["status"] = "blocked"
    data["updated_at"] = now_iso()
    data["version"] = int(data.get("version", 1)) + 1
    write_yaml(path, data)
    return blocker


def unblock_stage(
    task: str,
    stage_id: str,
    resolution: str,
    root: Path | None = None,
) -> dict[str, Any]:
    path = manifest_path(task, stage_id, root)
    data = load_yaml(path)
    changed = False
    for blocker in data.get("blockers", []):
        if isinstance(blocker, dict) and blocker.get("status", "open") == "open":
            blocker["status"] = "resolved"
            blocker["resolution"] = resolution
            blocker["resolved_at"] = now_iso()
            changed = True
    if not changed:
        raise ValueError(f"no open blockers in {stage_id}")
    data["status"] = "in_progress"
    data["updated_at"] = now_iso()
    data["version"] = int(data.get("version", 1)) + 1
    write_yaml(path, data)
    return data
