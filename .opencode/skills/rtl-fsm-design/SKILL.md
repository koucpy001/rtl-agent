---
name: RTL FSM Design
description: Specify FSMs with explicit states, transitions, outputs, illegal-state recovery, and reset behavior. Use during microarchitecture or RTL implementation.
---

# RTL FSM Design

## When to use

A module has sequential control, protocol sequencing, or mode changes.

## Procedure

1. List states and the exact condition for every transition. Use a table or
   diagram; do not leave transitions implicit.
2. Define outputs per state (Moore) or per transition (Mealy). State which
   style is used and why.
3. Define reset state and reset behavior for every output.
4. Define illegal/unreachable states and the recovery action. For one-hot or
   encoded FSMs, state how illegal encodings are detected.
5. Define how the FSM handles a new request while busy, abort, flush, and
   error.
6. Check for deadlocks, livelocks, unreachable states, and transitions that
   depend on an impossible combination.
7. Add assertions: legal state set, one-hot if applicable, no transition on
   reset, and progress/liveness where required.
8. Implement with a clear next-state block and a registered state block. Avoid
   combinational outputs that create loops with the next-state logic.

## Checklist

- [ ] Every state has a defined entry and exit.
- [ ] Every transition condition is expressible in RTL.
- [ ] Reset is asynchronous assert / synchronous deassert if required.
- [ ] Illegal states have a documented recovery.
- [ ] Outputs are glitch-safe for the receiving logic.
- [ ] Assertions cover the protocol invariants, not just the happy path.

## Common bugs

- A transition that depends on a signal that is only valid in another state.
- An output that is combinationally derived from a state and an input,
  causing a loop with the next-state logic.
- A "default" branch that silently hides an illegal state.
