"""Deterministic gate review reports.

A review is evidence for the human reviewer. It never approves a gate.
"""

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
    project_root,
    relative,
    sha256_file,
    stage_dir,
    task_dir,
)
from .gates import load_gates
from .interview import INTERVIEW_REL, validate_interview
from .manifest import (
    context_paths,
    inherited_gate_declarations,
    open_blockers,
    unresolved_questions,
    validate_task,
)


def _check(checks: list[dict[str, str]], name: str, ok: bool, detail: str = "") -> None:
    checks.append(
        {
            "check": name,
            "result": "PASS" if ok else "FAIL",
            "detail": detail or ("ok" if ok else "failed"),
        }
    )


def _inherited_review(
    task: str,
    gate: str,
    root: Path,
    report_path: Path | None,
    record: dict[str, Any],
) -> dict[str, Any]:
    """One-page review for a gate inherited from another task."""
    source = record.get("inherited_from")
    source_gate = record.get("source_gate") or gate
    checks: list[dict[str, str]] = []
    declared = inherited_gate_declarations(task, root)
    _check(
        checks,
        "inheritance declared in task.yaml",
        (source, gate) in declared,
        f"{source}:{gate}" if (source, gate) in declared else "not declared",
    )

    source_dir = task_dir(source, root) if isinstance(source, str) else None
    source_gates: dict[str, Any] = {}
    if source_dir is not None:
        source_gates_path = source_dir / "gates.yaml"
        _check(checks, "source gates.yaml present", source_gates_path.is_file())
        if source_gates_path.is_file():
            try:
                source_gates = load_yaml(source_gates_path).get("gates", {})
            except Exception as exc:  # noqa: BLE001
                _check(checks, "source gates.yaml parses", False, str(exc))

    source_record = source_gates.get(source_gate, {})
    _check(
        checks,
        "source gate approved",
        source_record.get("status") == "approved",
        f"status={source_record.get('status')!r}",
    )

    stage_id = GATE_STAGE.get(source_gate)
    source_manifest = (
        manifest_path(source, stage_id, root)
        if source_dir is not None and stage_id is not None
        else None
    )
    source_hash = (
        sha256_file(source_manifest)
        if source_manifest is not None and source_manifest.is_file()
        else None
    )
    _check(checks, "source manifest present", source_hash is not None)
    _check(
        checks,
        "source manifest hash matches inherited record",
        source_hash is not None
        and source_hash == record.get("source_manifest_sha256"),
        "match" if source_hash == record.get("source_manifest_sha256") else "STALE",
    )
    _check(
        checks,
        "source gate approval is current",
        source_hash is not None and source_record.get("manifest_sha256") == source_hash,
        "match" if source_record.get("manifest_sha256") == source_hash else "STALE",
    )

    source_review_hash = record.get("source_review_sha256")
    if source_review_hash:
        source_review = source_dir / "reviews" / f"{source_gate}-review.md" if source_dir else None
        actual = (
            sha256_file(source_review)
            if source_review is not None and source_review.is_file()
            else None
        )
        _check(
            checks,
            "source review report matches inherited record",
            actual == source_review_hash,
            "match" if actual == source_review_hash else "STALE",
        )

    failed = [check for check in checks if check["result"] == "FAIL"]
    recommendation = "FAIL" if failed else "PASS"
    report_rel = (
        relative(report_path, root)
        if report_path is not None
        else f"flow/tasks/{task}/reviews/{gate}-review.md"
    )

    lines: list[str] = []
    lines.append(f"# {gate} review report: {task}")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("|---|---|")
    lines.append(f"| Task | `{task}` |")
    lines.append(f"| Gate | `{gate}` |")
    lines.append(f"| Mode | `inherited` |")
    lines.append(f"| Source | `{source}` / `{source_gate}` |")
    lines.append(f"| Generated | `{now_iso()}` |")
    lines.append(f"| Recommendation | **{recommendation}** |")
    lines.append(f"| Report path | `{report_rel}` |")
    lines.append("")
    lines.append("## Recommendation")
    lines.append("")
    lines.append(f"**{recommendation}**")
    lines.append("")
    if failed:
        lines.append("Inheritance is stale or undeclared; do not proceed past this gate.")
    else:
        lines.append(
            "The inherited gate still matches the approved source artifacts. "
            "Inheritance is not a new approval and needs no additional human gate."
        )
    lines.append("")
    lines.append("## Deterministic checks")
    lines.append("")
    lines.append("| Check | Result | Detail |")
    lines.append("|---|---|---|")
    for check in checks:
        lines.append(
            f"| {check['check']} | {check['result']} | {check['detail']} |"
        )
    lines.append("")
    lines.append("## Invalidation rule")
    lines.append("")
    lines.append(
        "If the source manifest or review changes, re-run the source gate and "
        "`rtlctl inherit`; if the derived task changes the interface, register "
        "map, microarchitecture, or must-pass scope, inheritance is void and the "
        "task must return to G1/G2/G3."
    )
    lines.append("")

    return {
        "task": task,
        "gate": gate,
        "stage": GATE_STAGE[gate],
        "mode": "inherited",
        "recommendation": recommendation,
        "checks": checks,
        "questions": [],
        "blockers": [],
        "evidence": [],
        "text": "\n".join(lines),
    }


def build_review(
    task: str,
    gate: str,
    root: Path | None = None,
    report_path: Path | None = None,
) -> dict[str, Any]:
    if gate not in GATE_STAGE:
        raise ValueError(f"unknown gate: {gate}")
    root = root or project_root()
    tdir = task_dir(task, root)
    stage_id = GATE_STAGE[gate]
    sdir = stage_dir(task, stage_id, root)
    mpath = manifest_path(task, stage_id, root)
    checks: list[dict[str, str]] = []

    _check(checks, "task.yaml present", (tdir / "task.yaml").is_file())
    _check(checks, "stage directory present", sdir.is_dir())
    _check(checks, "manifest present", mpath.is_file())

    data: dict[str, Any] = {}
    if mpath.is_file():
        try:
            data = load_yaml(mpath)
        except Exception as exc:  # noqa: BLE001
            _check(checks, "manifest parses", False, str(exc))
    else:
        _check(checks, "manifest parses", False, "missing manifest")

    task_data: dict[str, Any] = {}
    task_yaml_path = tdir / "task.yaml"
    if task_yaml_path.is_file():
        try:
            task_data = load_yaml(task_yaml_path)
        except Exception:  # noqa: BLE001 - an unreadable task.yaml is reported by validate
            task_data = {}

    gates = load_gates(task, root)
    if gates["gates"][gate].get("status") == "inherited":
        return _inherited_review(
            task, gate, root, report_path, gates["gates"][gate]
        )

    index = GATE_ORDER.index(gate)
    pending = [
        previous
        for previous in GATE_ORDER[:index]
        if gates["gates"][previous].get("status") not in {"approved", "inherited"}
    ]
    _check(
        checks,
        "previous gates approved",
        not pending,
        "pending: " + ", ".join(pending) if pending else "ok",
    )
    _check(
        checks,
        "gate not already approved",
        gates["gates"][gate].get("status") != "approved",
        "already approved" if gates["gates"][gate].get("status") == "approved" else "ok",
    )

    status = data.get("status")
    _check(
        checks,
        "stage ready_for_review",
        status == "ready_for_review",
        f"status={status}",
    )

    contract_errors = validate_task(task, root)
    _check(
        checks,
        "contract validation",
        not contract_errors,
        "; ".join(contract_errors) if contract_errors else "ok",
    )

    blockers = open_blockers(data)
    _check(checks, "no open blockers", not blockers, ", ".join(blockers) or "ok")
    questions = unresolved_questions(data)
    _check(
        checks,
        "no unresolved questions or waivers",
        not questions,
        ", ".join(questions) or "ok",
    )

    required = STAGE_BY_ID[stage_id]["required_outputs"]
    missing_outputs = [rel for rel in required if not (sdir / rel).exists()]
    _check(
        checks,
        "required outputs present",
        not missing_outputs,
        ", ".join(missing_outputs) or "ok",
    )

    context_missing = [
        rel for rel in context_paths(data) if not (sdir / rel).exists()
    ]
    _check(
        checks,
        "context paths present",
        not context_missing,
        ", ".join(context_missing) or "ok",
    )

    policy = task_data.get("review_policy")
    grill_required = bool(
        isinstance(policy, dict) and policy.get("design_grilling")
    )
    if grill_required and stage_id in {
        "S1_spec",
        "S2_arch",
        "S3_microarch",
        "S4_vplan",
    }:
        grill = sdir / "grill.md"
        _check(
            checks,
            "design grilling record",
            grill.is_file(),
            "grill.md present" if grill.is_file() else "grill.md missing",
        )

    interview_required = bool(
        isinstance(policy, dict) and policy.get("design_interview")
    )
    if interview_required and stage_id in {"S1_spec", "S3_microarch", "S4_vplan"}:
        min_questions = policy.get("design_interview_min_questions", 5)
        try:
            min_questions = int(min_questions)
        except (TypeError, ValueError):
            min_questions = 5
        interview_errors = validate_interview(
            tdir / INTERVIEW_REL, min_questions=min_questions
        )
        _check(
            checks,
            "design interview record",
            not interview_errors,
            "; ".join(interview_errors)
            if interview_errors
            else "interview.md present, resolved, and complete",
        )

    evidence_rows: list[dict[str, Any]] = []
    for item in data.get("evidence", []):
        if not isinstance(item, dict):
            continue
        path = item.get("path")
        if not path or not isinstance(path, str):
            continue
        clean = path.split("#", 1)[0]
        target = (sdir / clean).resolve()
        evidence_rows.append({"path": path, "exists": target.exists()})
    missing_evidence = [row["path"] for row in evidence_rows if not row["exists"]]
    _check(
        checks,
        "evidence paths present",
        not missing_evidence,
        ", ".join(missing_evidence) or f"{len(evidence_rows)} path(s) checked",
    )

    failed = [check for check in checks if check["result"] == "FAIL"]
    recommendation = "FAIL" if failed else "PASS"
    report_rel = (
        relative(report_path, root)
        if report_path is not None
        else f"flow/tasks/{task}/reviews/{gate}-review.md"
    )

    lines: list[str] = []
    lines.append(f"# {gate} review report: {task}")
    lines.append("")
    lines.append("| Field | Value |")
    lines.append("|---|---|")
    lines.append(f"| Task | `{task}` |")
    lines.append(f"| Gate | `{gate}` |")
    lines.append(f"| Stage | `{stage_id}` |")
    lines.append(f"| Generated | `{now_iso()}` |")
    lines.append("| Reviewer | `gate-reviewer` (automated evidence check) |")
    lines.append(f"| Recommendation | **{recommendation}** |")
    lines.append(f"| Report path | `{report_rel}` |")
    lines.append("")
    lines.append("## Recommendation")
    lines.append("")
    lines.append(f"**{recommendation}**")
    lines.append("")
    if failed:
        lines.append("The gate is not ready. Resolve the FAIL items before human approval.")
    else:
        lines.append(
            "Deterministic checks pass. The human reviewer must still inspect the "
            "evidence and approve the gate explicitly."
        )
    lines.append("")
    lines.append("## Deterministic checks")
    lines.append("")
    lines.append("| Check | Result | Detail |")
    lines.append("|---|---|---|")
    for check in checks:
        lines.append(
            f"| {check['check']} | {check['result']} | {check['detail']} |"
        )
    lines.append("")
    lines.append("## Open questions and waivers")
    lines.append("")
    if questions:
        for question in questions:
            lines.append(f"- {question}")
    else:
        lines.append("None unresolved.")
    lines.append("")
    lines.append("## Blockers")
    lines.append("")
    if blockers:
        for blocker in blockers:
            lines.append(f"- {blocker}")
    else:
        lines.append("None open.")
    lines.append("")
    lines.append("## Evidence files")
    lines.append("")
    if evidence_rows:
        lines.append("| Evidence | Exists |")
        lines.append("|---|---|")
        for row in evidence_rows:
            lines.append(f"| `{row['path']}` | {'yes' if row['exists'] else 'NO'} |")
    else:
        lines.append("No file evidence listed in the manifest.")
    lines.append("")
    lines.append("## Human approval")
    lines.append("")
    lines.append("```bash")
    lines.append(
        f'python -m rtlctl gate {task} {gate} --by "<reviewer>" '
        f'--review-report "{report_rel}"'
    )
    lines.append("```")
    lines.append("")
    lines.append(
        "This report is evidence, not approval. The gate command is human-only."
    )
    lines.append("")

    return {
        "task": task,
        "gate": gate,
        "stage": stage_id,
        "recommendation": recommendation,
        "checks": checks,
        "questions": questions,
        "blockers": blockers,
        "evidence": evidence_rows,
        "text": "\n".join(lines),
    }


def write_review(
    task: str,
    gate: str,
    root: Path | None = None,
) -> tuple[Path, dict[str, Any]]:
    if gate not in GATE_STAGE:
        raise ValueError(f"unknown gate: {gate}")
    root = root or project_root()
    path = task_dir(task, root) / "reviews" / f"{gate}-review.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    result = build_review(task, gate, root=root, report_path=path)
    path.write_text(result["text"], encoding="utf-8")
    return path, result
