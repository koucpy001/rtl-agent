# Workflow v0.3 Backlog

Status: design-interview slice implemented; carry-over items remain proposed.
v0.2 P0 acceptance is complete.

## 1. Interactive design interview ("grill me")

### Status

**Implemented (v0.3 development).**

### Problem

v0.2 required `rtl-design-grilling` and a stage-local `grill.md` for S1-S4,
but the deterministic check only verified that the file exists. The built-in
`grilling` skill was opt-in, and a chat transcript is not evidence.

### Implementation

- New subagent `design-interviewer`: asks the human one question at a time
  with the built-in `grilling` skill and the `rtl-design-interview` question
  bank; writes `S0_intake/interview.md`; never edits spec/architecture/RTL/TB.
- New skill `rtl-design-interview`: combines `grilling` discipline with the
  S1-S4 `rtl-design-grilling` question bank and the persisted decision table.
- New template `interview.md` (zh-CN and en).
- `rtlctl init` sets `review_policy.design_interview: true` and
  `design_interview_min_questions: 5`.
- `rtlctl review` checks the interview at G1/G2/G3: all rows must be
  `resolved` or `waived`, with at least the configured minimum question count.
- The orchestrator routes to the interviewer at S0 and re-interviews when the
  interface, reset/error behavior, performance target, or must-pass scope
  changes.

### Non-goals

- No automatic gate approval. G1/G2/G3/ACCEPT remain human decisions.
- No natural-language grading. Checks are structural, with reviewer judgment
  for substance.

### Acceptance

- Unit tests cover missing, malformed, too-short, open, and waived interview
  rows (`make test`: 31/31 PASS).
- A new task cannot pass G1 without a resolved/waived interview record.
- Existing tasks without `review_policy.design_interview` are not re-checked
  or rewritten; AXI_LITE_REGFILE evidence is unchanged.
- `scripts/verify_package.sh` passes on the committed core-only package.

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
