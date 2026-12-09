---
name: RTL Formal Planning
description: Select critical control properties, write assumptions and depths, and plan bounded proofs with SymbiYosys. Use in S4 and when a formal target fails.
---

# RTL Formal Planning

## When to use

A control invariant is expensive to cover by simulation, or the verification
plan marks a property as formal.

## Procedure

1. Pick properties that are both important and poorly covered by simulation:
   no overflow, no data loss, no deadlock, mutual exclusion, arbitration
   fairness, FSM legality, and handshake stability.
2. Write each property as a falsifiable assertion. State what a counterexample
   would mean.
3. Define the environment assumptions: input constraints, reset behavior,
   fairness, and any abstraction. Assumptions must be justified; they are not
   a place to hide a bug.
4. Choose the proof mode: bounded proof, unbounded proof, or cover trace.
   Record the depth and why it is sufficient.
5. Write the `.sby` configuration: script, clock, reset, depth, engine, and
   cover statements.
6. Run the proof. If it fails, inspect the counterexample before changing the
   property or assumptions.
7. If it cannot be proven within budget, downgrade to an assertion plus
   directed/random tests, and record the reason and residual risk.
8. Keep formal properties in the same requirement traceability table as the
   simulation features.

## Quality bar

- Each property maps to a `F-xxx` or a protocol invariant.
- Assumptions are explicit and minimal.
- Reset is handled; the proof does not start from an unreachable state.
- A proof pass is not claimed from a cover trace alone.
- Counterexamples are archived with the property.

## SymbiYosys notes

- Use `read -formal` and a top module with assertions.
- Keep the formal top separate from the synthesizable top if needed.
- `sby -f <config>.sby` runs in batch mode.
- Record the tool version in the evidence.
