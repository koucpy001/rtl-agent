---
name: RTL SVA and Assertions
description: Write protocol invariants and control assertions that are falsifiable, reset-aware, and compatible with Verilator/Yosys. Use in S6 and formal targets.
---

# RTL SVA and Assertions

## When to use

A protocol invariant, FSM legality, or control property needs continuous
checking, or a formal property is being prepared.

## Procedure

1. State the invariant in words first, including the environment assumption.
   If it cannot be stated precisely, it is not ready to be an assertion.
2. Choose the form:
   - immediate assertion for combinational invariants;
   - concurrent assertion for handshake/sequence properties;
   - cover property for reachability/liveness evidence.
3. Define the clocking event and reset disable. An assertion that fires during
   reset is noise.
4. Bound the property: use `|->` for same-cycle implication, `|=>` for
   next-cycle, and explicit windows for multi-cycle behavior.
5. Avoid vacuous passes. Add a cover property for the antecedent.
6. Check tool compatibility: Verilator supports a subset of SVA; Yosys formal
   supports a subset. Keep formal properties in a separate bind file if the
   synthesizable RTL would be polluted.
7. On failure, report the assertion name, time, seed, and a waveform window.
8. Review assumptions with the verification planner; an over-constrained
   assertion proves nothing.

## Quality bar

- Each assertion maps to a spec requirement or protocol rule.
- Antecedent reachability is covered.
- Reset and X behavior are defined.
- No assertion is disabled globally to make a regression green.
- Formal and simulation use the same property where possible.

## Common mistakes

- `assert (valid |-> ready)` without stating when ready is guaranteed.
- A cover property that can never hit.
- An assumption that excludes the exact corner case being verified.
