# S7 debug triage — SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S7_debug` |
| Owner | `debug-engineer` |
| Status | `ready_for_review` |
| Gate status | G1/G2/G3 approved; ACCEPT pending |
| S6 input | approved (S6 manifest version 4, status `approved`) |
| S7 result | **0 failures triaged, 0 patches, 0 open questions, 0 blockers** |
| Baseline DUT | `DUT=vlg` → `S5_rtl/rtl/core/*.v` (five Verilog-2001 sources) |
| Baseline revision | S5 RTL manifest v3; S6 TB manifest v4; no RTL/TB change after S6 approval |

## 1. Conclusion

S6 is approved and has no known VLG RTL or TB failures. S7 re-ran the fixed smoke
and full simulation tiers with `DUT=vlg`, writing all results to an S7-owned
directory (`S7_debug/evidence/baseline`). The S7 baseline found:

- **0 failing tests**;
- **0 timeouts**;
- **0 skipped tests**;
- **0 unwaived skips**;
- **0 unknown coverage outcomes**.

No failure record and no patch are required. `failures.yaml` is an empty list and
`patches/README.md` records the patch-only rule and the future failure-record
contract.

S7 did **not** re-run formal, lint, synthesis, Icarus, or VLG line/toggle code
coverage. No pass is claimed for any check that S7 did not run. Those checks are
handoff obligations for S8 (§7). The S6 formal and equivalence evidence is cited
as S6 evidence, not as an S7 run.

## 2. Baseline

### 2.1 Environment

Commands were run from `/data/opencode/rtl-agent`. `scripts/tb_make.sh` sources
`scripts/env.sh` internally, so the regression uses the project venv and the OSS
CAD Suite on `PATH`.

`python3 -m rtlctl toolcheck` at the time of the S7 baseline:

| Tool | Version | Path |
|---|---|---|
| verilator | Verilator 5.055 devel rev v5.054-573-g822dc1e5a (mod) | `/data/opencode/tools/oss-cad-suite/bin/verilator` |
| iverilog | Icarus Verilog version 12.0 (stable) | `/usr/bin/iverilog` (not used by this baseline) |
| yosys | Yosys 0.71+218 (git sha1 6291ebf7e) | `/data/opencode/tools/oss-cad-suite/bin/yosys` |
| sby | SBY v0.71-7-gb21f778 | `/data/opencode/tools/oss-cad-suite/bin/sby` |
| python3 | Python 3.12.3 | `/usr/bin/python3` |
| make | GNU Make 4.3 | `/usr/bin/make` |

The fixed seed lists are the frozen S6 files and were not edited, reordered, or
randomized:

| Seed file | Seeds | SHA-256 |
|---|---:|---|
| `S6_tb/sim/seeds_smoke.txt` | 1-10 (10 seeds) | `4c6884608917cd7f4e7197673e7323910423b5423970770d7a21760bcb1f6cf5` |
| `S6_tb/sim/seeds_full.txt` | 1001-1120 (120 seeds) | `db9d800193dc82a1ab44e4aad9af358e4f27243dcb66e863a6dc483ed68061d5` |

### 2.2 Exact commands and results

All S7 results were written to
`/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S7_debug/evidence/baseline`
through the Makefile's `RESULTS_DIR` override. No file under
`S6_tb/sim/results/` was written by S7.

The canonical baseline commands were:

```bash
scripts/tb_make.sh SPI_MASTER_VLG smoke DUT=vlg \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S7_debug/evidence/baseline
scripts/tb_make.sh SPI_MASTER_VLG full DUT=vlg \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S7_debug/evidence/baseline
```

Both canonical commands were executed and passed. Wall time was measured on a
second run of the same unchanged targets with a `make --eval` wrapper that only
adds whole-second timestamps:

```bash
scripts/tb_make.sh SPI_MASTER_VLG \
  --eval='baseline-smoke-timed: ; @t0=$$(date +%s); $(MAKE) --no-print-directory smoke DUT=vlg RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S7_debug/evidence/baseline; t1=$$(date +%s); echo BASELINE_SMOKE_WALL_SECONDS=$$((t1-t0))' \
  baseline-smoke-timed

scripts/tb_make.sh SPI_MASTER_VLG \
  --eval='baseline-full-timed: ; @t0=$$(date +%s); $(MAKE) --no-print-directory full DUT=vlg RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S7_debug/evidence/baseline; t1=$$(date +%s); echo BASELINE_FULL_WALL_SECONDS=$$((t1-t0))' \
  baseline-full-timed
```

The wrapper changes no test, seed, RTL, TB, or Makefile content; it delegates to
the same `smoke` and `full` targets. Measured wall time: **9 s smoke** and
**266 s full** on a warm `sim_build_vlg` build tree. S6 recorded 22 s and 230 s
for the same tiers; the difference is machine load and cache state, not a test
change.

| Tier | Content | Test executions | Pass | Fail | Timeout | Skip | Wall |
|---|---|---:|---:|---:|---:|---:|---:|
| smoke | seeds 1-10, 7 tests per seed | 70 | 70 | 0 | 0 | 0 | 9 s |
| full directed | 38 directed tests (8 targeted coverage + 30 full-suite) | 38 | 38 | 0 | 0 | 0 | part of 266 s |
| full random | seeds 1001-1120, 5 tests per seed | 600 | 600 | 0 | 0 | 0 | part of 266 s |
| full total | directed + random | 638 | 638 | 0 | 0 | 0 | **266 s** |

Exact log signatures in the S7 logs:

- smoke: 10 occurrences of `TESTS=7 PASS=7 FAIL=0 SKIP=0`; final line
  `SMOKE: PASS (all seeds in seeds_smoke.txt)`.
- full directed: one occurrence of `TESTS=38 PASS=38 FAIL=0 SKIP=0`; final line
  `FULL DIRECTED: PASS`.
- full seeds: 120 occurrences of `TESTS=5 PASS=5 FAIL=0 SKIP=0` and 120
  `PASS seed <n>` lines; final line `FULL SEEDS: PASS (120 seed(s))`.
- combined full: `FULL: PASS (directed suite + seeds)`.
- failure scan: no `FAIL seed`, `FAIL=[1-9]`, `SKIP=[1-9]`, `TIMEOUT`,
  `Traceback`, `AssertionError`, `FATAL`, or `ERROR` line in any S7 baseline log.

### 2.3 Coverage note

The S7 full directed run emitted the frozen coverage summary:

```text
COVERAGE SUMMARY
  functional: 217/217 bins hit
  cross:      102/104 bins hit
  unknown:    0
  MISSING CX-004: rx_full0_discard, rx_full1_push
```

The two missing CX-004 bins are the two inherited, human-approved waivers
(`CW-PROP-001`, `CW-PROP-002`), not open holes and not test skips:
`102/104` hits plus 2 approved waivers gives `104/104` accounting. The waivers
were approved by the G3/ACCEPT reviewer on 2026-12-10 and are recorded in
`SPI_MASTER/S6_tb/coverage_waivers_proposed.md`; the bins remain registered in
`S4_vplan/coverage.yaml`.

`W-COV-001` (mid-burst CPOL special case) and `W-COV-002` (illegal-state
line/toggle only if synthesis optimizes it) remain approved S4 metadata. They do
not add missing functional or cross bins to this run.

The coverage summary is emitted in-process by the 38-test directed suite. The
120 random seed runs are separate simulator processes and their hits are not
aggregated into that single report. The directed report already reaches
`217/217` and `102/104` plus the two approved waivers, so this does not change
the closure accounting. S8 must not claim that random-seed hits were aggregated.

### 2.4 S6 evidence integrity

S7 did not overwrite the S6 results tree. The key S6 result hashes were
recomputed after the S7 runs and still match the S6 manifest:

| S6 path | SHA-256 after S7 | S6 manifest match |
|---|---|---|
| `S6_tb/sim/results/smoke.log` | `e1112359cab00142bde7d993cb2f5a2766cda5fedff961e7bc891bc59a2b0055` | yes |
| `S6_tb/sim/results/full_directed.log` | `5632d452fcaa632bcf5e26621882b0e82dd863b05af70883311dcb25792d7acf` | yes |
| `S6_tb/sim/results/full_seeds.log` | `c6bdffb30b88e413d7b489807038e4e911528f6e83c7d86ddedba8375a934777` | yes |
| `S6_tb/sim/results/full.log` | `ca86817d9f2b96db568e3922063b5851d7ef182af3dd18abb877a3887829c5ba` | yes |
| `S6_tb/sim/results/structural_vlg.log` | `37a612da697831a3c082e20488aaa88b6ddd0d4facc2071ea3353f2d7006b145` | yes |
| `S6_tb/sim/results/profile_env_vlg.txt` | `decf575d77ec82f089138f80d1713267d7b65bc54d8a888d5d1ca66a310684d2` | yes |

## 3. Failure inventory

**0 failures.** S7 observed no failing test, no assertion failure, no timeout,
no unwaived skip, and no unknown coverage comparison in the smoke or full logs.

| ID | Seed | Test | Symptom | Category | Owner | Patch | Status |
|---|---|---|---|---|---|---|---|
| — | — | — | **none** | — | — | — | — |

The two CX-004 waivers are coverage-bin waivers, not test skips. No test in
`smoke.log`, `full_directed.log`, or `full_seeds.log` is marked skipped or
waived.

No pass is claimed for formal, lint, synthesis, Icarus, or VLG line/toggle code
coverage; those checks were not run in S7.

## 4. Root-cause table

**0 rows.** There was no S7 failure, so no earliest-divergence analysis, RTL/TB
localization, or patch was required.

| ID | Seed | Test | Earliest divergence | Root cause | Category | Owner | Patch | Status |
|---|---|---|---|---|---|---|---|---|
| — | — | — | **none** | — | — | — | — | — |

## 5. Near misses from S6 (TB / tool, not RTL)

These items were handled during S6 before approval. They are not S7 failures and
are not open defects. They are listed so S8 sees that the VLG green result was
reached without an RTL change and so the maintenance/tool risks are not
misclassified as RTL bugs.

**RTL invariance evidence.** The five VLG RTL SHA-256 values in
`S5_rtl/manifest.yaml` equal the S6 manifest input hashes and the current files.
No RTL file changed during S6 or S7. The S6 test/checker hashes in the current
S6 manifest also match the files used by this S7 baseline. All near misses below
were resolved in TB or tooling.

| ID | Near miss | Class | Evidence | Why it is not RTL | Disposition |
|---|---|---|---|---|---|
| NM-1 | S6 TB profile adaptation: `test_spi_full.py` VS-023/VS-044 structural analysis reads `RTL_DIR` / `RTL_EXT` instead of hardcoded `.sv` paths. | TB | S6 manifest output hash for `tb/test_spi_full.py` (`b3c74a11...`); `structural_vlg.log` passes on the five `.v` files; `structural_sv.log` passes on the five `.sv` files; both profile environment records exist (`profile_env_vlg.txt`, `profile_env_sv.txt`). | Only the source-selection mechanism of a structural analysis test changed. Functional tests, monitor, scoreboard, drivers, seeds, and coverage bins are byte-identical to SPI_MASTER. The DUT selection is a TB build-profile concern. | Accepted in S6. S7 re-ran `DUT=vlg`; no failure. |
| NM-2 | Copied-TB drift risk: the VLG TB is a one-time copy of the frozen SPI_MASTER TB, not a shared library. | TB | S6 manifest byte-identity hashes for all `tb/*.py`, both seed lists, and `sim/Makefile`; only `test_spi_full.py` has the structural adaptation above. | The TB is testbench infrastructure. A future SPI_MASTER TB fix will not propagate automatically; that is a maintenance drift risk, not an RTL behavior difference. | Accepted. S8 must re-hash the TB against the S6 manifest and record the copy basis; future TB fixes require an explicit TB-owner propagation. |
| NM-3 | OSS CAD Suite `iverilog` wrapper: the pinned suite's `bin/iverilog` launcher is self-referential in this install. | tool | S5 `evidence/icarus.log` used the suite `libexec/iverilog` (Icarus 14.0) with `-g2001`; `rtlctl toolcheck` at S7 time resolves `/usr/bin/iverilog` (Icarus 12.0), which was not used. | This is a tool-launcher/path issue. The RTL parsed as strict Verilog-2001 in S5; no RTL source is implicated. | Accepted. S7 used Verilator only. If S8 runs an Icarus compatibility check, record the actual binary/version and do not use the self-referential wrapper as evidence. |

## 6. Residual risks carried to S8

Every item below is accepted, approved, or bounded at G3/G2/S6. None is an open
S7 failure. S8 must reproduce the disposition, not silently turn it into a pass.

| ID | Carried item | Disposition / evidence | S8 action |
|---|---|---|---|
| RR-01 | Inherited CX-004 waivers `rx_full0_discard`, `rx_full1_push` | Two approved coverage waivers, logically impossible under F-030 and the G2-R1 pre-cycle FIFO policy. `102/104` hits + 2 waivers = `104/104` accounting. Evidence: `SPI_MASTER/S6_tb/coverage_waivers_proposed.md`; S6 manifest S6V-A4; S7 `full_directed.log` `MISSING CX-004` line. | Record both as approved waivers, not holes. Do not delete the bins. Do not count them as unwaived gaps. |
| RR-02 | FP-003 / FP-015 / FP-019 bounded depths | FP-003 is `bmc` depth 40 (DIV=0) and 72 (DIV=1); FP-015 is `bmc` depth 24; FP-019 is `bmc` depth 20 (DIV=0) and 40 (DIV=1). These are the approved S4/S6 bounded targets. The DIV abstraction (DIV=0/1 only) applies to FP-002/FP-003/FP-012/FP-019; DIV=2..65535 is simulation evidence. Evidence: `S6_tb/formal/formal_summary.log`, per-property `FP-*.log`, `S6_tb/equivalence.md` §4. | Cite `bmc` and the exact depths. Do not describe FP-003/FP-015/FP-019 as unbounded induction, and do not claim formal proof of F-013 for DIV > 1. |
| RR-03 | No side-by-side VCD/FST or lockstep transaction diff between SV and VLG | S6 compared every smoke/directed/random test key and status, the coverage summary, the formal property set/results, and the 385 FF / 1712 cell synthesis profile. No simultaneous dual-instance waveform diff was performed. Evidence: `S6_tb/equivalence.md` §7. | State the comparison limit explicitly. Do not claim a cycle-by-cycle waveform equivalence or dual-instance lockstep. |
| RR-04 | No VLG line/toggle code coverage | S6 functional/cross coverage is not code coverage. The VLG `coverage` target was not run in S6 or S7; `S6_tb/equivalence.md` §7 lists this as an S8 item. | Run `scripts/tb_make.sh SPI_MASTER_VLG coverage DUT=vlg RESULTS_DIR=<S8 evidence>` and report line/toggle against the S4 targets (line ≥ 95%, toggle ≥ 85%). Do not claim it was already done. |
| RR-05 | Copied TB is a one-time copy, not a shared library | The VLG TB is byte-identical to the frozen SPI_MASTER TB except the VS-023/VS-044 structural source selection. It is not a submodule or shared package. Evidence: S6 manifest input/output hashes. | Re-hash `tb/*.py` and both seed lists against the S6 manifest. Record that future SPI_MASTER TB changes require explicit propagation by the TB owner. |
| RR-06 | DUT profile correctness | `DUT=vlg` must select the five `.v` files in `SPI_MASTER_VLG/S5_rtl/rtl/core`; `DUT=sv` selects the five SPI_MASTER `.sv` files. Per-DUT `SIM_BUILD` prevents stale cross-profile binaries. Evidence: S6 `profile_env_vlg.txt`, `profile_vlg_sources.txt`, `structural_vlg.log`; S7 ran with explicit `DUT=vlg`. | Verify the profile environment and Verilator source list before trusting any S8 result. A wrong-profile run is an invalid result, not a passing one. |
| RR-07 | External MISO timing is a system constraint | The TB drives MISO at the sample edge; board delay and slave clock-to-out are not modeled. The spec requires the external slave to meet the SCLK half-period window; software increases DIV for slower slaves. Evidence: S1 assumption A2, S2-A3, `S4_vplan/signoff.yaml#R-005`. | Record as a system-integration constraint, out of block scope. Do not claim the TB characterizes a real board. |
| RR-08 | Toolchain wrapper (Icarus) | The pinned OSS CAD Suite `bin/iverilog` launcher is self-referential; S5 used `libexec/iverilog` 14.0. S7 `toolcheck` shows `/usr/bin/iverilog` 12.0 and S7 did not use Icarus. | If S8 runs Icarus, record the actual binary/version and command. Do not use the wrapper itself as evidence and do not treat a wrapper failure as an RTL failure. |

## 7. Rerun recipe and handoff for S8

Run from the repository root. Keep the fixed seed lists; never randomize or
reorder them. Write every S8 result to an S8-owned directory so the hashed S5/S6
artifacts are not overwritten.

```bash
S8_EVIDENCE="$PWD/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence"

# Simulation. Override ARTIFACTS_DIR so a failure does not write into S6 artifacts/.
scripts/tb_make.sh SPI_MASTER_VLG smoke DUT=vlg \
  RESULTS_DIR="$S8_EVIDENCE/smoke" \
  ARTIFACTS_DIR="$S8_EVIDENCE/artifacts"
scripts/tb_make.sh SPI_MASTER_VLG full DUT=vlg \
  RESULTS_DIR="$S8_EVIDENCE/full" \
  ARTIFACTS_DIR="$S8_EVIDENCE/artifacts"

# VLG line/toggle code coverage (closes RR-04). All coverage paths derive from
# RESULTS_DIR; do not reuse the hashed S6 results/coverage tree.
scripts/tb_make.sh SPI_MASTER_VLG coverage DUT=vlg \
  RESULTS_DIR="$S8_EVIDENCE/coverage"

# Serial static and formal checks. Capture stdout under S8 evidence.
python3 -m rtlctl formal SPI_MASTER_VLG
python3 -m rtlctl lint SPI_MASTER_VLG
python3 -m rtlctl synth SPI_MASTER_VLG --top spi_master_top
python3 -m rtlctl review SPI_MASTER_VLG ACCEPT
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
- coverage: line ≥ 95% and toggle ≥ 85% on the five VLG files, with the
  uncovered-line list retained;
- formal: 24/24 sby runs pass on the VLG DUT (19/19 properties plus the FP-001
  recovery companion), with FP-003/FP-015/FP-019 cited as `bmc` at the depths
  above;
- lint: 0 errors; synthesis: no latch, multi-driver, or undriven net;
- `rtlctl validate SPI_MASTER_VLG`: contract valid.

Ownership caution for S8: `rtlctl formal` may write per-property logs into the
S6-owned `S6_tb/formal/` tree. Snapshot the current hashes first; if the tool
would overwrite hashed S6 outputs, run the same configs from an S8-owned copy or
have `tb-engineer` own the refresh. Do not silently invalidate S6 evidence.
Likewise, capture lint/synthesis output under `S8_signoff/evidence/` rather than
overwriting S5 `evidence/*.log`.

Failure handling: a timeout is a failure. Preserve the seed, test name, log,
waveform, and RTL/TB revision; record the failure in `S7_debug/failures.yaml`
with the schema in that file and stop the ACCEPT flow. Do not delete a test,
skip a seed, or weaken an assertion to obtain green.

## 8. Evidence index

### S7 baseline logs (written by this stage)

| Path | SHA-256 | Result |
|---|---|---|
| `S7_debug/evidence/baseline/smoke.log` | `b1077f4d7eb7d3a60a3e08bdf6707d0c6a38376d2438cba5f3adf99aec9dca94` | 10/10 seeds, 7/7 tests each, 70/70 PASS |
| `S7_debug/evidence/baseline/full_directed.log` | `cc4b0e8b14c6223d935018f9daea966b31e7a31273998e456f19bda92797d92d` | 38/38 PASS; 217/217 functional, 102/104 cross, unknown 0 |
| `S7_debug/evidence/baseline/full_seeds.log` | `ac5c9f1b23ce5de2b532927218d0cefafd9e2ba742e47424e51eba70e768cf04` | 120/120 seeds, 5/5 tests each, 600/600 PASS |
| `S7_debug/evidence/baseline/full.log` | `fa079e534a23cea3dde16715c04e43f4a498ff44c406ca5de44516fdcace5bbf` | Combined 638/638, `FULL: PASS` |
| `S7_debug/evidence/baseline/full_directed.xml` | `5482379f753136788bba774d32267990a64e14d0de7035bc256b0e1189e412fd` | Machine-readable directed result |
| `S7_debug/evidence/baseline/wall.txt` | `94c56593f3ba56b181ad11de05d98ea8576b7f6c5b629dc1a50545deb850f148` | 9 s smoke / 266 s full; wrapper method recorded |

### S7 inputs (SHA-256)

| Path | SHA-256 |
|---|---|
| `task.yaml` | `81ea7359b392f490f5bdaf991b7ee5aff28db46d9e78b3c96f5b032bfed196d1` |
| `gates.yaml` | `5a0b5320b4bc8bc682ad499b579cd8a9ada1238168d3c1ad6a146ed0ca1f8313` |
| `S4_vplan/manifest.yaml` | `dfae2895d6429f273530f2acb0b4853dc0f9ac5808e0c729fcd7fe76b9c07da9` |
| `S4_vplan/vplan.yaml` | `3dbf2d3ee8f595f2b68bd05269570a2458d2c59858000f00ac7231017445224d` |
| `S4_vplan/coverage.yaml` | `9dcafb3ec25db9cc8ca887575eefa32d1adb1da73bee6d7319e3a0f43565b596` |
| `S4_vplan/formal.yaml` | `42acba309dde157bd0365ad405f8b6908c950a5bad01ea21dfa41e493b8c467b` |
| `S4_vplan/signoff.yaml` | `80f8874c5caa0e3867c862a3f62c5e5a712bbbdceb22e2b749c9a4a7556ae22c` |
| `S5_rtl/manifest.yaml` | `6a314f234aa1c3e97c03feae9d3efa06d0130189086bb375d0cea527c1284866` |
| `S5_rtl/evidence/port_diff.md` | `86e8b7c7b446e531b16a81101f8648afc147a15f8cfc9e7eb7718602b1f22dea` |
| `S6_tb/manifest.yaml` | `88015974dffdda2d8a372c6340955b354d230d0a5f8813e97448450e4b15e742` |
| `S6_tb/equivalence.md` | `480057b69a42bdfca7714350db86a773cb2724723601d0409d2b011a0fa3a2ae` |
| `S6_tb/formal/formal_summary.log` | `b3c9cb4484e14f1be3e4ac2f2cdf7a5679fc02ee23c556bb3b0883b16402c869` |
| `S6_tb/sim/Makefile` | `a8cf48b204afd8b22102cf9d6c713b310d9c2a7c39be0e62e569b927918d7e8a` |
