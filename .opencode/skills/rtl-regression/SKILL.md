---
name: RTL Regression
description: Run smoke and full regressions, manage seeds and parallel workers, preserve failure artifacts, and report pass/fail without hiding failures. Use in S6/S7.
---

# RTL Regression

## When to use

A change is ready for checking, or a full regression is due.

## Tiers

| Tier | Content | Budget |
|---|---|---|
| smoke | directed tests + 10 seeds | under 2 minutes |
| full | 100+ seeds + formal + lint + synthesis | milestone/nightly |

## Procedure

1. Use a fixed seed list for pass/fail comparability. Add new seeds only by
   extending the list, not by randomizing it per run.
2. Run smoke on every change. Do not merge a change with a red smoke.
3. Run full at milestones or on a schedule. Parallelize with at most four
   workers on the 4-core/3 GB machine; reduce if memory pressure appears.
4. On failure, preserve: seed, test name, log, waveform, and the exact RTL/TB
   revision.
5. Re-run the failing seed alone before debugging. If it does not reproduce,
   record the non-determinism as a bug.
6. Report counts: total, pass, fail, timeout, skipped, and waived. Never report
   only a percentage.
7. Compare against the previous run; a new failure is more urgent than a known
   one.
8. Archive the summary in S7 and S8 evidence.

## Quality bar

- A failing test is never deleted or marked skip to get a green run.
- Seeds are recorded and reproducible.
- Timeouts are failures, not "still running".
- The regression command and tool versions are in the log.
- Waived tests have an owner and an expiry/review point.

## Commands

```bash
make -C flow/tasks/<task>/S6_tb/sim smoke
make -C flow/tasks/<task>/S6_tb/sim full
python -m rtlctl report <task>
```
