"""Command line interface for the RTL agent flow."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .contract import STATUSES, STAGE_BY_ID, load_yaml, manifest_path, now_iso, write_yaml
from .gates import approve_gate, block_stage, inherit_gates, load_gates, unblock_stage
from .manifest import output_paths, stage_summary, validate_task
from .models import (
    AGENT_ORDER,
    apply_assignments,
    assignment_status,
    discover_models,
    recommend,
    render_recommendations,
    skip_assignments,
)
from .report import write_report
from .review import write_review
from .tasks import init_task
from .tools import formal, lint, simulate, synthesize, toolcheck


def _print_error(message: str) -> None:
    print(f"error: {message}", file=sys.stderr)


def cmd_init(args: argparse.Namespace) -> int:
    try:
        path = init_task(
            args.task,
            task_type=args.type,
            title=args.title,
            brief=args.brief,
            doc_language=args.doc_language,
        )
    except ValueError as exc:
        _print_error(str(exc))
        return 1
    print(f"created {path}")
    print(f"next: edit {path / 'S0_intake' / 'manifest.yaml'} and run status")
    if not assignment_status()["assigned"]:
        print(
            "model assignment: unassigned; run "
            "`python3 -m rtlctl models --status` and load the "
            "`rtl-model-assignment` skill before S1"
        )
    return 0


def cmd_status(args: argparse.Namespace) -> int:
    rows = stage_summary(args.task)
    gates = load_gates(args.task)
    print(f"task {args.task}")
    print(f"{'stage':<14} {'owner':<18} {'status':<18} {'gate':<7} {'q':>2} {'b':>2}  updated")
    for row in rows:
        print(
            f"{row['stage']:<14} {row['owner']:<18} {row['status']:<18} "
            f"{row['gate']:<7} {row['open_questions']:>2} {row['blockers']:>2}  {row['updated_at']}"
        )
    print("gates:", ", ".join(
        (
            f"{gate}={record['status']}"
            + (
                f"({record.get('inherited_from')})"
                if record.get("status") == "inherited"
                else ""
            )
        )
        for gate, record in gates["gates"].items()
    ))
    return 0


def cmd_validate(args: argparse.Namespace) -> int:
    errors = validate_task(args.task)
    if errors:
        for error in errors:
            print(f"- {error}")
        return 1
    print(f"{args.task}: contract valid")
    return 0


def cmd_stage(args: argparse.Namespace) -> int:
    if args.set not in STATUSES:
        _print_error(f"invalid status: {args.set}")
        return 1
    if args.stage not in STAGE_BY_ID:
        _print_error(f"unknown stage: {args.stage}")
        return 1
    stage_spec = STAGE_BY_ID[args.stage]
    if args.set == "approved" and stage_spec["gate"]:
        _print_error(
            f"{args.stage} is protected by {stage_spec['gate']}; "
            "only a human gate approval can set it to approved"
        )
        return 1
    path = manifest_path(args.task, args.stage)
    if not path.exists():
        _print_error(f"missing manifest: {path}")
        return 1
    data = load_yaml(path)
    if args.set == "ready_for_review":
        required = STAGE_BY_ID[args.stage]["required_outputs"]
        declared = output_paths(data)
        missing = sorted(
            {
                rel
                for rel in [*required, *declared]
                if not (path.parent / rel).exists()
            }
        )
        if missing:
            _print_error("required outputs are missing: " + ", ".join(missing))
            return 1
    data["status"] = args.set
    data["updated_at"] = now_iso()
    data["version"] = int(data.get("version", 1)) + 1
    write_yaml(path, data)
    print(f"{args.task}/{args.stage}: {args.set}")
    return 0


def cmd_gate(args: argparse.Namespace) -> int:
    try:
        result = approve_gate(
            args.task,
            args.gate,
            approved_by=args.by,
            note=args.note,
            allow_open_questions=args.allow_open_questions,
            review_report=args.review_report,
            allow_no_review=args.allow_no_review,
        )
    except ValueError as exc:
        _print_error(str(exc))
        return 1
    print(json.dumps(result, indent=2))
    return 0


def cmd_inherit(args: argparse.Namespace) -> int:
    try:
        records = inherit_gates(args.task, note=args.note)
    except (ValueError, OSError) as exc:
        _print_error(str(exc))
        return 1
    print(json.dumps(records, indent=2))
    return 0


def cmd_block(args: argparse.Namespace) -> int:
    try:
        blocker = block_stage(
            args.task,
            args.stage,
            reason=args.reason,
            owner=args.owner,
            needed_from=args.needed_from,
        )
    except Exception as exc:  # noqa: BLE001
        _print_error(str(exc))
        return 1
    print(json.dumps(blocker, indent=2))
    return 0


def cmd_unblock(args: argparse.Namespace) -> int:
    try:
        unblock_stage(args.task, args.stage, resolution=args.resolution)
    except Exception as exc:  # noqa: BLE001
        _print_error(str(exc))
        return 1
    print(f"{args.task}/{args.stage}: unblocked")
    return 0


def cmd_toolcheck(args: argparse.Namespace) -> int:
    rows = toolcheck()
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{'tool':<12} {'version':<48} path")
    for row in rows:
        print(f"{row['tool']:<12} {row['version']:<48} {row['path']}")
    return 0


def cmd_models(args: argparse.Namespace) -> int:
    if args.status:
        status = assignment_status()
        if args.json:
            print(json.dumps(status, indent=2, ensure_ascii=False))
        else:
            print(f"model assignment: {status['status']}")
            if status.get("models"):
                for agent in AGENT_ORDER:
                    if agent in status["models"]:
                        print(f"  {agent:<20} {status['models'][agent]}")
            print(f"  config: {status['config']}")
        return 0

    if args.skip:
        record = skip_assignments()
        print(json.dumps(record, indent=2, ensure_ascii=False))
        return 0

    if args.apply:
        path = Path(args.apply)
        if not path.is_file():
            _print_error(f"mapping file not found: {path}")
            return 1
        try:
            payload = load_yaml(path)
            raw = payload.get("models", payload) if isinstance(payload, dict) else None
            if not isinstance(raw, dict):
                raise ValueError("mapping must be an object or {models: {...}}")
            mapping: dict[str, str | None] = {}
            for agent, model in raw.items():
                if model is not None and not isinstance(model, str):
                    raise ValueError(f"{agent}: model must be a string or null")
                mapping[str(agent)] = model
            available: list[str] | None = None
            try:
                available = discover_models(args.models_file)
            except ValueError:
                available = None
            if available:
                missing = [
                    f"{agent}={model}"
                    for agent, model in mapping.items()
                    if model
                    and model.split("#", 1)[0] not in available
                ]
                if missing:
                    raise ValueError(
                        "model(s) not currently available: " + ", ".join(missing)
                    )
            record = apply_assignments(mapping)
        except (ValueError, OSError) as exc:
            _print_error(str(exc))
            return 1
        print(json.dumps(record, indent=2, ensure_ascii=False))
        return 0

    try:
        models = discover_models(args.models_file)
    except ValueError as exc:
        _print_error(str(exc))
        return 1
    recommendations = recommend(models)
    if args.recommend:
        payload = {
            agent: recommendations[agent]["model"] for agent in AGENT_ORDER
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    if args.json:
        print(
            json.dumps(
                {
                    "available": models,
                    "recommendations": recommendations,
                    "status": assignment_status(),
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 0
    print(render_recommendations(models, recommendations))
    print("")
    print("apply: write a JSON/YAML mapping, then `python3 -m rtlctl models --apply <file>`")
    print("skip:  `python3 -m rtlctl models --skip` (inherit the parent session model)")
    return 0


def _print_tool_result(result: dict) -> None:
    print(f"status: {result['status']} (exit {result['returncode']})")
    if result.get("stdout"):
        print(result["stdout"])
    if result.get("stderr"):
        print(result["stderr"])


def cmd_lint(args: argparse.Namespace) -> int:
    try:
        result = lint(args.task, top=args.top)
    except Exception as exc:  # noqa: BLE001
        _print_error(str(exc))
        return 1
    _print_tool_result(result)
    return 0 if result["status"] == "pass" else 1


def cmd_synth(args: argparse.Namespace) -> int:
    try:
        result = synthesize(args.task, top=args.top)
    except Exception as exc:  # noqa: BLE001
        _print_error(str(exc))
        return 1
    _print_tool_result(result)
    return 0 if result["status"] == "pass" else 1


def cmd_sim(args: argparse.Namespace) -> int:
    try:
        result = simulate(args.task)
    except Exception as exc:  # noqa: BLE001
        _print_error(str(exc))
        return 1
    _print_tool_result(result)
    return 0 if result["status"] == "pass" else 1


def cmd_formal(args: argparse.Namespace) -> int:
    try:
        results = formal(args.task)
    except Exception as exc:  # noqa: BLE001
        _print_error(str(exc))
        return 1
    failed = False
    for result in results:
        print(f"== {result['config']}: {result['status']}")
        _print_tool_result(result)
        failed = failed or result["status"] != "pass"
    return 1 if failed else 0


def cmd_report(args: argparse.Namespace) -> int:
    path = write_report(args.task)
    print(f"wrote {path}")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    try:
        path, result = write_review(args.task, args.gate)
    except Exception as exc:  # noqa: BLE001
        _print_error(str(exc))
        return 1
    print(f"wrote {path}")
    print(f"recommendation: {result['recommendation']}")
    return 0 if result["recommendation"] == "PASS" else 1


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="rtlctl", description="RTL agent flow controller")
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="create a task skeleton")
    init.add_argument("task")
    init.add_argument("--type", default="greenfield", choices=["greenfield", "legacy", "ip_reuse", "hls"])
    init.add_argument("--title", default=None)
    init.add_argument("--brief", default="")
    init.add_argument(
        "--doc-language",
        default=None,
        choices=["zh-CN", "en"],
        help="Required: ask the user which language to use for the RTL design documents (zh-CN or en).",
    )
    init.set_defaults(func=cmd_init)

    status = sub.add_parser("status", help="show stage status")
    status.add_argument("task")
    status.set_defaults(func=cmd_status)

    validate = sub.add_parser("validate", help="validate manifests and outputs")
    validate.add_argument("task")
    validate.set_defaults(func=cmd_validate)

    stage = sub.add_parser("stage", help="change a stage status")
    stage.add_argument("task")
    stage.add_argument("stage")
    stage.add_argument("--set", required=True)
    stage.set_defaults(func=cmd_stage)

    gate = sub.add_parser("gate", help="approve a human gate")
    gate.add_argument("task")
    gate.add_argument("gate", choices=["G1", "G2", "G3", "ACCEPT"])
    gate.add_argument("--by", required=True)
    gate.add_argument("--note", default=None)
    gate.add_argument("--allow-open-questions", action="store_true")
    gate.add_argument("--review-report", default=None)
    gate.add_argument(
        "--allow-no-review",
        default=None,
        metavar="REASON",
        help="Explicit exception: approve without a review report and record the reason.",
    )
    gate.set_defaults(func=cmd_gate)

    inherit = sub.add_parser(
        "inherit", help="record inherited gates declared in task.yaml"
    )
    inherit.add_argument("task")
    inherit.add_argument("--note", default=None)
    inherit.set_defaults(func=cmd_inherit)

    block = sub.add_parser("block", help="record a blocker and stop the stage")
    block.add_argument("task")
    block.add_argument("stage")
    block.add_argument("--reason", required=True)
    block.add_argument("--owner", required=True)
    block.add_argument("--needed-from", default="human")
    block.set_defaults(func=cmd_block)

    unblock = sub.add_parser("unblock", help="resolve open blockers")
    unblock.add_argument("task")
    unblock.add_argument("stage")
    unblock.add_argument("--resolution", required=True)
    unblock.set_defaults(func=cmd_unblock)

    check = sub.add_parser("toolcheck", help="show EDA tool availability")
    check.add_argument("--json", action="store_true")
    check.set_defaults(func=cmd_toolcheck)

    models_p = sub.add_parser(
        "models",
        help="list available models and recommend/apply per-subagent assignments",
    )
    models_p.add_argument("--status", action="store_true", help="show the local assignment status")
    models_p.add_argument("--recommend", action="store_true", help="print the recommended mapping as JSON")
    models_p.add_argument("--apply", default=None, metavar="FILE", help="apply a user-confirmed JSON/YAML mapping")
    models_p.add_argument("--skip", action="store_true", help="record that the user chose to inherit the parent model")
    models_p.add_argument("--json", action="store_true", help="machine-readable output")
    models_p.add_argument("--models-file", default=None, type=Path, help="read model IDs from a file instead of `opencode models`")
    models_p.set_defaults(func=cmd_models)

    lint_p = sub.add_parser("lint", help="run verilator lint on S5_rtl/rtl")
    lint_p.add_argument("task")
    lint_p.add_argument("--top", default=None)
    lint_p.set_defaults(func=cmd_lint)

    synth = sub.add_parser("synth", help="run yosys synthesis on S5_rtl/rtl")
    synth.add_argument("task")
    synth.add_argument("--top", required=True)
    synth.set_defaults(func=cmd_synth)

    sim = sub.add_parser("sim", help="run make in S6_tb/sim")
    sim.add_argument("task")
    sim.set_defaults(func=cmd_sim)

    formal_p = sub.add_parser("formal", help="run sby configs in S6_tb/formal")
    formal_p.add_argument("task")
    formal_p.set_defaults(func=cmd_formal)

    report = sub.add_parser("report", help="write flow/tasks/<task>/report.md")
    report.add_argument("task")
    report.set_defaults(func=cmd_report)

    review = sub.add_parser("review", help="write a gate review report")
    review.add_argument("task")
    review.add_argument("gate", choices=["G1", "G2", "G3", "ACCEPT"])
    review.set_defaults(func=cmd_review)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
