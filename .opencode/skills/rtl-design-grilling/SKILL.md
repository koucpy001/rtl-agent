---
name: RTL Design Grilling
description: Stress-test S1-S4 requirements, architecture, microarchitecture, and verification-plan decisions with a structured grill record. Use before G1/G2/G3, when a design choice feels under-specified, or when the human asks to be grilled.
---

# RTL Design Grilling

## When to use

- **S1 before G1**: requirements, interface, register map, assumptions.
- **S2 before option selection**: option space, performance/area assumptions.
- **S3 before G2**: FSM, FIFO, reset/CDC, timing, verification hooks.
- **S4 before G3**: must-pass scope, coverage, formal assumptions, evidence.
- Any time the human says "grill me", "grill this design", or "stress-test it".

## Rules

1. Grill the design, not the person. In a live session, ask one question at a
   time and wait for the answer.
2. Every question must change a requirement, assumption, decision, risk, or
   evidence path. Delete questions that do not.
3. Do not invent answers. If the human does not know, record an open question
   or a blocker; do not silently choose.
4. Do not grill formatting, naming style, or tool preferences.
5. Prefer falsifiable questions: "what breaks if...", "how would we know...",
   "which evidence proves...", "what would make us revisit this?".
6. Write the result to `grill.md` in the stage directory. A chat transcript is
   not evidence.
7. If `task.yaml` has `review_policy.design_grilling: true`, `grill.md` is
   required before `ready_for_review`; the gate review checks it.
8. Unresolved items must also appear in the manifest `open_questions`. A
   waiver needs a human owner and a review point.

## Question bank

### S1 - requirements and interface

- Which requirement is most likely to be wrong or incomplete? What is the
  source of truth?
- Which behavior is "obvious" to the author but not written down?
- What must the block never do? Which illegal input combination matters?
- What happens on reset during an active transfer? On abort? On overflow?
- Which register read/write side effect could surprise software?
- Which assumption, if false, changes the interface or register map?
- How will we know the spec is testable before RTL exists?

### S2 - architecture options

- Which requirement actually drives the structure? Which are noise?
- What is the second credible option, and what would make it win?
- Which performance number is an estimate, and what is the assumption behind
  it?
- Where is the critical path guess, and what happens if it is wrong?
- What is the cost of the buffer/FIFO sizing being 2x too small or 2x too big?
- What would force a revisit of this architecture after G2?
- Which risk is accepted rather than mitigated, and by whom?

### S3 - microarchitecture

- Which FSM state is unreachable, and how do we prove it?
- What happens in the illegal state? Is recovery tested or assumed?
- Which FIFO boundary is most likely to break: full, empty, simultaneous
  push/pop, or reset while non-empty?
- Which same-cycle priority is ambiguous: APB write vs internal event, set vs
  clear, push vs pop?
- Which reset is asynchronous, which is synchronous, and where are the
  synchronizers?
- Which timing number is an estimate, and which path would you cut first?
- Which internal signal must be exposed for verification, and why?
- What is the smallest test that would catch a real bug in this design?

### S4 - verification plan

- Which must-pass feature has the weakest evidence path?
- Which requirement is only checked by "it did not crash"?
- Which coverage bin can be hit without exercising the real interaction?
- Which formal property has an assumption that could hide the bug?
- Which scenario is missing: reset, error, backpressure, boundary, or
  concurrency?
- Which waiver would be hardest to defend at ACCEPT?
- Does the seed budget actually exercise the random space, or only the same
  paths repeatedly?
- What evidence would convince a skeptical reviewer in five minutes?

## Output format

Write `grill.md` in the stage directory:

| ID | Question | Answer / evidence | Decision | Status | Owner |
|---|---|---|---|---|---|
| GQ-S1-01 | | | | resolved / open / waived | |

Then add:

- **Unresolved items**: links to `open_questions` or blockers.
- **Decisions changed**: what changed because of the grill.
- **Gate impact**: what the reviewer must check at G1/G2/G3.

## Red flags

- Every answer is "yes" or "it is fine" with no evidence.
- A risk is waived without an owner or review point.
- A question is answered by changing the test instead of the design.
- The grill record is written after the gate, not before it.
- The same questions are copied between stages without stage-specific content.
