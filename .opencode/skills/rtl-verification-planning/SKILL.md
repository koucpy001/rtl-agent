---
name: RTL Verification Planning
description: Derive verification features and scenarios from every spec requirement, choose methods, and define must-pass evidence. Use in S4 before RTL and TB implementation.
---

# RTL Verification Planning

## When to use

S4 starts, or the spec/microarchitecture changes enough to invalidate the
current plan.

## Procedure

1. Read `spec.md`, `regmap.yaml`, and `microarch.md`. Build a feature list from
   `F-xxx` requirements, not from the RTL module list.
2. Assign `VF-xxx` to each feature. Split a feature until one scenario can
   pass or fail it.
3. Choose the cheapest sufficient method:
   - directed: known corner cases, reset, mode matrix;
   - constrained random: combinations, backpressure, timing interleavings;
   - assertion: local protocol invariants;
   - formal: control properties that simulation covers poorly;
   - analysis: arithmetic or structural properties not worth simulating.
4. Write `VS-xxx` scenarios with stimulus, expected result, and pass/fail
   criteria. Include reset, error, overflow/underflow, abort, and boundary
   values.
5. Mark `must_pass: true` only where a failure blocks signoff. Everything else
   needs a reason.
6. Define coverage in `coverage.yaml`: functional coverpoints, cross coverage,
   code coverage targets, and waiver policy.
7. Define formal targets in `formal.yaml`: property, assumptions, depth, cover
   trace, and fallback if the proof fails.
8. Define regression tiers and seeds: smoke (directed + 10 seeds, under two
   minutes), full (100+ seeds + formal + lint + synthesis).
9. Define the evidence required for each must-pass item and the hard signoff
   gates.
10. Check the plan against the compute budget; call out anything that will not
    fit.
11. Waivers are proposals at G3. Keep them `open` with `proposed_waiver`,
    impact, owner, and review point. Do not pre-approve a waiver or mark it
    `waived`; the human G3 reviewer records `waived_by`.

## Quality bar

- Every `F-xxx` maps to at least one `VF-xxx`.
- Every `VF-xxx` has a scenario or a formal property.
- Every must-pass item has an evidence path.
- The plan includes negative and error cases, not only the happy path.
- The plan does not assume the RTL structure it is supposed to verify.

## Outputs

`vplan.yaml`, `coverage.yaml`, `formal.yaml`, `signoff.yaml`.
