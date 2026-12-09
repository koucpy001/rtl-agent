---
name: RTL Spec Modeling
description: Turn a request into a testable specification with stable requirement IDs, interface contract, timing, reset, and error behavior. Use in S1 before architecture or RTL work.
---

# RTL Spec Modeling

## When to use

S1 starts, or the spec changes after G1 and needs a new review.

## Procedure

1. Read the task brief and every source document. Separate facts from
   assumptions.
2. Write the purpose and the user-visible behavior first. Do not start from
   register fields or RTL structure.
3. Build the interface table: signal, direction, width, clock/reset domain,
   protocol, and description. Include valid/ready or request/response rules.
4. Assign stable `F-xxx` IDs to functional requirements. Each one must be
   testable and have a source. Split compound requirements.
5. Specify timing and performance: latency, throughput, clock domains, reset
   behavior, and any ordering guarantee.
6. Specify errors and corner cases: overflow, underflow, invalid
   configuration, abort, interrupt clear, and recovery.
7. State what the block must never do. Negative requirements catch bugs that
   positive feature lists miss.
8. Put every ambiguity in `open_questions.md` with the decision owner. Do not
   resolve an interface ambiguity by choosing a convenient answer.
9. Build the traceability table: requirement -> source -> verification intent.
10. Review with the human at G1.

## Quality bar

- No "TBD", "etc.", "handle appropriately", or "as needed".
- Every signal has width, direction, and reset behavior.
- Every requirement has an ID and a source.
- Every assumption is either confirmed or converted to an open question.
- The verification planner can derive features without re-reading the request.

## Outputs

`spec.md`, `open_questions.md`, and the manifest updates. `regmap.yaml` and
`model.py` are produced by the companion skills.

## Do not

- Write RTL or a testbench.
- Hide an interface change inside an implementation note.
- Treat a standard's default as obvious if it affects sampling or reset.
