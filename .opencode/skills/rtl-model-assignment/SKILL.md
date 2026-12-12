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
3. **Ask the user.** Use the `question` tool. Offer:
   - accept all recommendations;
   - customize one or more agents;
   - skip/inherit the parent session model;
   - cancel.
   The user makes the final decision. Do not apply a mapping silently.
4. **Apply a confirmed mapping.** Write a temporary JSON/YAML file outside the
   repo, for example:
   ```json
   {
     "models": {
       "design-interviewer": "opencode-go/gpt-6-luna",
       "spec-modeler": "opencode-go/qwen4-max",
       "rtl-designer": "opencode-go/deepseek-v4-pro",
       "hls-engineer": "opencode-go/glm-5.4"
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

- **User decides.** Listing and recommending is automatic; applying requires
  explicit confirmation.
- **One assignment per subagent.** Do not assign the same model to every agent
  just to simplify; use the profile rationale.
- **Do not edit agent prompts/permissions.** This skill only writes the local
  `model` fields.
- **No provider secrets.** Do not ask for or write API keys; OpenCode auth is
  managed separately.
- **Reassigning is normal.** Rerun this skill when models or budgets change.
- **First-use only once.** A `skipped` record counts as a decision; do not nag
  on every session.

## Suggested profiles

| Agent | Profile | Reason |
|---|---|---|
| `design-interviewer` | balanced | conversational questioning |
| `spec-modeler` | reasoning | long-context requirements and register precision |
| `arch-explorer` | reasoning | architecture trade-offs |
| `microarchitect` | reasoning | FSM/timing/microarchitecture |
| `verif-planner` | reasoning | coverage and formal strategy |
| `rtl-designer` | coding | RTL implementation and debug |
| `tb-engineer` | coding | cocotb/Python/RTL debug |
| `debug-engineer` | coding | root-cause analysis |
| `signoff-auditor` | reasoning | evidence and hash audit |
| `gate-reviewer` | reasoning | independent review |
| `hls-engineer` | contract | HLS contract, cost-efficient |
| `ip-integrator` | contract | IP wrapper contract, cost-efficient |
