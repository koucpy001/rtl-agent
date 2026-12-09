---
name: RTL Manifest Contract
description: Fill and validate stage manifests, keep single-writer ownership, and use rtlctl status/validate/stage commands. Use at the start and end of every stage.
---

# RTL Manifest Contract

## When to use

Every stage start, handoff, blocker, or completion. The manifest is the
machine-checkable part of the handoff; prose in chat is not a contract.

## Required fields

`task`, `stage`, `owner`, `status`, `gate`, `version`, `created_at`,
`updated_at`, `inputs`, `outputs`, `assumptions`, `open_questions`,
`evidence`, `blockers`.

## Status values

| Status | Meaning |
|---|---|
| `draft` | Work has not started. |
| `in_progress` | Owner is working. |
| `ready_for_review` | Required outputs exist; gate review can start. |
| `approved` | A human approved the gate (or S0 was accepted). |
| `blocked` | Cannot proceed; see blockers. |
| `superseded` | Replaced by a newer version; keep for history. |

## Rules

1. One file has one writer. Do not edit another owner's stage directory.
2. Record inputs with their paths; add `sha256` when the input is frozen.
3. Record outputs with relative paths. The gate checks both the declared list
   and the stage's required outputs.
4. Every assumption that can invalidate the design goes in `assumptions`.
5. Every unresolved question goes in `open_questions` with `status: open`.
   Resolve it or waive it with a reason before the gate.
6. Every blocker goes in `blockers` with `owner`, `needed_from`, and evidence
   of what was tried. A blocked stage does not quietly continue.
7. Gate approval is human-only. Agents may set `ready_for_review`, never
   `approved`, for a gated stage.
8. Do not mark an open question `resolved` or `waived` before the human gate.
   Use `status: open` with `proposed_resolution` or `proposed_waiver`; the gate
   reviewer records the final `resolved_by` or `waived_by`.

## Commands

```bash
python -m rtlctl status <task>
python -m rtlctl validate <task>
python -m rtlctl stage <task> <stage> --set ready_for_review
python -m rtlctl block <task> <stage> --reason "..." --owner <agent>
python -m rtlctl report <task>
```

Do not run `rtlctl gate`; ask the human reviewer.

## Checklist

- [ ] Owner matches the stage definition.
- [ ] Status reflects reality, not optimism.
- [ ] Outputs exist before `ready_for_review`.
- [ ] Open questions are visible to the next stage.
- [ ] No blocker is hidden in chat.
