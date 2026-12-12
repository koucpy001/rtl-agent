---
name: RTL Model Assignment
description: List currently available OpenCode models, recommend a model per RTL subagent, ask the user to confirm or override, and write a local gitignored assignment. Use on the first workflow run and whenever the user wants to reassign models.
---

# RTL Model Assignment

## When to use

- **First workflow use** in a workspace: the orchestrator checks
  `python3 -m rtlctl models --status`; if the result is `unassigned`, run this
  skill before S1.
- The user says "assign models", "reassign models", "change the subagent
  model", or "which model should each agent use?".
- A model is removed, rate-limited, too expensive, or produces poor results.

This skill changes only local model preferences. It never changes agent
permissions, prompts, source code, specs, or gate state.

## Procedure

1. **Check status**:
   ```bash
   python3 -m rtlctl models --status
   ```
   If `assigned`, show the current mapping and ask whether to keep, change, or
   clear it. If `skipped`, ask whether to assign now or keep inheriting.
2. **List available models + recommendations**:
   ```bash
   python3 -m rtlctl models
   python3 -m rtlctl models --recommend
   ```
   `rtlctl` calls `opencode models` for the authoritative list. Present:
   - agent name;
   - recommended model;
   - profile (`reasoning`, `coding`, `balanced`, `contract`);
   - one-line rationale.
3. **Ask per subagent.** Present one row per subagent and ask the user to
   choose a model for **each** agent. The recommendation is only the default
   value shown on that row; there is no "accept all" shortcut. Use the
   `question` tool with one question per agent, each offering:
   - the recommended model, rendered with its strongest known reasoning
     variant (e.g. `deepseek-v4.1-flash#max`, `qwen4-max#xhigh`);
   - two or three relevant alternatives for that role;
   - inherit the parent session model;
   - a custom `provider/model` answer.
   The user makes the final decision for every row. Do not apply a mapping
   silently. If the user wants a cheaper/faster setting, they may choose a
   lower variant explicitly (e.g. `#high` or `#medium`).
4. **Apply a confirmed mapping.** Write a temporary JSON/YAML file outside the
   repo, for example:
   ```json
   {
     "models": {
       "design-interviewer": "opencode-go/deepseek-v4.1-flash#max",
       "spec-modeler": "opencode-go/step-5#max",
       "rtl-designer": "opencode-go/deepseek-v4.1-flash#max",
       "signoff-auditor": "opencode-go/claude-haiku-5-5#max"
     }
   }
   ```
   Use `null` or omit an agent to inherit the parent model. Then:
   ```bash
   python3 -m rtlctl models --apply /tmp/rtl-models.json
   ```
5. **Verify**:
   ```bash
   python3 -m rtlctl models --status
   ```
   Confirm the chosen IDs exist in `opencode models`. OpenCode reloads config
   live; a restart is not required.
6. **Skip** when the user wants no assignment:
   ```bash
   python3 -m rtlctl models --skip
   ```
   This records `skipped`, so the orchestrator does not ask again on every
   session.

## Files written

| File | Purpose | Git |
|---|---|---|
| `.opencode/opencode.json` | local `agents.<id>.model` entries | ignored |
| `.opencode/model-assignments.json` | assignment timestamp, status, mapping | ignored |

Both are per-user. Provider access and cost are user-specific, so never commit
them. Do not edit the tracked root `opencode.json` for model choices.

## Rules

- **User decides per subagent.** Listing and recommending is automatic, but
  every agent's model must be chosen by the user; there is no bulk-accept path.
- **Strongest reasoning by default.** Every recommendation includes the
  model's strongest known variant (`#max` or `#xhigh`); the user may explicitly
  choose a lower variant for speed/cost.
- **One assignment per subagent.** Do not assign the same model to every agent
  just to simplify; use the profile rationale and the user's per-row choice.
- **Do not edit agent prompts/permissions.** This skill only writes the local
  `model` fields.
- **No provider secrets.** Do not ask for or write API keys; OpenCode auth is
  managed separately.
- **Reassigning is normal.** Rerun this skill when models or budgets change.
- **First-use only once.** A `skipped` record counts as a decision; do not nag
  on every session.

## OpenCode Go model strengths

Use this as a practical hierarchy, not a benchmark claim. Prices and Go request
estimates come from the public OpenCode Go catalogue; benchmark details are from
Artificial Analysis where available. Hosted speed and quota differ from a
vendor's own API. The user decides per subagent.

| Model | Practical strength | Cost / quota signal |
|---|---|---|
| `deepseek-v4.1-flash` | **Go workhorse**: fast, 1M context, good for routine RTL, TB, contract, and bulk edits; lower ceiling on hard reasoning | $0.15/$0.60, ~43k req/5h |
| `gpt-6-luna` | cheap generalist; good conversational/SciCode utility, not the strongest coding model | $0.10/$0.50, ~4.2k req/5h |
| `claude-haiku-5-5` | precise mid-tier; good for audit, review, and questioning | $0.10/$0.50, ~3.8k req/5h |
| `deepseek-v4-pro` | coding/debug upgrade over Flash; good for root-cause work | $0.66/$1.98, ~1k req/5h |
| `minimax-m4` | strong agentic/coding model; upgrade for complex RTL/TB/debug | $0.80/$3.10, ~790 req/5h |
| `qwen4-max` | strong reasoning/long-context; good for spec, architecture, microarchitecture, verification, and gates | $1.50/$4.50, ~463 req/5h |
| `kimi-k3.1-pro` | premium long-context/code reasoning; alternative to Qwen4 Max | $2.00/$10.00, ~588 req/5h |
| `gemini-4-argon` | top-end reasoning, but very expensive; reserve for exceptional cases | $4.00/$20.00, ~142 req/5h |
| `step-5` | strong mid-tier reasoning; cheaper than Qwen4 Max/Kimi | $1.00/$2.70, ~1.7k req/5h |
| `glm-5.4` | capable but quota-expensive; not a default | $1.40/$4.40, ~198 req/5h |
| `minimax-m3.1-flash` / `qwen3.8-flash` | cheap coding/utility alternatives | ~$0.15 input, several thousand req/5h |
| free models | zero cost, variable quality/availability | use only if the user accepts the variance |

**Default policy:** `deepseek-v4.1-flash` for high-volume execution
(`rtl-designer`, `tb-engineer`, `hls-engineer`, `ip-integrator`). Upgrade the
critical reasoning/content stages to `qwen4-max` (or `kimi-k3.1-pro` / `step-5`
when the user prefers them). Use `deepseek-v4-pro` or `minimax-m4` for debug;
use `gpt-6-luna` or `claude-haiku-5-5` for interview/audit.

## Suggested profiles

`rtlctl models` renders the default with the strongest known variant. The
table shows the base model; choose a lower variant explicitly if needed.

| Agent | Default | Stronger / alternative |
|---|---|---|
| `design-interviewer` | `gpt-6-luna` | `claude-haiku-5-5` |
| `spec-modeler` | `qwen4-max` | `kimi-k3.1-pro` |
| `arch-explorer` | `qwen4-max` | `kimi-k3.1-pro`, `step-5` |
| `microarchitect` | `qwen4-max` | `kimi-k3.1-pro`, `deepseek-v4-pro` |
| `verif-planner` | `qwen4-max` | `kimi-k3.1-pro`, `gpt-6-luna` |
| `rtl-designer` | `deepseek-v4.1-flash` | `minimax-m4`, `deepseek-v4-pro` |
| `tb-engineer` | `deepseek-v4.1-flash` | `minimax-m4`, `deepseek-v4-pro` |
| `debug-engineer` | `deepseek-v4-pro` | `minimax-m4` |
| `signoff-auditor` | `claude-haiku-5-5` | `gpt-6-luna` |
| `gate-reviewer` | `qwen4-max` | `kimi-k3.1-pro`, `step-5` |
| `hls-engineer` | `deepseek-v4.1-flash` | `glm-5.4`, `qwen3.8-flash` |
| `ip-integrator` | `deepseek-v4.1-flash` | `glm-5.4`, `qwen3.8-flash` |
