---
name: RTL Design Interview
description: Interview the human about RTL design intent with the grilling and rtl-design-grilling skills, then persist decisions in S0_intake/interview.md. Use at S0 and when spec, architecture, or verification direction is ambiguous.
---

# RTL Design Interview

## When to use

- S0, after the task brief and design-document language are known, before S1.
- A re-interview when the interface, reset/error behavior, performance target,
  or must-pass verification scope changes.
- The human says "ask me what I actually want", "grill me", or "make sure the
  design direction is right".

Use the built-in `grilling` skill for the interaction discipline and
`rtl-design-grilling` for the S1-S4 question bank. This skill adds the S0
intent interview and the persisted decision table.

## Rules

1. **One question at a time.** Ask with the `question` tool, then wait. Do not
   batch, and do not answer for the human.
2. **Grill the design, not the person.** Ask about intent, interfaces,
   behavior, evidence, and risk; not naming style or tool preferences.
3. **Every question must change something.** If the answer cannot change a
   requirement, assumption, decision, risk, or evidence path, delete it.
4. **Do not invent answers.** "I do not know" becomes an `open` row and an S0
   manifest open question; it is not a decision.
5. **Record before moving on.** A chat transcript is not evidence; write each
   answer to `S0_intake/interview.md`.
6. **Stop when the marginal value is low.** At least five substantive
   questions for a new task; typically 8-15. Re-interviews cover only the
   changed area.
7. **Never edit design or RTL.** The interviewer owns only
   `S0_intake/interview.md`; the stage owner applies decisions to spec,
   architecture, vplan, or RTL.

## Question bank

### Intent and success

- What user-visible or system-level problem does this block solve?
- What is the one behavior that must never happen?
- Which behavior is "obvious" to you but not written down?
- What would make you reject the design even if all tests pass?
- What is explicitly out of scope for this task?

### Interface and registers

- Which external interface is fixed, and which can still change?
- Which register/field side effect could surprise software?
- What happens on an illegal, unmapped, or misaligned access?
- Which byte-strobe or read-after-write behavior is required?
- Which reserved bits must read 0 and ignore writes?

### Reset, error, and concurrency

- Which reset is asynchronous, and how many clock edges release it?
- What happens if reset arrives during a transfer?
- Which same-cycle race matters: set vs clear, read vs write, push vs pop?
- Which channel may be backpressured independently, and for how long?
- What must happen when two sources or two channels are active together?

### Performance and implementation

- Which latency is fixed, and which is an estimate?
- Which throughput number matters, and what is the workload?
- What buffer/FIFO size is required, and what happens at full/empty?
- Is there a hard clock, area, power, or tool constraint?
- Which architecture assumption would force a re-plan if wrong?

### Verification expectations

- Which must-pass behavior needs formal proof, and which can be simulation?
- Which error, boundary, or concurrency case must be covered first?
- What evidence would convince a skeptical reviewer in five minutes?
- Which residual risk would you accept, and who owns it?
- What would make you revisit the spec, architecture, or verification plan?

## Output format

Write `S0_intake/interview.md`:

```markdown
| ID | Question | Answer | Decision | Status | Owner | Affects |
|---|---|---|---|---|---|---|
| DI-001 | ... | ... | ... | resolved | user | S1/F-003 |
```

- `Status`: `resolved` | `open` | `waived`.
- `resolved`: the answer is actionable and the decision is recorded.
- `open`: needs a human decision; mirror into the S0 manifest
  `open_questions`.
- `waived`: a human owner and a waiver reason are recorded.
- `Affects`: the requirement/stage that consumes the decision.

## Handoff

Return to the orchestrator:

- counts of resolved/open/waived;
- decisions that change S1-S4;
- open questions and who must answer them;
- whether the design direction is ready for S1.

Do not approve a gate. G1/G2/G3/ACCEPT remain human decisions.
