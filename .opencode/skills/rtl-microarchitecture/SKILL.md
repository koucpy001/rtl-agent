---
name: RTL Microarchitecture
description: Partition a block into datapath, control, storage, interfaces, FSMs, and timing budgets, and produce a coding plan. Use in S3 after architecture selection.
---

# RTL Microarchitecture

## When to use

S3 starts, or an RTL change alters module boundaries, FSMs, or timing.

## Procedure

1. Read the approved spec, register map, and architecture decision.
2. Partition into datapath, control, and storage. Name every module and write
   one sentence of responsibility.
3. Define module interfaces: direction, width, valid/ready or request/response
   rules, clock/reset, and reset values.
4. Draw every FSM with states, transitions, outputs, illegal states, and
   recovery. State Moore vs Mealy.
5. Size every buffer/FIFO: depth, thresholds, overflow/underflow behavior, and
   why the depth is sufficient.
6. Define the pipeline: stages, register placement, and hazards. Identify the
   paths that need a cut.
7. Define clock/reset strategy and any CDC/RDC plan. For a single clock, still
   specify reset assertion/deassertion and synchronization.
8. Write the coding plan: module -> file, parameters, coding rules, and
   ownership.
9. Define verification hooks: internal signals, assertions, coverage points,
   and debug counters. A hook that is not planned may not exist in RTL.
10. Trace every `F-xxx` to a module and a hook. Flag orphans.

## Quality bar

- A designer can implement without re-deciding architecture.
- No interface is described only by a signal list; protocol rules are stated.
- Every FSM has an illegal-state strategy.
- Every FIFO has a depth rationale.
- Timing numbers are estimates with assumptions.
- Verification hooks are defined before RTL.

## Outputs

`microarch.md`, `fsm.md`, `timing.md`, `coding_plan.md`.
