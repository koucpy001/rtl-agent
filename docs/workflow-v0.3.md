# Workflow v0.3 Backlog

Status: proposed for the next round. v0.2 P0 acceptance is complete.

## 1. Interactive grilling integration ("grill me")

### Problem

v0.2 requires `rtl-design-grilling` and a stage-local `grill.md` for S1-S4,
but the deterministic check only verifies that the file exists. The built-in
`grilling` skill is opt-in, and a chat transcript is not evidence.

### Goals

- Define when the agent must ask the human to be grilled, and when a
  self-grill with recorded assumptions is sufficient.
- Persist interactive questions and answers into `grill.md` with stable IDs,
  decision, status, and owner.
- Add deterministic checks for `grill.md`:
  - required table header;
  - allowed status values;
  - no `open` or `pending` status when the stage moves to `ready_for_review`;
  - a minimum question count per stage;
  - every unresolved item mirrored in the manifest `open_questions`.
- Add a gate-review checklist item for grill quality so an empty or stubbed
  `grill.md` cannot pass.
- Keep backward compatibility: tasks without
  `review_policy.design_grilling` are not re-checked or rewritten.

### Non-goals

- No automatic gate approval. G1/G2/G3/ACCEPT remain human decisions.
- No natural-language grading. Checks are structural, with reviewer judgment
  for substance.

### Acceptance

- Unit tests cover missing, malformed, empty, and unresolved `grill.md`.
- The AXI_LITE_REGFILE S1-S3 records (33, 18, and 24 questions) either remain
  valid under the new checks or have a documented migration.
- v0.2 fixture evidence and approved gates are not rewritten.

## 2. Carry-over from v0.2

These are known boundaries, not v0.2 failures. They need a new scope decision.

- **W-04 `rtlctl trace` / W-08 S0 task brief.** v0.2 P0 delivered the core flow,
  package self-check, review enforcement, and AXI-Lite acceptance; trace and the
  S0 brief template were explicitly deferred.
- **S6 results-path safety.** The generated S6 Makefile defaults
  `RESULTS_DIR`/`S6_RESULTS_DIR` to the stage evidence directory. A rerun must
  redirect both explicitly; S7 hit this once and restored the files
  byte-for-byte. The next round should default to a scratch path and refuse to
  overwrite an existing evidence directory without an explicit override.
- **Stage finalization.** S5/S6/S7 remain `ready_for_review` and are covered by
  the ACCEPT gate. A future workflow could add an explicit post-ACCEPT stage
  close-out without changing their hashed evidence.
