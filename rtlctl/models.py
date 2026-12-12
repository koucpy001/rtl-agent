"""Local per-user subagent model assignment.

The assignment is advisory: the user confirms a mapping, then the CLI writes
OpenCode's local project config and a small status record.  Both files live
under ``.opencode/`` and are intentionally gitignored so model choices do not
force one user's provider or budget on another.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
from pathlib import Path
from typing import Any, Iterable

from .contract import now_iso, project_root

MODEL_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+(?:#[A-Za-z0-9._-]+)?$")
CONFIG_REL = ".opencode/opencode.json"
ASSIGNMENT_REL = ".opencode/model-assignments.json"

# Known reasoning variants.  The assignment tool defaults to the strongest
# variant for every recommendation; a user may still choose a lower one.
VARIANT_RANK = {
    "minimal": 0,
    "none": 1,
    "low": 2,
    "medium": 3,
    "high": 4,
    "xhigh": 5,
    "max": 6,
}
MODEL_VARIANTS: dict[str, tuple[str, ...]] = {
    "opencode-go/deepseek-v4.1-flash": ("none", "low", "medium", "high", "max"),
    "opencode-go/step-5": ("low", "medium", "high", "xhigh", "max"),
    "opencode-go/claude-haiku-5-5": ("none", "low", "medium", "high", "xhigh", "max"),
    "opencode-go/gpt-6-luna": ("none", "low", "medium", "high", "xhigh", "max"),
    "opencode-go/qwen4-max": ("none", "low", "high", "xhigh"),
    "opencode-go/kimi-k3.1-pro": ("low", "high", "max"),
    "opencode-go/deepseek-v4-pro": ("high", "max"),
    "opencode-go/minimax-m4": ("low", "medium", "high", "xhigh", "max"),
    "opencode-go/minimax-m3.1-flash": ("low", "medium", "high", "xhigh", "max"),
    "opencode-go/glm-5.4": ("low", "high", "max"),
    "opencode-go/qwen3.8-flash": ("none", "low", "medium", "xhigh"),
    "opencode-go/grok-4.7": ("low", "medium", "high", "xhigh"),
    "opencode-go/gemini-4-argon": ("low", "medium", "high"),
    "opencode-go/hy4": ("none", "high"),
    "opencode-go/hy4-flash": ("none", "high"),
    "opencode-go/qwen3.7-plus": ("none", "high", "max"),
    "opencode-go/glm-5.3-flash": ("low", "high", "max", "medium", "none"),
    "opencode-go/muse-spark-1.3-contributor": ("minimal", "low", "medium", "high", "xhigh"),
    "opencode/deepseek-v4.1-flash-free": ("low", "high", "max"),
    "opencode/muse-ember-1.1-free": ("minimal", "low", "medium", "high", "xhigh", "max"),
    "opencode/subq-savant-1.4-free": ("low", "high", "max"),
}


# Ordered preferences.  The first available model wins; the user can override
# any row.  Keep IDs as ``provider/model`` because the same model can exist in
# more than one provider.
AGENT_PROFILES: dict[str, dict[str, Any]] = {
    "design-interviewer": {
        "profile": "balanced",
        "rationale": "conversation quality; low volume, so a small upgrade over Flash is worthwhile",
        "preferences": [
            "opencode-go/gpt-6-luna",
            "opencode-go/claude-haiku-5-5",
            "opencode-go/deepseek-v4.1-flash",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "spec-modeler": {
        "profile": "reasoning",
        "rationale": "long-context requirement extraction and register precision; stronger than Flash",
        "preferences": [
            "opencode-go/qwen4-max",
            "opencode-go/kimi-k3.1-pro",
            "opencode-go/gpt-6-luna",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "arch-explorer": {
        "profile": "reasoning",
        "rationale": "architecture trade-off reasoning; use a strong model rather than the workhorse",
        "preferences": [
            "opencode-go/qwen4-max",
            "opencode-go/kimi-k3.1-pro",
            "opencode-go/step-5",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "microarchitect": {
        "profile": "reasoning",
        "rationale": "FSM, pipeline, and timing reasoning; errors here are expensive",
        "preferences": [
            "opencode-go/qwen4-max",
            "opencode-go/kimi-k3.1-pro",
            "opencode-go/deepseek-v4-pro",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "verif-planner": {
        "profile": "reasoning",
        "rationale": "coverage and formal strategy; stronger than Flash",
        "preferences": [
            "opencode-go/qwen4-max",
            "opencode-go/kimi-k3.1-pro",
            "opencode-go/gpt-6-luna",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "rtl-designer": {
        "profile": "workhorse",
        "rationale": "DS 4.1 Flash by default; upgrade to MiniMax M4 or DeepSeek V4 Pro for complex RTL",
        "preferences": [
            "opencode-go/deepseek-v4.1-flash",
            "opencode-go/minimax-m4",
            "opencode-go/deepseek-v4-pro",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "tb-engineer": {
        "profile": "workhorse",
        "rationale": "DS 4.1 Flash by default; upgrade for complex scoreboards or debug",
        "preferences": [
            "opencode-go/deepseek-v4.1-flash",
            "opencode-go/minimax-m4",
            "opencode-go/deepseek-v4-pro",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "debug-engineer": {
        "profile": "coding",
        "rationale": "root-cause analysis benefits from a stronger coding model than Flash",
        "preferences": [
            "opencode-go/deepseek-v4-pro",
            "opencode-go/minimax-m4",
            "opencode-go/deepseek-v4.1-flash",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "signoff-auditor": {
        "profile": "audit",
        "rationale": "evidence audit and hash consistency; precise and cheap enough for the final check",
        "preferences": [
            "opencode-go/claude-haiku-5-5",
            "opencode-go/gpt-6-luna",
            "opencode-go/deepseek-v4.1-flash",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "gate-reviewer": {
        "profile": "reasoning",
        "rationale": "independent review; use a stronger model so weak evidence is not accepted",
        "preferences": [
            "opencode-go/qwen4-max",
            "opencode-go/kimi-k3.1-pro",
            "opencode-go/step-5",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "hls-engineer": {
        "profile": "workhorse",
        "rationale": "HLS contract work; DS 4.1 Flash is sufficient",
        "preferences": [
            "opencode-go/deepseek-v4.1-flash",
            "opencode-go/glm-5.4",
            "opencode-go/qwen3.8-flash",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
    "ip-integrator": {
        "profile": "workhorse",
        "rationale": "IP inventory and wrapper contract; DS 4.1 Flash is sufficient",
        "preferences": [
            "opencode-go/deepseek-v4.1-flash",
            "opencode-go/glm-5.4",
            "opencode-go/qwen3.8-flash",
            "opencode/deepseek-v4.1-flash-free",
        ],
    },
}

AGENT_ORDER = list(AGENT_PROFILES)


def _config_path(root: Path | None = None) -> Path:
    return (root or project_root()) / CONFIG_REL


def _assignment_path(root: Path | None = None) -> Path:
    return (root or project_root()) / ASSIGNMENT_REL


def discover_models(models_file: Path | None = None, command: str | None = None) -> list[str]:
    """Return available model IDs from ``opencode models`` or a text file."""
    if models_file is not None:
        text = models_file.read_text(encoding="utf-8")
    else:
        cmd = command or os.environ.get("RTLCTL_MODELS_CMD", "opencode models")
        try:
            proc = subprocess.run(
                shlex.split(cmd),
                capture_output=True,
                text=True,
                timeout=30,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError(f"cannot run {cmd!r}: {exc}") from exc
        if proc.returncode != 0:
            raise ValueError(
                f"{cmd!r} failed with exit {proc.returncode}: "
                f"{(proc.stderr or proc.stdout).strip()[:500]}"
            )
        text = proc.stdout

    models: list[str] = []
    for line in text.splitlines():
        value = line.strip()
        if not value or value.startswith("#"):
            continue
        if MODEL_RE.match(value) and value not in models:
            models.append(value)
    if not models:
        raise ValueError("no model IDs found; expected provider/model per line")
    return models


def strongest_variant(model: str) -> str | None:
    """Return the strongest known reasoning variant for a base model."""
    base = model.split("#", 1)[0]
    variants = MODEL_VARIANTS.get(base)
    if not variants:
        return None
    return max(variants, key=lambda value: VARIANT_RANK.get(value, -1))


def with_strongest_variant(model: str) -> str:
    """Return ``model#strongest`` when the variant is known, else ``model``."""
    base = model.split("#", 1)[0]
    variant = strongest_variant(base)
    return f"{base}#{variant}" if variant else base


def recommend(models: Iterable[str]) -> dict[str, dict[str, Any]]:
    """Return the recommended model for every subagent in AGENT_ORDER."""
    available = list(dict.fromkeys(models))
    result: dict[str, dict[str, Any]] = {}
    for agent in AGENT_ORDER:
        profile = AGENT_PROFILES[agent]
        base = next(
            (model.split("#", 1)[0] for model in profile["preferences"]
             if model.split("#", 1)[0] in available),
            None,
        )
        selected = with_strongest_variant(base) if base else None
        result[agent] = {
            "model": selected,
            "base_model": base,
            "profile": profile["profile"],
            "rationale": profile["rationale"],
            "available": selected is not None,
        }
    return result


def assignment_status(root: Path | None = None) -> dict[str, Any]:
    """Return the local assignment status without changing any file."""
    path = _assignment_path(root)
    config = _config_path(root)
    if not path.is_file():
        return {
            "status": "unassigned",
            "assigned": False,
            "models": {},
            "config": str(config),
        }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return {
            "status": "invalid",
            "assigned": False,
            "models": {},
            "config": str(config),
            "error": str(exc),
        }
    models = data.get("models") if isinstance(data.get("models"), dict) else {}
    status = data.get("status", "unassigned")
    assigned = status == "assigned" and bool(models) and config.is_file()
    return {
        "status": status,
        "assigned": assigned,
        "models": models,
        "assigned_at": data.get("assigned_at"),
        "source": data.get("source"),
        "config": str(config),
    }


def _load_config(root: Path | None = None) -> dict[str, Any]:
    path = _config_path(root)
    if not path.is_file():
        return {"$schema": "https://opencode.ai/config.json", "agents": {}}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise ValueError(f"local OpenCode config is not valid JSON: {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError(f"local OpenCode config must be a JSON object: {path}")
    data.setdefault("$schema", "https://opencode.ai/config.json")
    if not isinstance(data.get("agents"), dict):
        data["agents"] = {}
    return data


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def apply_assignments(
    mapping: dict[str, str | None],
    root: Path | None = None,
    source: str = "rtlctl models",
) -> dict[str, Any]:
    """Validate and apply a user-confirmed agent -> model mapping."""
    unknown = sorted(set(mapping) - set(AGENT_PROFILES))
    if unknown:
        raise ValueError("unknown agent(s): " + ", ".join(unknown))
    invalid = [
        f"{agent}={model!r}"
        for agent, model in mapping.items()
        if model is not None and not MODEL_RE.match(model)
    ]
    if invalid:
        raise ValueError("invalid model ID(s): " + ", ".join(invalid))
    invalid_variants = []
    for agent, model in mapping.items():
        if not model or "#" not in model:
            continue
        base, variant = model.split("#", 1)
        allowed = MODEL_VARIANTS.get(base)
        if allowed is not None and variant not in allowed:
            invalid_variants.append(f"{agent}={model!r}")
    if invalid_variants:
        raise ValueError(
            "invalid reasoning variant(s): " + ", ".join(invalid_variants)
        )

    config = _load_config(root)
    agents = config["agents"]
    for agent, model in mapping.items():
        entry = agents.setdefault(agent, {})
        if not isinstance(entry, dict):
            raise ValueError(f"local config agents.{agent} must be an object")
        if model is None:
            entry.pop("model", None)
        else:
            entry["model"] = model
    _write_json(_config_path(root), config)

    models = {agent: model for agent, model in mapping.items() if model}
    record = {
        "version": 1,
        "status": "assigned" if models else "skipped",
        "assigned_at": now_iso(),
        "source": source,
        "models": models,
        "note": "local-only; .opencode/opencode.json and this file are gitignored",
    }
    _write_json(_assignment_path(root), record)
    return record


def skip_assignments(root: Path | None = None) -> dict[str, Any]:
    """Clear workflow agent models and record that the user chose to inherit."""
    config = _load_config(root)
    for agent in AGENT_ORDER:
        entry = config["agents"].get(agent)
        if isinstance(entry, dict):
            entry.pop("model", None)
            if not entry:
                config["agents"].pop(agent, None)
    _write_json(_config_path(root), config)
    record = {
        "version": 1,
        "status": "skipped",
        "assigned_at": now_iso(),
        "source": "rtlctl models",
        "models": {},
        "note": "user chose to inherit the parent session model",
    }
    _write_json(_assignment_path(root), record)
    return record


def render_recommendations(models: list[str], recommendations: dict[str, dict[str, Any]]) -> str:
    lines = [
        f"available models: {len(models)}",
        "",
        f"{'agent':<20} {'profile':<10} {'model':<36} rationale",
        f"{'-'*20} {'-'*10} {'-'*36} {'-'*40}",
    ]
    for agent in AGENT_ORDER:
        row = recommendations[agent]
        model = row["model"] or "CHOOSE MANUALLY"
        lines.append(
            f"{agent:<20} {row['profile']:<10} {model:<36} {row['rationale']}"
        )
    return "\n".join(lines)
