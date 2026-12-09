---
name: RTL Behavioral Model
description: Write an executable Python reference model for scoreboards and early spec checks, with explicit cycle-accuracy limits. Use in S1 and reuse it in the TB.
---

# RTL Behavioral Model

## When to use

The verification plan needs an oracle, or the spec needs to be executable
before RTL exists.

## Procedure

1. Choose the model boundary: transaction-level, cycle-approximate, or
   cycle-accurate. State the choice and its limits.
2. Define the API the TB will call: reset, configure, push, pop, step, and
   observe. Keep it independent of RTL signal names.
3. Implement the behavior from `F-xxx` requirements, not from an imagined RTL
   structure.
4. Handle the corner cases explicitly: full/empty, thresholds, mode changes,
   abort, and reset during a transfer.
5. Make the model deterministic. Any randomness must be seedable and recorded.
6. Write a small self-test that covers normal operation and at least one
   corner case. The model is code; it needs its own check.
7. Record known deviations from RTL semantics, especially timing and X
   behavior. A model that silently ignores X is a verification risk.
8. Keep `model.py` importable by the TB; do not duplicate the logic in the
   testbench.

## Quality bar

- The model can run without the RTL.
- The TB uses the same model the spec was checked against.
- Cycle accuracy is claimed only where it is true.
- Every mismatch report includes expected, actual, seed, and time.
- The model does not encode "whatever the RTL currently does".

## Outputs

`model.py`, a short model-notes section in `spec.md` or `model_notes.md`, and
manifest evidence.
