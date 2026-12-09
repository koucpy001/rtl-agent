---
name: RTL Debug Triage
description: Reproduce a failure, classify it as spec/RTL/TB/tool, localize the earliest divergence, and produce a patch for the owner. Use in S7.
---

# RTL Debug Triage

## When to use

A regression, assertion, lint, synthesis, or formal check fails.

## Procedure

1. Reproduce from the recorded seed and the smallest test. If it does not
   reproduce, treat non-determinism as the bug.
2. Capture the failure signature: time, signal, expected vs actual, assertion
   name, and the last few transactions.
3. Classify:
   - **spec**: requirement is ambiguous or inconsistent;
   - **RTL**: implementation does not match the spec;
   - **TB**: stimulus, monitor, or scoreboard is wrong;
   - **tool**: simulator/lint/formal limitation or version issue;
   - **environment**: missing file, wrong top, stale build.
4. Find the earliest divergence, not the last error. Trace backward from the
   first wrong transaction or state.
5. Form one hypothesis at a time. Change one thing, re-run the minimal
   reproduction, record the result.
6. Write a patch as a diff under `patches/` and name the owner who should apply
   it. Do not edit RTL/TB yourself.
7. After the owner applies the patch, re-run the minimal reproduction and the
   smoke tier.
8. Record the failure and resolution in `failures.yaml`.

## Escalation

Stop and block after three failed fix attempts, or immediately if:

- the root cause is a spec ambiguity;
- the fix requires an interface or register change;
- the failure only appears in full regression and cannot be minimized;
- the tool behavior is inconsistent with its documentation.

## Quality bar

- The classification is supported by evidence, not intuition.
- The reproduction is minimal and reproducible.
- The patch addresses the root cause, not the symptom.
- No test or assertion is weakened to make the failure disappear.
- The same failure cannot silently return in a later regression.
