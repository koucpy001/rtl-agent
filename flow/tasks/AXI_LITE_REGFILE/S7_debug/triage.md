# S7 debug triage — AXI_LITE_REGFILE

| Field | Value |
|---|---|
| Task | `AXI_LITE_REGFILE` |
| Stage | `S7_debug` |
| Owner | `debug-engineer` |
| Status | `ready_for_review` |
| S6 input | `S6_tb` manifest v5, status `ready_for_review` |
| S7 result | **0 failures triaged, 0 patches, 0 open questions, 0 blockers** |
| Baseline revision | S5 RTL v5 (five files, hashes below); S6 TB v5 unchanged |

## 1. Conclusion

S7 re-ran the fixed smoke and full simulation tiers against the frozen S5 RTL
and S6 TB revision. The baseline is green:

- **640/640 full tests PASS** (40 directed at seed 1 + 120 fixed seeds
  1001-1120 × 5 random/stress tests);
- **0 failed, 0 timeouts, 0 skipped, 0 waived**;
- **40/40 smoke directed tests PASS** at seed 1;
- **72/72 elaborated SVA checks, 0 assertion failures**;
- merged functional coverage **153/154**, cross coverage **102/102**.

The only open functional bin is `VC-029 sync_latency_2_samples`, which is the
subject of the S6 proposed waiver (`S6_tb/coverage_waivers_proposed.md`) and
open question **S6-OQ1**. S7 does not approve, close, or waive it; the decision
remains human-only at G3/ACCEPT.

No DUT failure was observed, so `failures.yaml` is an empty list and no patch is
required. S7 did **not** edit RTL, TB, spec, S1-S4, S6 evidence, S8, `task.yaml`,
`gates.yaml`, or `reviews/`. No file under `S6_tb/sim/results/` was written by
S7.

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
| python3 | Python 3.12.3 (system) |
| venv python | Python 3.12.12 (from the cocotb startup banner) |
| make | GNU Make 4.3 |

Seed lists are the fixed S6 files: `seeds_smoke.txt` has seeds 1-10 (smoke uses
the first seed, 1) and `seeds_full.txt` has seeds 1001-1120. No seed was added,
removed, reordered, or skipped.

### 2.2 Exact commands and results

The S7 sandbox denies direct execution of
`python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py`. The repository's
documented equivalent was used instead: `scripts/tb_make.sh` sources the same
`scripts/env.sh` and invokes the same `make -C flow/tasks/AXI_LITE_REGFILE/S6_tb/sim`
targets that `run_harness.py` invokes. This changes no test, seed, RTL, TB, or
Makefile content.

To keep S6 evidence immutable, all S7 artifacts were redirected to
`S7_debug/evidence/baseline/` with `RESULTS_DIR`, `ARTIFACTS_DIR`, an S7-owned
`SIM_BUILD`, and `S6_RESULTS_DIR`. The last one is required because
`tb/coverage_model.py` writes the per-process Phase-1 coverage files through
`S6_RESULTS_DIR`, and the S6 Makefile defaults that variable to
`S6_tb/sim/results`. See §5 for the side effect observed on the first pass and
its remediation.

```bash
# Smoke, seed 1, timed (whole seconds). Run from the repository root.
scripts/tb_make.sh AXI_LITE_REGFILE \
  --eval='baseline-smoke-timed: ; @t0=$$(date +%s); MAKEFLAGS= /data/opencode/rtl-agent/scripts/tb_make.sh AXI_LITE_REGFILE smoke RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline/artifacts SIM_BUILD=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline/sim_build_smoke S6_RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline/smoke_tb_results; rc=$$?; t1=$$(date +%s); echo BASELINE_SMOKE_WALL_SECONDS=$$((t1-t0)); exit $$rc' \
  baseline-smoke-timed

# Full, directed + seeds 1001..1120, timed (whole seconds). Run from the root.
scripts/tb_make.sh AXI_LITE_REGFILE \
  --eval='baseline-full-timed: ; @t0=$$(date +%s); MAKEFLAGS= /data/opencode/rtl-agent/scripts/tb_make.sh AXI_LITE_REGFILE full RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline/artifacts SIM_BUILD=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline/sim_build_full S6_RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/AXI_LITE_REGFILE/S7_debug/evidence/baseline/full_tb_results; rc=$$?; t1=$$(date +%s); echo BASELINE_FULL_WALL_SECONDS=$$((t1-t0)); exit $$rc' \
  baseline-full-timed
```

The outer `--eval` target only adds whole-second wall-clock measurement and
calls `scripts/tb_make.sh` for a clean inner make. `MAKEFLAGS=` is set in the
recipe environment so the inner make does not inherit the outer `--eval`
(see §5). The inner invocation passes the same unchanged `smoke` / `full` make
targets plus the four path overrides. It changes no test, seed, RTL, TB, or
Makefile content.

| Tier | Content | Test executions | Pass | Fail | Timeout | Skip | Wall |
|---|---|---:|---:|---:|---:|---:|---:|
| smoke | 40 directed tests, seed 1 | 40 | 40 | 0 | 0 | 0 | 3 s (warm build) |
| full directed | 40 directed tests, seed 1 | 40 | 40 | 0 | 0 | 0 | part of 173 s |
| full random | seeds 1001-1120, 5 tests each | 600 | 600 | 0 | 0 | 0 | part of 173 s |
| full total | directed + random | **640** | **640** | **0** | **0** | **0** | **173 s** |

Exact log signatures:

- smoke: `TESTS=40 PASS=40 FAIL=0 SKIP=0`; `SMOKE SIM: PASS (seed 1)`;
  `TOTAL: 40 tests, 40 passed, 0 failed`; `coverage: collected`;
  `SMOKE: PASS (directed suite; ...)`.
- full directed: `FULL DIRECTED: PASS`.
- full seeds: 120 occurrences of `PASS seed <n>` (1001-1120); final line
  `FULL SEEDS: PASS (120 seeds)`.
- full aggregate: `TOTAL: 640 tests, 640 passed, 0 failed, 0 timeouts, 0 skipped`;
  `VERDICT: PASS`; `FULL: PASS (directed suite + 120 random seeds; ...)`.
- assertions: `assertion_statements: 51`, `elaborated_checks: 72`,
  `failures: 0`.

The final evidence run used the existing S7-owned `sim_build_smoke` and
`sim_build_full` trees (warm). A cold first pass reported 16 s smoke and 188 s
full; neither number is a PPA/performance claim. The full tier is serial,
matching S6's serial policy, and 173 s is well inside the S4 simulation budget
of 25 minutes.

### 2.3 Coverage observed in the S7 re-run

The full tier merged **121 runs** (1 directed + 120 seeds), 349395 sampled
cycles, 38 reset cycles:

```text
functional: 153/154
cross:      102/102
TOTAL: 153/154 bins hit
MISSING: VC-029 sync_latency_2_samples (hits=0)
```

`VC-029 sync_latency_3_samples` is hit (hits=1); `held_high_no_second_set` is
hit (hits=20480). The missing bin is exactly the unreachable two-sample variant
described in `S6_tb/coverage_waivers_proposed.md`: with the approved 2FF chain
and the edge detect on the second stage (F-051), raw-high to `IRQ_STATUS` set
is three aclk edges, so a two-sample bin cannot be produced without changing
the approved structure. The proposal is **not approved** and `S6-OQ1` remains
open; S7 records it as a residual risk (RR-01), not as a closed waiver.

### 2.4 S6 authoritative evidence vs. the S7 re-run

S6 remains the authoritative verification evidence for ACCEPT:

- S6 manifest v5, status `ready_for_review`, records the S6 Phase 1/2/3
  evidence under `S6_tb/sim/results/` and `S6_tb/formal/`.
- S6 full tier: 640/640, 0 failed/timeout/skipped, 170.6 s serial; formal
  30/30 PASS in 22.3 s; DUT line coverage 96.43% (54/56), toggle 100%
  (1702/1702).
- S7 is an independent re-run of the **simulation** tiers against the same RTL
  and TB. The final runs produced their own logs under
  `S7_debug/evidence/baseline/` and left S6 unchanged. The one S6 coverage
  side effect from the first pass is documented and reverted in §5; no S6 file
  differs from its pre-S7 state.
- S7 did **not** re-run formal, lint, synthesis, Icarus, or code coverage. No
  S7 pass is claimed for those checks; their S6 evidence is cited unchanged.
- The S7 baseline is not a replacement for the S6 per-item evidence. S8 must
  re-run the regression and the static/formal/coverage checks into S8-owned
  paths for the ACCEPT package.

## 3. Failure inventory

**0 failures.** No S7 test failed, timed out, skipped, or produced an assertion
failure or X/unknown comparison in the smoke or full baseline.

| ID | Seed | Test | Symptom | Category | Owner | Patch | Status |
|---|---|---|---|---|---|---|---|
| — | — | — | **none** | — | — | — | — |

`VC-029 sync_latency_2_samples` is a coverage bin, not a test skip. No test is
marked skipped or waived in `smoke.log`, `full_directed.log`, or
`full_seeds.log`.

## 4. Root-cause table

**0 rows.** There was no DUT failure, so no earliest-divergence analysis, RTL/TB
localization, or patch was required.

| ID | Seed | Test | Earliest divergence | Root cause | Category | Owner | Patch | Status |
|---|---|---|---|---|---|---|---|---|
| — | — | — | **none** | — | — | — | — | — |

## 5. Baseline bring-up (tool/invocation, not a DUT failure)

This is retained for audit; it is **not** a `failures.yaml` record because no
DUT test ran and no RTL/TB behavior was implicated.

1. The first S7 smoke invocation used a `--eval` wall-clock wrapper and
   delegated with `$(MAKE) ... MAKEFLAGS=`. GNU make had already propagated
   `--eval` into the recursive call, so cocotb's
   `make -C .../sim_build -f Vtop.mk` saw a stray `smoke` goal and reported
   `No rule to make target 'smoke'` before any test ran. The log is retained at
   `evidence/baseline/diagnostics/smoke_attempt1_makeflags_failure.log`.
2. The wrapper was changed to start a clean inner make via `MAKEFLAGS=
   scripts/tb_make.sh ...`. The smoke and full baselines then ran cleanly.
3. **S6 coverage side effect (detected and fully reverted).** The TB's
   `coverage_model.write_reports()` writes Phase-1 coverage files through
   `S6_RESULTS_DIR`, and the S6 Makefile defaults that variable to
   `S6_tb/sim/results`. The first clean smoke/full passes therefore overwrote
   three S6 files with the directed-suite Phase-1 counts (82/154 functional,
   48/102 cross): `coverage_functional.txt`, `coverage_cross.txt`, and
   `coverage_summary.log`. S7 restored all three byte-for-byte from the
   full-tier merged reports (153/154, 102/102, 121 runs, 349395 cycles), which
   are the exact committed S6 content. Verified with
   `git status --porcelain flow/tasks/AXI_LITE_REGFILE/S6_tb` (empty) and
   SHA-256 equality with the S6 full-tier values. The final smoke and full
   runs passed `S6_RESULTS_DIR` under `S7_debug/evidence/baseline/` and left
   S6 unchanged.
4. The failed first attempt created/updated the `S6_tb/sim/sim_build_trace`
   build cache during cocotb's automatic failing-seed retry. That is a build
   cache, not S6 evidence; all final S7 runs used S7-owned `SIM_BUILD`
   directories.

Classification evidence: all four items are S7 invocation/tool issues. The
failure in item 1 occurred inside make recursion before the simulator was
invoked; item 3 is a harness path-default issue, not a DUT result. The
corrected commands pass 40/40 and 640/640 with the same RTL and TB bytes. No
test, seed, assertion, RTL, or TB file was changed. No S6 evidence differs
from its pre-S7 state.

## 6. Residual risks and handoff items

| ID | Item | Disposition | Evidence | S8 action |
|---|---|---|---|---|
| RR-01 | `VC-029 sync_latency_2_samples` (functional 153/154) | **Open proposed waiver**, not approved. `S6-OQ1` is open. The bin is unreachable with the approved 2FF + second-stage edge detect (F-051); `sync_latency_3_samples` is hit. | `S6_tb/coverage_waivers_proposed.md`; `evidence/baseline/coverage_functional.txt`; `coverage_summary.log` | Obtain human G3/ACCEPT approval or keep HG-003 open. Do not mark it waived in S7/S8 without a human approval record. Do not delete or weaken the bin. |
| RR-02 | Formal is S6-only in this stage | 30/30 PASS, total 22.3 s, per-proof logs authoritative; S7 did not re-run it. | `S6_tb/formal/formal_summary.log`, `FP-*.log` | Re-run all 30 sby configs into S8 evidence and cite the per-FP logs; do not rely on this S7 triage for formal. |
| RR-03 | Code coverage is S6-only in this stage | DUT line 96.43% (54/56), toggle 100% (1702/1702); both S4 targets met; the two uncovered points are exhaustive-case `default` branches in `reg_block.sv` (annotated lines 119/193). S7 did not re-run coverage. | `S6_tb/sim/results/coverage_code_summary.txt`, `coverage_line_toggle.txt`, `coverage/annotated/reg_block.sv` | Re-run the coverage target into S8-owned `RESULTS_DIR` and `S6_RESULTS_DIR` paths and verify the same two default branches; do not overwrite S6 coverage artifacts. |
| RR-04 | Baseline entry point and S6 path defaults | The sandbox denied direct `run_harness.py`; S7 used the documented equivalent `scripts/tb_make.sh` (same env and same make targets). The wrapper's `--eval` propagation and the S6 `S6_RESULTS_DIR` coverage side effect were both corrected; see §5. | §2.2, §5; `evidence/baseline/diagnostics/` | Use `scripts/tb_make.sh` with S8 `RESULTS_DIR`, `ARTIFACTS_DIR`, `SIM_BUILD`, and `S6_RESULTS_DIR`, or the harness if the sandbox permits it. No test content changed. |
| RR-05 | Wall-time measurement | Whole-second `--eval` wrapper, warm S7 build. Smoke 3 s, full 173 s (first cold pass 16 s / 188 s). Not a performance/PPA characterization. | §2.2 | Report only as regression wall time; do not use as a throughput result. |
| RR-06 | Lint/synthesis/Icarus not run in S7 | HG-007/HG-008 and the Icarus compatibility check remain S8 or human-toolchain work. | `S4_vplan/signoff.yaml` HG-007/HG-008 | Run `rtlctl lint`, `rtlctl synth --top axi_lite_regfile`, and decide the Icarus compatibility subset. |
| RR-07 | No net RTL/TB/S6-evidence change in S7 | The five S5 RTL hashes and the S6 manifest/TB hashes are unchanged. The temporary S6 coverage overwrite was reverted byte-for-byte; `git status` for `S6_tb` is clean. If any input changes, this triage and the S7 baseline are stale. | §5, §7 hashes | Recompute input hashes before signing; rerun if anything changed. |
| RR-08 | `S6-OQ1` remains open | S7 adds no approval authority and no new waiver. | S6 manifest `S6-OQ1`; `coverage_waivers_proposed.md` | Carry `S6-OQ1`/RR-01 into the ACCEPT review explicitly. |

## 7. Input hashes at the S7 baseline

| Path | SHA-256 |
|---|---|
| `task.yaml` | `f45d1165a559fa947a31a4b338eff88fb54db36d91de15d1777404386b024719` |
| `gates.yaml` | `e52e8be6b78605bd7cd1c848cb8b41568d01cb1b8d5f120a9f2b542db4f572ac` |
| `S4_vplan/signoff.yaml` | `7d47443ae1df49a8d5035101d6a48ef09badbacf0de594aa88371e133e0bbced` |
| `S4_vplan/vplan.yaml` | `91911192b39ddc3ee0f4f28223d07bb3f3855f19650aa3d6acc1ef01a57f8a8b` |
| `S4_vplan/coverage.yaml` | `ce3ba5ecfe707ad2ec800bc2bca6257e73c857f8a955e73b51db0af9733271f6` |
| `S4_vplan/formal.yaml` | `c16c1858e93ba2bc1f8cbcbf8a201a41e944f7a7f95c12bf484b36f6302e858d` |
| `S5_rtl/manifest.yaml` | `ac2b3ac116ec3ae0abd86559a2235854a512983273cfadc2dccb2d3306ccf933` |
| `S5_rtl/rtl/core/sync2_ff.sv` | `0ba66f80a3554821dfa63ae218912fd71ee05bf8450b72d6a23c4586f3f849aa` |
| `S5_rtl/rtl/core/reset_sync.sv` | `c413f124c65ea77bbadb897993d1ad18718632276dce4698d9c6b8f7672c8a66` |
| `S5_rtl/rtl/core/axi_lite_slave.sv` | `2ac543791ff64acdac81004062e971f61ad474df6f8b0e0df0378fb8a36104eb` |
| `S5_rtl/rtl/core/reg_block.sv` | `92b42ac5249f0f1664ba775751b6b75feb3b3c13f8d8ace8543b2845eea3f972` |
| `S5_rtl/rtl/core/axi_lite_regfile.sv` | `13d54c5653dc01f2f3a8fc1be5964dd149c8cc998bc65b55ef844eb133bdc948` |
| `S6_tb/manifest.yaml` | `6a3363e72e0c6c9576eff0c13961f7385e873d5fa754b287cb2698a3e79386c2` |
| `S6_tb/coverage_waivers_proposed.md` | `1322dcfe1e85dd6dc606f7ab3913110c6fa3376cc8335d4c4b5388354dedc953` |
| `S6_tb/formal/formal_summary.log` | `9740c3356faead4e6956aa316c6e37fa4a1520d6ffeab06bed01908bf838f53d` |
| `S6_tb/sim/results/full.log` | `0167a493f7b9be1ee8ab7f25fd046b4a29c0f84f7f3d2ca484a2adb526e50c3f` |
| `S6_tb/sim/results/full_summary.log` | `4dd53888ba9f95ba0101b3c6bdb0b9d4e6ff9f7a9f90a9e1effc83720c2ebfd0` |
| `S6_tb/sim/results/regression_counts.yaml` | `4c0ab3ca8c798f8f2a9eba1ec9b8982eeb86703e3ccadaf110a1a6c006871fc6` |
| `S6_tb/sim/results/assertions.log` | `ae5f9561fe163062bfd28910cc70c2f17976fdc6334e70115cfdb06e04d69cbd` |
| `S6_tb/sim/results/coverage_functional.txt` | `e8ec24161b4082bfaa1c43a2a3711de85c176a030117bed72fb1d7306faa8720` |
| `S6_tb/sim/results/coverage_cross.txt` | `b20d15c8515b79090efda978d9428266624c95959cf1c557000b9e6c45bf8fd8` |
| `S6_tb/sim/results/coverage_summary.log` | `eca8b5378e4522acdabc17d4953b32c02b7c0ac8e940748be5f6f50e57865723` |
| `S6_tb/sim/results/coverage_code_summary.txt` | `ada512c881498136d0fed224a2ef5d567b48346dcd4a4aabceeeb6fb080b9bf7` |
| `S6_tb/sim/results/coverage_line_toggle.txt` | `977ad725b3ea51d414e5abd6b89be7d0eb9b027067e6ad6594a4571c340e82fd` |

The five S5 RTL hashes equal the values in `S5_rtl/manifest.yaml` and in the
`S6_tb/manifest.yaml` inputs. The S6 evidence above is cited at its final
hash. S7's final state leaves S6 unchanged; the initial coverage side effect
and its byte-for-byte restoration are documented in §5.

## 8. S7 baseline evidence index

All paths are relative to `flow/tasks/AXI_LITE_REGFILE/S7_debug/`.

| Path | SHA-256 | Result |
|---|---|---|
| `evidence/baseline/smoke.log` | `33841e8d263b4e3f7863f7fa988deb39125713fa3933ec51c16a16268934028e` | 40/40 directed, seed 1, PASS; 72 checks, 0 assertion failures |
| `evidence/baseline/smoke.xml` | `4f628bc33d44348f59dfb8fd95a8e97ff43a25fd521fa1699244e908fa145f15` | cocotb result XML for the smoke run |
| `evidence/baseline/smoke_summary.log` | `5b4c62f4b12ac1690dd0aeba3d002b3fddf2210355dd3d05989e1480b5832a0a` | Per-VS smoke index; 40/40 PASS; coverage collected |
| `evidence/baseline/full.log` | `a5a110c21911bce21119189b930ae735865cf2aa5930b4571cd735ea3968e6bc` | Combined full log; `FULL: PASS` |
| `evidence/baseline/full_directed.log` | `65d30e5ead7d5624e310ea45ad343e10cd0d3312be208f681809e2faa7e82648` | 40/40 directed, seed 1, PASS |
| `evidence/baseline/full_seeds.log` | `1e502ad7b27b46fd5f0ef15a85cef9c41015376ebe0dd864919122a4c357e604` | 120/120 seeds, 5/5 tests each, PASS |
| `evidence/baseline/full_summary.log` | `5ee11f0a57033fbb765fe52909b95d0c26f65eac784d2ae81c88c8e019995a77` | Aggregate index: 640 tests, 640 passed, 0 failed/timeouts/skipped |
| `evidence/baseline/regression_counts.yaml` | `4c0ab3ca8c798f8f2a9eba1ec9b8982eeb86703e3ccadaf110a1a6c006871fc6` | Machine-readable counts; verdict PASS |
| `evidence/baseline/assertions.log` | `ae5f9561fe163062bfd28910cc70c2f17976fdc6334e70115cfdb06e04d69cbd` | 51 statements, 72 elaborated checks, 0 failures |
| `evidence/baseline/coverage_functional.txt` | `e8ec24161b4082bfaa1c43a2a3711de85c176a030117bed72fb1d7306faa8720` | 153/154; only `VC-029 sync_latency_2_samples` unhit |
| `evidence/baseline/coverage_cross.txt` | `b20d15c8515b79090efda978d9428266624c95959cf1c557000b9e6c45bf8fd8` | 102/102 PASS |
| `evidence/baseline/coverage_summary.log` | `eca8b5378e4522acdabc17d4953b32c02b7c0ac8e940748be5f6f50e57865723` | 121 runs merged; 349395 cycles |
| `evidence/baseline/VS-034.log` | `81f907319fdf3ebaea6ae082455972c4984705a5e76d75e810f6165cac34c86a` | 120/120 seeds, random IRQ scenario |
| `evidence/baseline/VS-035.log` | `6644553da04ed1b1c2e0c1652d93b06f2e1a9080c3c4d50bbdf8e01a7db05ef5` | `sync_latency_3_samples` hit; latency edge |
| `evidence/baseline/diagnostics/smoke_attempt1_makeflags_failure.log` | `d838e347e2f4d42f878de9db6281eab128a8e3732a534d2573bf40be40859a16` | Baseline bring-up failure (§5), not a DUT failure |
| `evidence/baseline/seed1001.xml` … `seed1120.xml` | — | Per-seed cocotb XML; 120 files, all PASS |
| `evidence/baseline/VS-001.log` … `VS-045.log` | — | Per-VS logs; directed 1/1 and random 120/120 where applicable |

The baseline directory also contains S7-owned `sim_build_smoke/`,
`sim_build_full/`, `smoke_tb_results/`, and `full_tb_results/`. The `sim_build_*`
trees are reproducible build caches; `smoke_tb_results/` and
`full_tb_results/` hold the TB's Phase-1 per-process coverage reports captured
through `S6_RESULTS_DIR` so they never land in S6. None of these are evidence;
S6 build caches and S6 result paths were not used for the final runs.

## 9. Reproduction recipe for S8 / future debug

Run from the repository root. Keep the fixed seed lists; never randomize or
reorder them. Use S8-owned output paths so S6 evidence is not touched.

```bash
S8_EVIDENCE="$PWD/flow/tasks/AXI_LITE_REGFILE/S8_signoff/evidence"
scripts/tb_make.sh AXI_LITE_REGFILE smoke \
  RESULTS_DIR="$S8_EVIDENCE/smoke" \
  ARTIFACTS_DIR="$S8_EVIDENCE/artifacts" \
  SIM_BUILD="$S8_EVIDENCE/sim_build" \
  S6_RESULTS_DIR="$S8_EVIDENCE/smoke_tb_results"
scripts/tb_make.sh AXI_LITE_REGFILE full \
  RESULTS_DIR="$S8_EVIDENCE/full" \
  ARTIFACTS_DIR="$S8_EVIDENCE/artifacts" \
  SIM_BUILD="$S8_EVIDENCE/sim_build_full" \
  S6_RESULTS_DIR="$S8_EVIDENCE/full_tb_results"
```

Expected: smoke 40/40 at seed 1; full directed 40/40; 120/120 seeds with
`TESTS=5 PASS=5 FAIL=0 SKIP=0`; full aggregate 640/640; 0 failed, 0 timeouts,
0 skipped; functional 153/154 (only `VC-029 sync_latency_2_samples`, pending
the human waiver decision); cross 102/102.

A failure is a failure even if it is a timeout: preserve the seed, test name,
log, XML, and waveform, record it in `S7_debug/failures.yaml` with the schema in
`patches/README.md`, and stop the ACCEPT flow. Do not delete a test, skip a
seed, or weaken an assertion to obtain green.

## 10. Gate/ownership statement

S7's net final changes are limited to `triage.md`, `failures.yaml`,
`patches/`, `evidence/baseline/`, and `manifest.yaml` under `S7_debug/`. The
temporary S6 coverage overwrite described in §5 was reverted byte-for-byte, so
S6 is unchanged. S7 did not run `rtlctl gate` or `rtlctl review`, did not edit
S5 RTL or the S6 TB, and does not approve any waiver or gate. `S6-OQ1` / RR-01
remain open for human decision at G3/ACCEPT.
