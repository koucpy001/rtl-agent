---
name: RTL Legacy Optimization
description: Capture a baseline, add characterization tests, and improve existing RTL incrementally without changing behavior. Use for legacy fix/refactor/PPA tasks.
---

# RTL Legacy Optimization

## When to use

The task type is `legacy`: an existing block needs a bug fix, refactor, timing
improvement, area reduction, or lint cleanup.

## Procedure

1. Capture the baseline before changing anything:
   - existing tests and their pass/fail state;
   - lint and synthesis reports;
   - area/timing/power numbers if available;
   - known errata and undocumented behavior.
2. If no characterization tests exist, write them first. The baseline is the
   contract; do not refactor against an unverified behavior.
3. Identify the actual bottleneck or defect. Separate behavior-preserving
   refactors from behavior changes.
4. Make one incremental change at a time. After each change:
   - run the characterization tests;
   - run lint/synthesis;
   - compare PPA and resource numbers with the baseline.
5. For timing/area changes, record before/after numbers and the tool version.
   Do not claim an improvement from a different synthesis configuration.
6. Keep a rollback point (commit or patch) for every accepted change.
7. If a behavior change is required, treat it as a spec change: update the
   spec, get G1 re-approval, then update the tests.
8. Record residual risks and any behavior that could not be preserved.

## Quality bar

- The baseline is measured, not remembered.
- Refactor and behavior change are never mixed in one patch.
- Equivalence is checked on the tests that existed before the change.
- PPA claims include the exact tool and constraints.
- Undocumented behavior is either preserved or explicitly retired.

## Anti-patterns

- Rewriting the block and calling it an optimization.
- Deleting a failing test because it was "already broken".
- Comparing area numbers from different synthesis settings.
