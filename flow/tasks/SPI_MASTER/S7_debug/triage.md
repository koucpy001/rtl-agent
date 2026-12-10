# S7 debug triage — SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S7_debug` |
| Owner | `debug-engineer` |
| Status | `ready_for_review` |
| S6 input | approved (current S6 manifest status=`approved`, version 12; addendum after the S7 baseline) |
| S7 result | **0 failures triaged, 0 patches, 0 open questions, 0 blockers** |
| Baseline revision | S5 RTL v4; S6 TB test/checker logic unchanged; S6 evidence addendum at manifest v12 |

## 1. Conclusion

S6 is approved and has no known RTL or TB failures. S7 re-ran the fixed smoke
and full simulation tiers against the frozen RTL/TB revision and found:

- **0 failing tests**;
- **0 timeouts**;
- **0 skipped tests**;
- **0 unwaived skips**.

No failure record and no patch are required. `failures.yaml` is an empty list
and `patches/README.md` records the patch-only rule and the future failure-record
contract.

The baseline does **not** re-run formal, lint, synthesis, Icarus, or code
coverage. Those were not run in S7 and no pass is claimed for them here. After
the baseline, S6 was briefly reopened and re-approved to add HG-007 code-coverage
evidence and the signoff-named summaries (§2.4); RTL and TB test/checker logic did
not change. S8 must still re-run the regression, formal, and static checks for the
ACCEPT evidence package and verify the S6 addendum evidence (see §7).

## 2. Baseline

### 2.1 Environment

Commands were run from `/data/opencode/rtl-agent`. `scripts/tb_make.sh` sources
`scripts/env.sh` internally, so the regression uses the project venv and the OSS
CAD Suite on `PATH`.

`python3 -m rtlctl toolcheck` at the time of the baseline:

| Tool | Version |
|---|---|
| verilator | Verilator 5.055 devel rev v5.054-573-g822dc1e5a (mod) |
| iverilog | Icarus Verilog 12.0 (not used by this baseline) |
| yosys | Yosys 0.71+218 (git sha1 6291ebf7e) |
| sby | SBY v0.71-7-gb21f778 |
| python3 | Python 3.12.3 |
| make | GNU Make 4.3 |

Seed lists are the fixed, append-only S6 files: `seeds_smoke.txt` has exactly
seeds 1-10 and `seeds_full.txt` has exactly seeds 1001-1120 (verified by
grep counts of 10 and 120). No seed was added, removed, or reordered.

### 2.2 Exact commands and results

To keep the S6 manifest hashes valid, all S7 logs were written to
`S7_debug/evidence/baseline/` by overriding the Makefile's `RESULTS_DIR`.
No file under `S6_tb/sim/results/` was written by S7.

```bash
# 1) Smoke confirmation with the canonical target (untimed first run).
scripts/tb_make.sh SPI_MASTER smoke \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S7_debug/evidence/baseline

# 2) Smoke evidence run with wall-clock measurement; regenerates the S7 smoke.log.
scripts/tb_make.sh SPI_MASTER \
  --eval='baseline-smoke-timed: ; @t0=$$(date +%s); $(MAKE) --no-print-directory smoke RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S7_debug/evidence/baseline; t1=$$(date +%s); echo BASELINE_SMOKE_WALL_SECONDS=$$((t1-t0))' \
  baseline-smoke-timed

# 3) Full evidence run with wall-clock measurement; writes full_directed.log,
#    full_seeds.log, and the combined full.log.
scripts/tb_make.sh SPI_MASTER \
  --eval='baseline-full-timed: ; @t0=$$(date +%s); $(MAKE) --no-print-directory full RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S7_debug/evidence/baseline; t1=$$(date +%s); echo BASELINE_FULL_WALL_SECONDS=$$((t1-t0))' \
  baseline-full-timed
```

The `--eval` wrapper only adds whole-second wall-clock measurement. Its inner
targets are exactly `make -C flow/tasks/SPI_MASTER/S6_tb/sim smoke` and
`make -C flow/tasks/SPI_MASTER/S6_tb/sim full`; the wrapper changes no test,
seed, RTL, TB, or Makefile content. The timed smoke run reported
`BASELINE_SMOKE_WALL_SECONDS=8`; the timed full run reported
`BASELINE_FULL_WALL_SECONDS=230`.

| Tier | Content | Test executions | Pass | Fail | Timeout | Skip | Wall |
|---|---|---:|---:|---:|---:|---:|---:|
| smoke | seeds 1-10, 7 tests per seed | 70 | 70 | 0 | 0 | 0 | 8 s |
| full directed | 38 directed tests (8 targeted coverage + 30 full-suite) | 38 | 38 | 0 | 0 | 0 | part of 230 s |
| full random | seeds 1001-1120, 5 tests per seed | 600 | 600 | 0 | 0 | 0 | part of 230 s |
| full total | directed + random | 638 | 638 | 0 | 0 | 0 | **230 s** |

Exact log signatures:

- smoke: every seed reports `TESTS=7 PASS=7 FAIL=0 SKIP=0`; final line
  `SMOKE: PASS (all seeds in seeds_smoke.txt)`.
- full directed: `TESTS=38 PASS=38 FAIL=0 SKIP=0`; final line
  `FULL DIRECTED: PASS`.
- full seeds: 120 occurrences of `PASS seed <n>` and 120 occurrences of
  `TESTS=5 PASS=5 FAIL=0 SKIP=0`; final line
  `FULL SEEDS: PASS (120 seed(s))`.
- combined full: `FULL: PASS (directed suite + seeds)`.

The wall time is for a warm `sim_build` tree (the S6 Verilator build was already
present). A cold rebuild adds compile time but does not change the seed or test
counts. The S6 smoke budget is under 2 minutes; 8 s is well inside it.

### 2.3 Coverage note

The full directed run emitted:

```text
COVERAGE SUMMARY
  functional: 217/217 bins hit
  cross:      102/104 bins hit
  unknown:    0
  MISSING CX-004: rx_full0_discard, rx_full1_push
```

The two missing CX-004 bins are the two approved waivers, not open holes:
`102/104` hits plus 2 approved waivers gives `104/104` accounting. This matches
S6 manifest assumption S6-A7 and `S6_tb/coverage_waivers_proposed.md`.

The coverage counts are emitted in-process by
`test_coverage_registration_report` inside the 38-test directed run. The 120
random seed runs are separate simulator processes with scoreboard checks; their
hits are not aggregated into that single-process coverage report. Because the
directed report already reaches 217/217 and 102/104 plus two approved waivers,
this does not change the closure accounting. S8 should cite the directed
coverage report directly and must not claim that seed-run hits were aggregated.
The S6 addendum later materialized these counts in `coverage_functional.txt` and
`coverage_cross.txt`; see §2.4.

### 2.4 S6 evidence addendum (post-baseline)

After the S7 baseline, S6 was briefly reopened and re-approved to close the
HG-007 code-coverage evidence and the signoff-named summary-file gaps. The
current S6 manifest is **version 12, status `approved`**. RTL and TB test/checker
logic did not change: the five RTL SHA-256 values still match the S5 manifest, and
the `tb/*.py` test/checker hashes in the current S6 manifest match the
pre-addendum revision. Only the S6 evidence layer changed: `sim/Makefile` gained
a `coverage` target that derives every coverage path from `RESULTS_DIR`,
`sim/summarize.py` was added, and the new results files were produced.

Added S6 evidence:

- `results/coverage_line_toggle.txt`: **line 99.0% (103/104), toggle 92.1%
  (1601/1738)**. HG-007 targets (line >= 95%, toggle >= 85%) are met. The single
  uncovered line is the illegal-state default branch in `spi_engine.sv`, which is
  within the approved W-COV-002 scope and is backed by the FP-001 recovery
  companion.
- `results/{smoke_summary,full_summary,regression_counts.yaml,assertions,
  coverage_functional,coverage_cross,model_selftest,waveform_checker}.*`: the
  signoff-named summary and inventory files now exist.
- `results/coverage/`: raw and merged Verilator coverage databases plus annotated
  sources.

`results/coverage/coverage.log` and `coverage.xml` are volatile evidence-only
files and are not hashed S6 outputs. Any coverage re-run must pass
`RESULTS_DIR=<S8 dir>` (and, for simulation targets, `ARTIFACTS_DIR=<S8 dir>`)
so the hashed S6 artifacts under `results/` are not touched.

This addendum closes the code-coverage and missing-named-file gaps recorded in
the original S7 triage. The S7 0-failure conclusion and the residual-risk list
are unchanged; S7 did not re-run these checks itself.

## 3. Failure inventory

**0 failures.** S7 observed no failing test, no assertion failure, no timeout,
no unwaived skip, and no X/unknown comparison in the smoke or full logs.

| ID | Seed | Test | Symptom | Category | Owner | Patch | Status |
|---|---|---|---|---|---|---|---|
| — | — | — | **none** | — | — | — | — |

The two CX-004 waivers are coverage-bin waivers, not test skips. No test is
marked skipped or waived in `smoke.log`, `full_directed.log`, or
`full_seeds.log`.

No pass is claimed for formal, lint, synthesis, Icarus, or code coverage as an
S7-run check; those checks were not run in this stage. The post-baseline S6
addendum adds HG-007 coverage evidence (§2.4), but it is not an S7 run.

## 4. Root-cause table

**0 rows.** There was no S7 failure, so no earliest-divergence analysis, RTL/TB
localization, or patch was required.

| ID | Seed | Test | Earliest divergence | Root cause | Category | Owner | Patch | Status |
|---|---|---|---|---|---|---|---|---|
| — | — | — | **none** | — | — | — | — | — |

## 5. Near misses from S6 (TB/harness-side, not RTL)

These are the issues found and fixed during S6 before approval. They are not S7
failures and they are not open items. They are listed so S8 can see that the S6
green result was reached without changing RTL.

**RTL invariance evidence.** All retained S6 failure artifacts are timestamped
2026-12-09T13:42Z or later. The S5 manifest was last updated at
2026-12-09T13:23:48Z, and the five RTL SHA-256 values in
`S5_rtl/manifest.yaml` equal both the S6 manifest input hashes and the current
files used for this S7 baseline. No RTL file changed during S6 or S7. The S6
failures were therefore fixed in TB/harness code, not by an RTL edit.

| ID | S6 artifact / evidence | Signature | TB or harness root cause | Why it was not RTL | Resolution |
|---|---|---|---|---|---|
| NM-1 | `S6_tb/artifacts/smoke_fail_seed1_20261209T134221Z.log` | `AssertionError: read 0x018: rtl=0x00000022 model=0x00000011` (0x018 is `RX_DATA`) | The APB driver sampled `PRDATA` after the access-phase completing edge; the `RX_DATA` pop advanced `rd_ptr` at that edge, so the read returned the next FIFO entry. | The RTL pop-on-access behavior is the specified G2-R1 behavior. The fix was to sample `PRDATA` before the completing edge in `tb/apb_driver.py`. No RTL edit; the same RTL hashes pass the final runs. | Sample `PRDATA` and `spi_cs_n` in the access phase before the rising edge; documented in `tb/apb_driver.py` lines 107-121. |
| NM-2 | `S6_tb/artifacts/smoke_fail_seed1_20261209T143523Z.log` and the earlier seed-1 artifact | `RuntimeError: Attempting settings a value during the ReadOnly phase.` | The reset helper returned in cocotb's read-only phase, so a nested reset could not drive `PRESETn`. This is coroutine phase management, not reset behavior. | The RTL reset synchronizer's async-assert/sync-deassert behavior is specified and is covered by `VS-013`; the failure was the TB helper writing in a read-only phase. No RTL edit. | Leave the read-only phase before driving `PRESETn`; the final smoke and full runs pass. |
| NM-3 | `S6_tb/tb/tb_env.py` `wait_until_model_cycle` docstring; S6 manifest assumption S6-A2 | No retained failing log; risk was a directed APB access shifting by one cycle | The TB scheduler initially followed the S1 model's internal cycle counter, while an APB transfer can skip an oracle tick. The fix separates the authoritative PCLK count (monitor) from the oracle's cycle count. | This is a TB scheduling defect: the DUT PCLK cycle count is the reference for pin-level scheduling, not the model's internal counter. No RTL or model change. | `wait_until_model_cycle` uses `monitor.last_cycle`; the APB driver owns model ticks. Corrected during Phase 2a before the retained green runs. |
| NM-4 | `S6_tb/artifacts/full_fail_seed1024_20261209T152626Z.log` | `AssertionError: STATUS.BUSY=1 does not follow F-023 (spi_cs_n=1)` | The scoreboard compared `STATUS.BUSY` with `spi_cs_n` sampled at a different cycle than `PRDATA`; the two samples straddled a CS edge. | F-023 itself is RTL behavior and is separately proven by FP-015 and checked by `VS-038`/`VS-039`. The failing comparison used a wrong-cycle CS sample. No RTL edit. | The APB driver captures `cs_n_sample` together with `PRDATA` in the access phase; `Scoreboard.check_read` uses that captured value. |
| NM-5 | `S6_tb/artifacts/full_fail_seed1002_20261209T152503Z.log` | `AssertionError: IRQ equation mismatch: status=0x01 en=0x1e` | Two separate APB reads of `INT_STATUS` and `INT_EN` could straddle a new flag-set event, so the IRQ equation was evaluated from non-coherent samples. | The RTL IRQ equation is `spi_irq = or(INT_STATUS & INT_EN)` and is proven by FP-013. The failure was TB read ordering, not the equation. No RTL edit. | The check now samples `int_status_q`, `int_en_q`, and `spi_irq` in the same cycle. The random IRQ test passes all 120 seeds. |
| NM-6 | `S6_tb/formal/README.md`; formal logs `FP-*.log`; S6 assumptions S6-A8..S6-A14 | Narrower assertions than planned, bounded proofs for FP-003/FP-015/FP-019, FP-005 sub-property correction, FP-010 reset-event guard, FP-019 boundary-drive exclusion, FP-014 `enable_eff` (S6-Q1) | Harness and tool-frontend constraints: Yosys 0.71 rejects concurrent SVA, so immediate assertions with explicit previous-cycle registers are used; the bounded properties are not inductive without the full edge-history invariant; FP-005's `rdata` sub-property was corrected because `spi_fifo.rdata` is a combinational read. | Every item is a property/harness formulation change. No RTL source is edited; the real RTL is flattened and probe-promoted in Yosys. All 24 sby runs pass. The formal README records these as harness decisions, not RTL waivers. | Immediate assertions plus explicit past registers; bmc for FP-003/FP-015/FP-019 at documented depths; FP-005 uses the meaningful underflow invariants; FP-010 uses the reset-assertion event; FP-019 excludes the boundary drive cycle; FP-014 uses `enable_eff`. The recovery cell name `$procdff$248` must be regenerated if the locked Yosys version changes. |
| NM-7 | S6 coverage analysis; `S6_tb/coverage_waivers_proposed.md`; S6 manifest S6-Q2 | `MISSING CX-004: rx_full0_discard, rx_full1_push` | The CX-004 cross definition asked for RX-full completion outcomes that F-030 plus the G2-R1 pre-cycle FIFO qualification make logically impossible. | The RTL implements the specified behavior: a non-full pre-cycle FIFO always accepts the push, and a full pre-cycle FIFO always discards and sets RX_OVF. This is a coverage-model definition issue, not an RTL defect. No RTL edit. | The G3/ACCEPT reviewer approved both bins as waivers on 2026-12-10. The bins remain registered; coverage is 102/104 hits plus 2 approved waivers. |

## 6. Residual risks and accepted non-ideal outcomes carried to S8

Every item below is accepted, approved, or bounded at G3/G2. None is an open S7
failure. S8 must reproduce the disposition, not silently turn it into a pass.

| ID | Carried item | Disposition | Evidence | S8 action |
|---|---|---|---|---|
| RR-01 | CX-004 `rx_full0_discard` and `rx_full1_push` | Two approved coverage waivers, logically impossible under F-030 and the G2-R1 pre-cycle FIFO policy. `102/104` hits + 2 waivers = `104/104` accounting. | `S6_tb/coverage_waivers_proposed.md`; S6 manifest S6-Q2 and S6-A7; directed log line `MISSING CX-004` | Record both as approved waivers, not holes. Do not delete the bins. Do not count them as unwaived gaps. |
| RR-02 | FP-003 CS setup/hold | **Bounded** bmc proof: depth 40 at DIV=0 and depth 72 at DIV=1. Not an unbounded induction proof. | `S6_tb/formal/FP-003_div0.log`, `FP-003_div1.log`, `formal_summary.log` | Cite `bmc` and the exact depths. Do not describe FP-003 as unbounded. |
| RR-03 | FP-015 BUSY/CS/SCLK relation | **Bounded** bmc proof: depth 24 (plan depth 8, increased so CS_HOLD is reachable from reset). | `S6_tb/formal/FP-015.log` | Cite `bmc` depth 24. Do not describe it as an induction proof. |
| RR-04 | FP-019 MOSI sample/shift rules | **Bounded** bmc proof: depth 20 at DIV=0 and depth 40 at DIV=1. | `S6_tb/formal/FP-019_div0.log`, `FP-019_div1.log` | Cite `bmc` and the exact depths. DIV greater than 1 is simulation evidence, not formal. |
| RR-05 | W-001 mid-burst CPOL/MODE change | Unsupported software case, waived at G3. G2-R2 requires MODE/CPOL/LOOPBACK changes only while `STATUS.BUSY=0`. The special-case `mode_change_during_burst_cpol_flip` bin is excluded by W-COV-001. All 24 registered CX-001 bins are hit. | `S4_vplan/vplan.yaml#W-001`; `S4_vplan/coverage.yaml#W-COV-001`; S6 manifest S6-A4 | Record W-001 and W-COV-001 as approved unsupported-case metadata. Do not treat them as an open coverage hole. |
| RR-06 | S1 model CS_HOLD coarse granularity | The S1 model's coarse `busy`/`cs_n`/`sclk_idle_level` fields are not compared during CS_HOLD. The waveform checker and FP-003/FP-004/FP-015 own pin-level timing. | G2-R8; S6 manifest S6-A2; `tb/scoreboard.py` `check_read` comment | State that the model is a transaction oracle, not a CS_HOLD pin-timing oracle. Do not use it to close a CS_HOLD check. |
| RR-07 | Formal DIV abstraction | FP-002, FP-003, FP-012, and FP-019 fix DIV=0 or DIV=1. DIV 2..65535 is simulation evidence (VS-017/VS-018), including one complete DIV=65535 frame in the full regression. | `S4_vplan/formal.yaml` assumptions; Q-S4-3 disposition; S6 manifest S6-A6 | Do not claim formal proof of F-013 for DIV greater than 1. Cite the simulation sweep and the full DIV=65535 frame. |
| RR-08 | External MISO setup/hold | The TB drives MISO at the sample edge; board delay and slave clock-to-out are not modeled. The spec requires the external slave to meet the SCLK half-period window; software increases DIV for slower slaves. | S1 assumption A2; S2-A3; `signoff.yaml#R-005` | Record as a system-integration constraint, out of block scope. Do not claim the TB characterizes a real board. |
| RR-09 | Full DIV=65535 frame | Required full-regression item, not a waiver. S6-A6 records one complete DIV=65535 frame in the targeted coverage test; the S7 full directed run includes that test. | S6 manifest S6-A6; `full_directed.log` test `test_cov_cx001_cx003_div_modes` | Verify the full directed log contains the complete DIV=65535 frame. Do not downgrade it to a smoke-only observation. |
| RR-10 | 4-core/3 GB memory pressure | S7 full run completed in 230 s with four workers, simulation serialized before formal. No timeout or OOM occurred. | `evidence/baseline/full.log`; S7 wall time | Keep at most four simulation workers and run formal serially after simulation. |
| RR-11 | Illegal FSM encoding `2'b11` recovery | FP-001 plus the recovery companion prove legality/recovery. W-COV-002 covers line/toggle only if synthesis optimizes the branch away. | `S6_tb/formal/FP-001.log`, `FP-001-recovery.log`; `coverage.yaml#W-COV-002` | Apply W-COV-002 only to that specific line/toggle gap if code coverage shows it. Do not use it for any other line. |
| RR-12 | S1 model same-cycle API ordering | The model does not define same-cycle set/W1C or push/pop ordering. The TB must use RTL pins/FP-008 for those cases. | S1 model section 10.2; `signoff.yaml#R-008`; FP-008 and VS-054/VS-052 | Record as a TB constraint. Do not use the model to predict same-cycle arbitration. |
| RR-13 | Icarus is compatibility-only | Verilator is the signoff simulator. Icarus was not part of the S7 baseline. | `signoff.yaml#R-009`; task toolchain | Either run the compatibility subset at S8 and report it, or state explicitly that it was not run. Do not use Icarus as sole evidence. |
| RR-14 | W-COV-001 approved metadata | The unregistered mid-burst CPOL flip special case is excluded. All 24 registered CX-001 mode/div bins are hit. | `coverage.yaml#W-COV-001`; `coverage_waivers_proposed.md`; S6 manifest coverage evidence | Record W-COV-001 as approved metadata, not as an open CX-001 hole. |
| RR-15 | Formal harness deviations | Immediate assertions instead of concurrent SVA; bmc for FP-003/FP-015/FP-019; FP-005 property correction; FP-010 reset-event guard; FP-019 boundary-drive exclusion; FP-014 `enable_eff`; recovery cell name. | `S6_tb/formal/README.md`; S6 assumptions S6-A8..S6-A14 | Cite the README. Do not present harness decisions as RTL waivers. If the Yosys version changes, regenerate the recovery cell name and rerun FP-001-recovery. |

## 7. What S8 must re-check

These are handoff obligations, not S7 failures.

| # | Check | Why | Expected action |
|---|---|---|---|
| S8-01 | Re-run smoke and full with the §8 recipe | The ACCEPT package needs command output from the current revision. | Expect 10/10 smoke seeds, 38/38 directed, 120/120 seeds, 0 failures, coverage 217/217 and 102/104 plus 2 approved waivers. |
| S8-02 | Re-run all 24 sby configs with `python3 -m rtlctl formal SPI_MASTER` | HG-005 requires current formal evidence. S7 did not re-run formal. | 24/24 pass; cite FP-003/FP-015/FP-019 as `bmc` at depths 40/72, 24, and 20/40. Capture stdout under S8 evidence. |
| S8-03 | Re-run `python3 -m rtlctl lint SPI_MASTER` and `python3 -m rtlctl synth SPI_MASTER --top spi_master_top` | HG-003/HG-004. S7 did not run them. | 0 lint errors; no latch, multi-driver, or undriven net. |
| S8-04 | Verify the S6 addendum hashes and coverage evidence; re-run coverage with `RESULTS_DIR=<S8 dir>` | The S6 addendum closed the code-coverage and named-summary gaps. The hashed S6 coverage artifacts must not be touched by later runs. | Verify `coverage_line_toggle.txt` (line 99.0% 103/104, toggle 92.1% 1601/1738), the eight named summary files, and the current S6 manifest hashes. Re-run the coverage target with `RESULTS_DIR=<S8 evidence dir>` (and `ARTIFACTS_DIR=<S8 evidence dir>` for simulation) so volatile `results/coverage/coverage.log` and `coverage.xml` do not overwrite hashed S6 artifacts. |
| S8-05 | Verify RTL/TB provenance before signing | Evidence from a different revision is stale. | Recompute the five RTL hashes and the TB hashes; compare with `S5_rtl/manifest.yaml` and `S6_tb/manifest.yaml`. If anything changed, rerun all evidence. |
| S8-06 | Record every residual risk in §6 | HG-012/SC-011 require W-001, the formal abstraction, and all waivers to be explicit. | Copy RR-01..RR-15 into `evidence.md#residual-risk` and the waiver table. |
| S8-07 | Run the gate review before ACCEPT | A FAIL review report cannot enter the gate. | `python3 -m rtlctl review SPI_MASTER ACCEPT`; attach `reviews/ACCEPT-review.md` to the human gate command. Do not run `rtlctl gate` from an agent session. |
| S8-08 | Decide the Icarus compatibility check | R-009 says Icarus is not the signoff simulator. | Run the compatibility subset and report it, or state explicitly that it was not run. |

## 8. CI / rerun recipe for S8

Run from the repository root. `scripts/tb_make.sh` sources `scripts/env.sh`
internally. Keep the fixed seed lists; never randomize or reorder them.

```bash
# Simulation: write S8-owned logs; override ARTIFACTS_DIR so a failure does not
# write into the S6-owned artifacts/ tree.
S8_EVIDENCE="$PWD/flow/tasks/SPI_MASTER/S8_signoff/evidence"
scripts/tb_make.sh SPI_MASTER smoke \
  RESULTS_DIR="$S8_EVIDENCE/smoke" \
  ARTIFACTS_DIR="$S8_EVIDENCE/artifacts"
scripts/tb_make.sh SPI_MASTER full \
  RESULTS_DIR="$S8_EVIDENCE/full" \
  ARTIFACTS_DIR="$S8_EVIDENCE/artifacts"

# Coverage: derive every artifact from the S8 RESULTS_DIR so the hashed S6
# results/coverage artifacts are not touched.
scripts/tb_make.sh SPI_MASTER coverage \
  RESULTS_DIR="$S8_EVIDENCE/coverage"

# Serial static and formal checks. Capture stdout under S8 evidence.
python3 -m rtlctl lint SPI_MASTER
python3 -m rtlctl synth SPI_MASTER --top spi_master_top
python3 -m rtlctl formal SPI_MASTER
python3 -m rtlctl review SPI_MASTER ACCEPT
```

Expected results:

- smoke: 10 seeds, every seed `TESTS=7 PASS=7 FAIL=0 SKIP=0`,
  `SMOKE: PASS`;
- full directed: `TESTS=38 PASS=38 FAIL=0 SKIP=0`,
  `FULL DIRECTED: PASS`, coverage `217/217` and `102/104` plus the two
  approved CX-004 waivers, `unknown: 0`;
- full seeds: 120 seeds, every seed `TESTS=5 PASS=5 FAIL=0 SKIP=0`,
  `FULL SEEDS: PASS (120 seed(s))`;
- combined: `FULL: PASS (directed suite + seeds)`;
- coverage: line 99.0% (103/104), toggle 92.1% (1601/1738), both HG-007 targets met;
- formal: 24/24 sby runs pass;
- lint: 0 errors; synthesis: no latch, multi-driver, or undriven net.

Failure handling: a timeout is a failure. Preserve the seed, test name, log,
waveform, and RTL/TB revision; record the failure in `S7_debug/failures.yaml`
with the same schema and stop the ACCEPT flow. Do not delete a test, skip a
seed, or weaken an assertion to obtain green.

## 9. Evidence index

### S7 baseline logs (written by this stage)

| Path | SHA-256 | Result |
|---|---|---|
| `S7_debug/evidence/baseline/smoke.log` | `9fb7665997233b8b2ace99db07bbed6e37e7540dc27d12228013d14bd531ec17` | 10/10 seeds, 7/7 tests each, PASS |
| `S7_debug/evidence/baseline/full_directed.log` | `ed87891dc6d2caecf97cb9e63938c8060da80516d2cf21556a2b20986a962713` | 38/38 tests, PASS; 217/217 functional, 102/104 cross |
| `S7_debug/evidence/baseline/full_seeds.log` | `59202c76f2e1cfcb140a6ca8a7664ff5f6831027739250cde67cf50183d4ffde` | 120/120 seeds, 5/5 tests each, PASS |
| `S7_debug/evidence/baseline/full.log` | `c5e28fde8e53f548fb97b76b124abd5c7aaa2d212ea5c65f5b6bceefb07e6369` | combined `FULL: PASS` |

### S6 evidence (S7 did not overwrite; current hashes)

| Path | SHA-256 | Status |
|---|---|---|
| `S6_tb/sim/results/smoke.log` | `20794bb4987883e46a61e08cda7873bd676eea8e0abcd8982aba2133eed39bec` | changed by the S6 addendum (smoke re-run); current S6 manifest hash matches; S7 did not overwrite it |
| `S6_tb/sim/results/full_directed.log` | `d0ae809ba9e5f87ce9e954ff82b4623895daf559b1eebe70eb05751f7245b592` | unchanged; S6 manifest hash matches |
| `S6_tb/sim/results/full_seeds.log` | `e4479eea81733f94b37bfc47fea26bb5167c7388a777c3391619ac9b9c8d19a0` | unchanged; S6 manifest hash matches |
| `S6_tb/sim/results/full.log` | `738de91a9255a37761584a5e014b5ff45fe6f8b8be6dde59cf24fef73ecf1a35` | unchanged; S6 manifest hash matches |
| `S6_tb/sim/results/coverage_line_toggle.txt` | `26df7c86e7eb89b62b95e4ea009e6e8b448d1b2461d5f79f62b7d7434c19b28d` | HG-007: line 99.0% (103/104), toggle 92.1% (1601/1738) |
| `S6_tb/sim/results/regression_counts.yaml` | `9b90ea243d8638a64b4dc47212eddbee2f20c1cc35922a17fcf3f408006a4ff9` | machine-readable counts: smoke 70/70, directed 38/38, seeds 600/600, full 638/638 |
| `S6_tb/formal/formal_summary.log` | `44ae1e5f10d2ee411af18c72b6c7374082a13ceb1d775aad35038315abc467ab` | 24/24 pass, not re-run in S7 |
| `S6_tb/coverage_waivers_proposed.md` | `c8e6aed39a6c53a22e3f5271199f4235f7faab8d350ad7aea07dff0c7402d54b` | two approved CX-004 waivers |
| `S6_tb/artifacts/README.md` | `1aac0cc322e6cda326c669a6ab22f1cc70d80ae643ae80beaf208eb4977eb7b4` | records the S6 TB-side near misses |

### S7 inputs

| Path | SHA-256 |
|---|---|
| `task.yaml` | `7026756b7d2c9ac04e41b5d3048f27ac67e9b9df61316331763e76026bda6a61` |
| `gates.yaml` | `b46b64e1638bb0ba481948aa290b858ec6f082169371c89923e8f5a29b77ba95` |
| `S5_rtl/manifest.yaml` | `5df9e00a541b216e22f60bd4cd38287c7e34736b4e453dcd672321ce46161cd0` |
| `S6_tb/manifest.yaml` | `4abe423e8c6b93e7864e40fc41ff9d1d9d228b2d7b781e17e20129810491bb52` |
| `S6_tb/sim/results/smoke.log` | `20794bb4987883e46a61e08cda7873bd676eea8e0abcd8982aba2133eed39bec` |
| `S6_tb/sim/results/coverage_line_toggle.txt` | `26df7c86e7eb89b62b95e4ea009e6e8b448d1b2461d5f79f62b7d7434c19b28d` |
| `S6_tb/sim/results/regression_counts.yaml` | `9b90ea243d8638a64b4dc47212eddbee2f20c1cc35922a17fcf3f408006a4ff9` |
| `S4_vplan/signoff.yaml` | `80f8874c5caa0e3867c862a3f62c5e5a712bbbdceb22e2b749c9a4a7556ae22c` |
| `S4_vplan/coverage.yaml` | `9dcafb3ec25db9cc8ca887575eefa32d1adb1da73bee6d7319e3a0f43565b596` |
| `S4_vplan/vplan.yaml` | `3dbf2d3ee8f595f2b68bd05269570a2458d2c59858000f00ac7231017445224d` |
| `S1_spec/model.py` | `7f81575c69a8b4c7c63c1ccb5ac91c134741ec476c247e14717fef494c13decc` |
