---
name: RTL Coverage Modeling
description: Define functional coverpoints, cross coverage, code coverage targets, and a waiver policy tied to spec features. Use in S4 and when closing coverage in S6/S8.
---

# RTL Coverage Modeling

## When to use

The verification plan is written, or coverage closure is being reviewed.

## Procedure

1. For each verification feature, define what "covered" means in observable
   terms. Prefer functional coverpoints over code coverage.
2. Define bins that represent meaningful behavior:
   - mode/configuration combinations;
   - boundary values and thresholds;
   - empty/full/near-full conditions;
   - error and recovery paths;
   - backpressure and stall patterns.
3. Add cross coverage only where the interaction matters. A full cross of
   every signal produces noise, not confidence.
4. Define code coverage targets (line/toggle/branch) and state what they do
   not prove.
5. Define the waiver policy: who approves, what evidence is required, and
   where the waiver is recorded.
6. Map each coverpoint back to a `VF-xxx` and `F-xxx`.
7. In S6, collect coverage from the actual regression seeds, not from a
   hand-picked run.
8. In S8, report holes with the scenarios that would close them. Do not
   exclude hard cases by construction.

## Quality bar

- Coverage bins are derived from the spec, not from current RTL behavior.
- Illegal/unreachable bins are explained, not silently dropped.
- Cross coverage has a hypothesis: which interaction could fail?
- Code coverage is reported but not treated as proof of correctness.
- Waivers have a human owner and a rationale.

## Anti-patterns

- A coverpoint for a signal that is constant in the test environment.
- Hitting 100% line coverage while never exercising error recovery.
- Removing a coverpoint because it is hard to hit.
