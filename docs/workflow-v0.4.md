# Workflow v0.4: per-subagent model assignment

Status: implemented.

## Problem

Every subagent inherits the parent session model unless it has an explicit
`model` preference.  That is convenient for a first run, but it ignores the
different roles in the RTL flow: an interviewer, a spec modeler, an RTL coder,
and a signoff auditor do not need the same capability or cost profile.  The
assignment is also user-specific: provider access, budget, and model
availability change per machine.

## Design

### Tool

`python3 -m rtlctl models` is the deterministic entry point:

| Command | Purpose |
|---|---|
| `rtlctl models` | list available models and show one recommendation per subagent |
| `rtlctl models --recommend` | print the recommended mapping as JSON |
| `rtlctl models --status` | show `unassigned`, `assigned`, `skipped`, or `invalid` |
| `rtlctl models --apply <file>` | apply a user-confirmed JSON/YAML mapping |
| `rtlctl models --skip` | record that the user chooses to inherit the parent model |

The available list comes from `opencode models`; it is not hardcoded.  The
recommendation uses a small ordered preference table per role, so it adapts
when a preferred model is unavailable.  A model ID is always validated as
`provider/model` with an optional `#variant`.

### Default policy

`deepseek-v4.1-flash` is the Go workhorse for high-volume execution:
`rtl-designer`, `tb-engineer`, `hls-engineer`, and `ip-integrator`. The critical
content/reasoning stages use a stronger model:

- `spec-modeler`, `arch-explorer`, `microarchitect`, `verif-planner`,
  `gate-reviewer`: `qwen4-max` by default, with `kimi-k3.1-pro` or `step-5` as
  user-selectable alternatives.
- `debug-engineer`: `deepseek-v4-pro`, with `minimax-m4` as the upgrade.
- `design-interviewer`: `gpt-6-luna`, with `claude-haiku-5-5` as the alternative.
- `signoff-auditor`: `claude-haiku-5-5`, with `gpt-6-luna` as the alternative.
- `rtl-designer` / `tb-engineer`: Flash by default; `minimax-m4` or
  `deepseek-v4-pro` for complex work.

The user still chooses each row. Every recommendation is rendered with the
model's strongest known reasoning variant (`#max`, or `#xhigh` where that is
the top setting), so the default is the high-effort configuration. The user may
explicitly choose a lower variant for speed or cost. Model pricing, quota, and
availability are user-specific; see the skill's model-strength table for the
practical hierarchy.

### Local-only state

The tool writes:

- `.opencode/opencode.json`: local `agents.<id>.model` entries;
- `.opencode/model-assignments.json`: timestamp, status, and mapping.

Both are gitignored.  Provider access and cost are user-specific, so they must
not be committed to the project or forced on another user.

### First-use trigger

`rtl-orchestrator` checks `rtlctl models --status` on the first use in a
workspace.  If it is `unassigned`, it loads the `rtl-model-assignment` skill
and asks the user to accept, override, or skip the recommendations.  A
`skipped` record prevents repeated prompts.  `rtlctl init` also prints an
`unassigned` hint so a CLI-only user sees the next step.

### Later reassignment

The user can invoke the `rtl-model-assignment` skill at any time, or say
"reassign models".  The skill lists the current models and recommendations,
asks for a decision, and applies only the confirmed mapping.

## Non-goals

- No automatic model selection without user confirmation.
- No API-key handling; OpenCode auth remains separate.
- No changes to agent prompts, permissions, RTL, specs, or gate state.
- No commit of local assignment files.

## Acceptance

- Unit tests cover discovery, recommendation fallback, apply, skip, status, and
  invalid agent/model rejection (`make test`: 40/40 PASS).
- `rtlctl models --status` reports `unassigned` before the first assignment.
- `rtlctl models --apply` writes local config and preserves unrelated config.
- `rtlctl models --skip` clears workflow model fields and records `skipped`.
- The core-only package includes the tool, skill, and docs, but not local
  assignment files.
