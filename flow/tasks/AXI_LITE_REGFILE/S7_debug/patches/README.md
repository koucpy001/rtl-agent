# S7_debug patches — AXI_LITE_REGFILE

## Status

**No patch is required.** The S7 baseline against the frozen S5 RTL and S6 TB is
green:

- smoke: 40/40 directed tests, seed 1, 0 failures;
- full directed: 40/40 tests, seed 1, 0 failures;
- full random/stress: 120/120 seeds (1001-1120), 5/5 tests per seed, 0 failures;
- full total: 640/640 tests, 0 failed, 0 timeouts, 0 skipped.

See `../triage.md` for the exact commands, counts, wall time, hashes, and
residual risks. `../failures.yaml` is an empty list by design.

## Patch-only rule

The debug-engineer never edits RTL, TB, spec, microarchitecture, or verification
plans. A debug fix is written as a diff under this directory and applied by the
file owner:

| Failure category | Owner who applies the patch |
|---|---|
| `spec` | `spec-modeler` (interface/register changes return to G1) |
| `rtl` | `rtl-designer` (after a spec/vplan basis is recorded) |
| `tb` | `tb-engineer` (expectations must be justified by spec/model) |
| `tool` | human toolchain owner or the stage owner with a documented workaround |
| `env` | stage owner; a toolchain change is human-only |

A patch never weakens a test, assertion, coverpoint, or gate criterion to make a
failure disappear. If the root cause is a spec ambiguity, a must-pass scope
change, or a third failed fix attempt, S7 stops and records a blocker instead.

## Required content of a future failure record

A future `failures.yaml` entry and its patch bundle must contain:

1. `id` — stable failure ID (for example `S7-F-001`).
2. `category` — one of `spec`, `rtl`, `tb`, `tool`, `env`.
3. `severity` — `blocker`, `high`, `medium`, or `low`.
4. `status` — `open`, `patch_proposed`, `patch_applied`, `verified`, or `blocked`.
5. `repro` — exact command plus test name and seed; a reduced reproduction when
   one exists.
6. `symptom` — observed value, expected value, timestamp/cycle, assertion name,
   and the retained log/waveform path.
7. `root_cause` — the earliest divergence from the reference model, not the last
   error message, with the signal/state evidence that proves it.
8. `patch` — path to the diff under `patches/`, the exact files changed, and the
   owner who must apply it.
9. `verification` — the minimal reproduction rerun and the smoke rerun after the
   owner applies the patch, with pass/fail counts.
10. `owner` — the person or role responsible for the fix.
11. `blocker` — if unresolved, the decision needed and who must make it.

A failure is marked `verified` only after the reproduction and smoke rerun pass
with the owner's patch applied. Until then it is not `resolved`.

## Baseline bring-up note (not a patch)

The first S7 smoke invocation used a `make --eval` wall-clock wrapper without
clearing `MAKEFLAGS`; GNU make propagated `--eval` into recursive sub-makes and
the Verilator model build stopped with `No rule to make target 'smoke'` before
any test ran. This was an S7 invocation/tool issue, not an RTL or TB failure.
The wrapper now passes `MAKEFLAGS=` to the inner make; the clean runs and logs
are under `../evidence/baseline/`. The failed invocation log is retained at
`../evidence/baseline/diagnostics/smoke_attempt1_makeflags_failure.log`.
