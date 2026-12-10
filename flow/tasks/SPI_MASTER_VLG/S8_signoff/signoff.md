# Signoff report: SPI_MASTER_VLG

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S8_signoff` |
| Owner | `signoff-auditor` |
| Audit date | `2026-12-10` |
| Gate | `ACCEPT` (pending, human-only) |
| Audit verdict | **PASS** for the S8 evidence audit; ACCEPT remains a human decision |
| Evidence index | `flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence.md` |
| Tool report | `flow/tasks/SPI_MASTER_VLG/S8_signoff/tool_report.md` |
| Delivered design | Verilog-2001 (IEEE 1364-2001) derived port of `SPI_MASTER` |

This report is an independent audit. The agent did not modify RTL, TB, spec,
register map, microarchitecture, vplan, or S6/S7 evidence, and did not run
`rtlctl gate`. All S8 re-runs were written under `S8_signoff/evidence/`; the
post-rerun hash audit proves the S0-S7 hashed outputs are unchanged.

---

## 1. Scope delivered

### 1.1 Delivered design

- **RTL**: five Verilog-2001 files under `S5_rtl/rtl/core/`
  - `spi_master_top.v` — top-level integration and frozen 15-port G1 interface.
  - `spi_apb_regs.v` — APB3 decode, register file, read mux, FIFO side effects,
    W1C flags, threshold history, IRQ.
  - `spi_fifo.v` — 16x8 circular flop FIFO, 4-bit pointers, 5-bit exact level.
  - `spi_engine.v` — IDLE/ACTIVE/CS_HOLD frame engine, 16-bit divider, 4-bit
    half-edge counter, TX/RX shift registers, latched MODE/DIV/LOOPBACK.
  - `spi_reset_sync.v` — two-flop async-assert / sync-deassert reset
    synchronizer.
- **TB**: cocotb package, APB driver, SPI monitor, external SPI slave,
  scoreboard, coverage model, directed/full/coverage tests, DUT-profile
  Makefile, fixed seed files, and summary script under `S6_tb/`.
- **Inherited contract documents**: `S1_spec/spec.md`, `regmap.yaml`,
  `model.py`; S2 architecture and decision; S3 microarchitecture/FSM/timing/
  coding plan; S4 vplan, coverage, formal, signoff. All byte-identical to the
  signed-off `SPI_MASTER` baseline (S1-S4 REUSE records).
- **Change record**: `S5_rtl/evidence/port_diff.md` (port/parameter parity,
  SV-to-Verilog construct map, FF/cell comparison), `S6_tb/equivalence.md`
  (SV-vs-VLG equivalence basis and limits), `S7_debug/triage.md`.
- **Delivery view**: `deliver/SPI_MASTER_VLG/` with `rtl/`, `tb/`, the
  runnable `S6_tb/sim` + `S6_tb/tb` + `S5_rtl` + `S1_spec/model.py` tree,
  `regmap.yaml`, integration `README.md`, and `SHA256SUMS` (41 entries).

### 1.2 What is inherited vs re-verified

| Area | Status in this task | S8 treatment |
|---|---|---|
| S1 spec / regmap / model | Byte-identical copy (`SPI_MASTER` G1) | Hash-verified; S8 model self-test PASS |
| S2 architecture / decision | Byte-identical copy | Hash-verified |
| S3 microarchitecture / FSM / timing | Byte-identical copy (G2) | Hash-verified |
| S4 vplan / coverage / formal / signoff | Byte-identical copy (G3) | Hash-verified; 48 F / 39 VF / 67 VS / 217+104 bins / 19 FP re-counted |
| G1 / G2 / G3 approvals | Inherited from `SPI_MASTER`, re-issued for VLG by `SPI reviewer` | Gate records and review hashes recomputed |
| RTL | New Verilog-2001 port of the signed-off SV | Re-linted, re-synthesized (strict 2001 and `rtlctl`), Icarus `-g2001`, re-simulated |
| TB / seeds / scoreboard | Copied from `SPI_MASTER`; one structural-test source-selection adaptation | Re-hashed; S8 re-ran smoke/full/coverage |
| Formal harness | Copied; only DUT source extension changed | 24/24 re-run in S8 |
| SV-vs-VLG equivalence | New in S6 | Comparator re-run in S8 against the recorded result sets |
| Line/toggle code coverage | New in S8 (S6/S7 did not run it) | Run in S8; 99.0% / 92.1% |
| `deliver/` | New in S8 | Built by byte copy; `SHA256SUMS` re-verified |

### 1.3 Known exclusions

The G1 scope excludes multi-chip-select, DMA, 16/32-bit frames, quad/dual SPI,
CDC, scan/DFT, and power management. The S8 audit also does not claim STA or
placed-and-routed timing closure, board-level SPI timing, formal proof for
DIV > 1, or a side-by-side SV/VLG waveform diff (section 8). No new feature,
scenario, formal target, or waiver was added by the port.

---

## 2. Gate history

### 2.1 VLG gates (inherited reuse gates)

Exact `gates.yaml` records (`flow/tasks/SPI_MASTER_VLG/gates.yaml`):

| Gate | status | approved_by | approved_at | manifest_sha256 | review_report | review_sha256 |
|---|---|---|---|---|---|---|
| G1 | approved | `SPI reviewer` | `2026-12-10T08:17:55+00:00` | `9f891ac76da3ed04212957f39fcd18e975063b5e617bd9e80547fb8724a67a9c` | `flow/tasks/SPI_MASTER_VLG/reviews/G1-review.md` | `ed7de8e40e79984114d02da5847ae5a5e83df5ff5c8bb32679aba56081c665dd` |
| G2 | approved | `SPI reviewer` | `2026-12-10T08:20:39+00:00` | `a25b268ef26c4420369aa0c703d9145bc83cbcc4dfede9d286b878c342cb3c17` | `flow/tasks/SPI_MASTER_VLG/reviews/G2-review.md` | `55440047c5a53361f9450f9c350929a9faee2e24c27f5f34faab5bc259960a98` |
| G3 | approved | `SPI reviewer` | `2026-12-10T08:20:40+00:00` | `dfae2895d6429f273530f2acb0b4853dc0f9ac5808e0c729fcd7fe76b9c07da9` | `flow/tasks/SPI_MASTER_VLG/reviews/G3-review.md` | `ecda154558cde941f76856a4a3fe1c991f5f6b8820c51e3e2058a1dbd9cab8bc` |
| ACCEPT | pending | null | null | null | null | null |

The three review reports recommend **PASS** (11, 8, and 9 evidence paths checked
respectively). Recomputed in S8: every recorded `manifest_sha256` and
`review_sha256` matches the current file (`evidence/hash_audit_post.log`).

Gate notes (quoted): G1/G2/G3 each record
`"G1|G2|G3 inherited from SPI_MASTER; Inherited from the frozen SPI_MASTER
artifacts; reuse declaration only, no new design content."`

### 2.2 Dependency gate (`SPI_MASTER` ACCEPT)

| Field | Value |
|---|---|
| Gate | `ACCEPT` on `flow/tasks/SPI_MASTER/gates.yaml` |
| Status | approved |
| Approved by | `SPI reviewer` |
| Approved at | `2026-12-10T03:34:00+00:00` |
| Note | `ACCEPT: waivers revalidated at ACCEPT; FP-015 bmc d24 re-accepted; vplan doc drift accepted; Icarus not run (Verilator signoff); manifest_sha256 refreshed after the post-approval G1 metadata refresh (S8 manifest v5); approval decision, approved_by/at and review_sha256 unchanged` |
| manifest_sha256 | `69dd6ac2c59344dad86090d6e41b4274cb3462d157043bc7303c942db80cab80` (recomputed MATCH) |
| review_report | `flow/tasks/SPI_MASTER/reviews/ACCEPT-review.md` |
| review_sha256 | `8633de40155518ddfd0e6727b3ede927965dc5c6fb23173d01bc64a0061bc677` (recomputed MATCH) |

### 2.3 Order and self-approval

- Gate order is strict: G1 `08:17:55` < G2 `08:20:39` < G3 `08:20:40`
  (same UTC day), all before the S8 audit. ACCEPT is pending.
- No gate is self-approved: the approver `SPI reviewer` is distinct from the
  VLG stage owners (`spec-modeler`, `microarchitect`, `verif-planner`) and from
  the S8 owner (`signoff-auditor`).
- `rtlctl status SPI_MASTER_VLG`: S0-S7 `approved`, `q=0`, `b=0`; S8 was
  `draft` at audit start.

---

## 3. Verification evidence (hard gates)

| HG | Criterion | Result | Evidence |
|---|---|---|---|
| HG-001 | 0 regression failures/timeouts/unwaived skips | **PASS** | S8 smoke 70/70, full 638/638; `evidence/sim_smoke/smoke.log`, `evidence/sim_full/full.log` |
| HG-002 | 0 assertion failures | **PASS** | 0 `AssertionError`/FAIL/TIMEOUT markers in all S8 logs; monitor/scoreboard checked every transaction; formal 24/24 |
| HG-003 | Lint 0 errors, warnings triaged | **PASS** | `evidence/lint.log`: exit 0, 0 errors, 0 warnings |
| HG-004 | Synthesis no latch/multi-driver/undriven | **PASS** | `evidence/synth.log` and `evidence/synth_strict_v2001.log`: `check` 0 problems; 385 FF / 1712 cells |
| HG-005 | 19/19 formal proven or approved bounded | **PASS with re-accept** | `evidence/formal_rerun.log`: 24/24 sby; FP-003/FP-015/FP-019 are plan-sanctioned bounded `bmc` |
| HG-006 | Functional/cross coverage closed or waived | **PASS** | `evidence/sim_full/full_directed.log`: 217/217, 102/104 + 2 approved CX-004 = 104/104 |
| HG-007 | Line >= 95%, toggle >= 85% | **PASS** | `evidence/coverage/coverage_line_toggle.txt`: line 99.0% (103/104), toggle 92.1% (1601/1738) |
| HG-008 | Every must-pass VF/F has evidence | **PASS** | `evidence/traceability_audit.log`: 48/48 F, 39/39 VF, 38/38 directed tests matched by name |
| HG-009 | Gate order and no blockers | **PASS** | `gates.yaml`; `rtlctl status`: q=0 b=0 all stages; G1<G2<G3; ACCEPT pending |
| HG-010 | Oracle/model health | **PASS** | `evidence/model_selftest.log`: `SPI_MASTER S1 model self-test: PASS`; model byte-identical (`7f81575c…`); scoreboard uses it at transaction boundaries |
| HG-011 | Fixed seeds and reproduction | **PASS** | `seeds_smoke.txt` 1-10, `seeds_full.txt` 1001-1120; byte-identical to SPI_MASTER; S8 re-ran both |
| HG-012 | Waiver approval, no wholesale waiver | **PASS with metadata gap** | W-001, W-COV-001/002, CX-004 x2 inherited and approved; no new VLG waiver; expiry field absent (GAP-WAIVER-01) |

---

## 4. Regression

S8 independent re-run with the frozen fixed seed lists (`DUT=vlg`):

| Tier | Seeds | Test executions | Pass | Fail | Timeout | Skip | Log |
|---|---:|---:|---:|---:|---:|---:|---|
| smoke | 1-10 | 70 | 70 | 0 | 0 | 0 | `evidence/sim_smoke/smoke.log` |
| full directed | 1 | 38 | 38 | 0 | 0 | 0 | `evidence/sim_full/full_directed.log` |
| full random | 1001-1120 | 600 | 600 | 0 | 0 | 0 | `evidence/sim_full/full_seeds.log` |
| **full combined** | 1 + 1001-1120 | **638** | **638** | **0** | **0** | **0** | `evidence/sim_full/full.log` |

Signatures: `SMOKE: PASS (all seeds in seeds_smoke.txt)`,
`FULL DIRECTED: PASS`, `FULL SEEDS: PASS (120 seed(s))`,
`FULL: PASS (directed suite + seeds)`. Every smoke seed reported
`TESTS=7 PASS=7 FAIL=0 SKIP=0`; every full seed reported
`TESTS=5 PASS=5 FAIL=0 SKIP=0`.

S7 already had 0 failures; `S7_debug/failures.yaml` is an empty list and
`patches/` has no patch. No RTL or TB change occurred between S6 approval and
this audit (hash audit, section 5). The full directed suite includes one
complete DIV=65535 frame in `test_cov_cx001_cx003_div_modes`, all four SPI
modes, reset-during-frame/hold, CS_HOLD, threshold edges, boundary writes, and
the W1C/overflow cases.

---

## 5. Hash audit

Command: `python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence -p 'audit_hashes_test.py' -v`
Log: `evidence/hash_audit_post.log` (run after all S8 re-runs).

| Stage | checked | pass | fail | missing | directory entries |
|---|---:|---:|---:|---:|---:|
| S0_intake | 1 | 1 | 0 | 0 | 0 |
| S1_spec | 5 | 5 | 0 | 0 | 0 |
| S2_arch | 3 | 3 | 0 | 0 | 0 |
| S3_microarch | 5 | 5 | 0 | 0 | 0 |
| S4_vplan | 5 | 5 | 0 | 0 | 0 |
| S5_rtl | 11 | 10 | 0 | 0 | 1 (`rtl/core`) |
| S6_tb | 125 | 124 | 0 | 0 | 1 (`tb`) |
| S7_debug | 4 | 3 | 0 | 0 | 1 (`patches`) |
| **Total** | **159** | **156** | **0** | **0** | **3** |

Gate hashes recomputed: VLG G1/G2/G3 manifest and review hashes MATCH; the
`SPI_MASTER` ACCEPT manifest hash `69dd6ac2…` and review hash `8633de40…` MATCH.
The same audit was executed before the re-runs (console: 156/156 hashed outputs,
0 fail, 0 missing); the post-rerun log is the durable proof that no S6/S7 hashed
artifact was modified.

---

## 6. Static checks

- **Lint** (`python3 -m rtlctl lint SPI_MASTER_VLG`): exit 0; Verilator 5.055
  reports 0 errors and 0 warnings. Four targeted local lint regions are
  inherited from the SV source with their original reasons (`SYNCASYNCNET`,
  two `UNUSEDSIGNAL`, `PINCONNECTEMPTY`); no global `-Wno`.
- **Synthesis** (`python3 -m rtlctl synth SPI_MASTER_VLG --top spi_master_top`):
  exit 0; Yosys `CHECK` reports **0 problems** (no latch, multi-driver,
  undriven net, or combinational loop). 1712 design cells, 385 flip-flops
  (337 DFFE + 45 DFF + 3 DFF1), 5 submodules. One unique warning (2 total): the
  two 16x8 FIFO arrays map from `mem` to registers, which is the planned flop
  FIFO and matches the SV baseline.
- **Strict Verilog-2001 parse**: `rtlctl synth` internally passes `-sv`, so S8
  also ran Yosys `read_verilog` **without `-sv`** on the five `.v` files:
  0 problems, 1712 cells / 385 FF (`evidence/synth_strict_v2001.log`). Icarus
  `-g2001` compile also passes (`evidence/icarus_g2001_compile.log`).
- **Structure/ports**: 15 top-level ports matching G1 Table 2.1; exactly one
  `spi_cs_n`; two 16x8 FIFOs. Source scan: no `always_ff`/`always_comb`/
  `always_latch`/`logic`/`typedef`/`enum`/`package`/`interface`/`class`/
  `$clog2`/`$bits`/`$size`/`initial`/SVA constructs. All 12 sequential blocks
  use `posedge PCLK` with `negedge rst_sync_n` or `negedge PRESETn`; no
  `spi_sclk` edge.
- **CDC/RDC**: single `PCLK` domain; `spi_sclk` is a generated data output, not
  a clock; the only reset-crossing structure is the two-flop reset synchronizer.
  No data CDC and no asynchronous FIFO.
- **Structural parity**: S8 re-synthesized the SV baseline independently (1712
  cells / 385 FF / 337+45+3 DFF), identical to VLG
  (`evidence/synth_sv_baseline.log`).

---

## 7. Coverage

### 7.1 Functional and cross

Source: `evidence/sim_full/full_directed.log` and the S8 coverage re-run
`evidence/coverage/coverage/coverage.log`.

| Metric | Result | Accounting |
|---|---|---|
| Functional bins | **217/217** | closed |
| Cross bins | **102/104** | + 2 inherited, approved CX-004 waivers = **104/104** |
| Unknown | 0 | — |
| Missing bins | `CX-004/rx_full0_discard`, `CX-004/rx_full1_push` | both approved waivers, not open holes |

The coverage model was re-counted from `coverage.yaml`: 33 functional
coverpoints / 217 bins, 11 cross coverpoints / 104 bins, 4 analysis checks.
No bin was deleted, renamed, or re-targeted. The coverage summary is emitted by
the 38-test directed suite; the 120 random seed processes are not aggregated
(OBS-03). The directed suite alone closes all bins, so closure does not depend
on aggregation.

### 7.2 Code coverage

Source: `evidence/coverage/coverage_line_toggle.txt`.

| Scope | Line | Toggle |
|---|---:|---:|
| **Overall** | **99.0% (103/104)** | **92.1% (1601/1738)** |
| `spi_apb_regs` | 100.0% (28/28) | 88.3% (505/572) |
| `spi_engine` | 98.5% (64/65) | 100.0% (338/338) |
| `spi_fifo` | 100.0% (8/8) | 100.0% (350/350) |
| `spi_master_top` | — (in total) | 85.0% (398/468) |
| `spi_reset_sync` | 100.0% (3/3) | 100.0% (10/10) |

HG-007 targets (line >= 95%, toggle >= 85%) are met. The single uncovered line
is the illegal-state default branch in `spi_engine.v`, unreachable from reset;
FP-001 and its recovery companion are the safety evidence. W-COV-002 nominally
covers this line/toggle only if synthesis optimizes the branch; this synthesis
keeps it and the line gate is met, so no line waiver is required. Branch /
expression coverage is 0/0 (not instrumented), per Q-S4-5 report-only.

---

## 8. Formal

S8 re-ran all sby configs with `python3 -m rtlctl formal SPI_MASTER_VLG`:
**24/24 pass**, covering 19/19 `formal.yaml` properties plus the FP-001
illegal-state recovery companion and the four DIV=1 second runs
(`evidence/formal_rerun.log`).

Mechanics re-checked in S8:

- `make -f sync.mk verify-copies` → `PASS (24 sby, 5 gen, 24 wrappers)`: the 24
  wrappers are byte-identical to `SPI_MASTER`; the 24 `.sby` files differ only
  in the DUT extension; the 5 `gen_*.ys` differ only in the DUT read line
  (`evidence/harness_verify_copies.log`).
- No `assume` statement exists in any wrapper or `.sby` (grep of
  `S6_tb/formal/*.sv` and `*.sby`: 0 matches).
- Every proof points at the five `.v` sources in this task.

| Property | Requirements | Mode | Depth | S8 result |
|---|---|---|---:|---|
| FP-001 | F-016, F-042 | prove / k-induction | 12 | PASS |
| FP-001-recovery | F-016, F-042 | prove / k-induction | 6 | PASS |
| FP-002 | F-016, F-043 | prove / k-induction | 40 / 72 | PASS |
| **FP-003** | F-013, F-022 | **bmc (bounded)** | **40 / 72** | PASS |
| FP-004 | F-022, F-023 | prove / k-induction | 10 | PASS |
| FP-005 | F-028, F-029, F-044 | prove / k-induction | 20 | PASS |
| FP-006 | F-031, F-044 | prove / k-induction | 14 | PASS |
| FP-007 | F-030, F-036, F-037 | prove / k-induction | 20 | PASS |
| FP-008 | F-038 | prove / k-induction | 10 | PASS |
| FP-009 | F-035, F-041 | prove / k-induction | 20 | PASS |
| FP-010 | F-010 | prove / k-induction | 24 | PASS |
| FP-011 | F-002, F-003, F-006 | prove / k-induction | 6 | PASS |
| FP-012 | F-015, F-026 | prove / k-induction | 24 / 40 | PASS |
| FP-013 | F-040 | prove / k-induction | 6 | PASS |
| FP-014 | F-011, F-042 | prove / k-induction | 12 | PASS |
| **FP-015** | F-014, F-023 | **bmc (bounded)** | **24** | PASS |
| FP-016 | F-004, F-046 | prove / k-induction | 6 | PASS |
| FP-017 | F-009 | prove / k-induction | 8 | PASS |
| FP-018 | F-027, F-044 | prove / k-induction | 8 | PASS |
| **FP-019** | F-019 | **bmc (bounded)** | **20 / 40** | PASS |

Bounded-property disposition:

- **FP-003**: `bmc` 40 at DIV=0 and 72 at DIV=1. `formal.yaml` lists
  `fallback: bounded proof plus VS-017/VS-018`; the DIV>1 range is simulation
  evidence.
- **FP-015**: `bmc` 24. `formal.yaml` lists `fallback: bounded proof plus
  VS-019/VS-038/VS-039`; the plan's depth was 8 and the S6 run used 24 so that
  CS_HOLD is reachable from reset. The `SPI_MASTER` ACCEPT note explicitly
  re-accepted this as `FP-015 bmc d24`.
- **FP-019**: `bmc` 20 at DIV=0 and 40 at DIV=1. `formal.yaml` lists
  `fallback: bounded proof plus VS-026/VS-029`; the DIV=1 40-deep run is an
  expansion of the plan's single depth-20 run.

These are the same modes and depths used on the signed-off SV baseline
(`SPI_MASTER/S6_tb/formal/formal_summary.log`: 24/24 pass), so the port
introduces no new formal downgrade. ACCEPT should nevertheless re-accept
FP-003/FP-015/FP-019 as bounded (GAP-FORMAL-01).

---

## 9. SV-vs-VLG equivalence

`S6_tb/equivalence.md` is the design-team claim; S8 re-checked it against the
raw logs and re-ran the comparator.

| Claim | S8 verification | Result |
|---|---|---|
| SV full 638/638 | `S6_tb/sim/results/dut_sv_full/full.log`: `FULL DIRECTED: PASS`, `FULL SEEDS: PASS (120 seed(s))`, `FULL: PASS` | PASS |
| VLG full 638/638 | `S6_tb/sim/results/full.log`: same three signatures | PASS |
| SV smoke 70/70 | `S6_tb/sim/results/dut_sv/smoke.log`: 10 × `TESTS=7 PASS=7 FAIL=0 SKIP=0` | PASS |
| Identical coverage | SV and VLG directed logs both print `functional 217/217`, `cross 102/104`, same two CX-004 missing bins | PASS |
| Per-test comparator | `make -C .../S6_tb/formal compare` → `directed vlg=38 sv=38`, `full-random vlg=600 sv=600 seeds=120/120`, `smoke vlg=70 sv=70`, `RESULT: PASS` (`evidence/equivalence_compare.log`) | PASS |
| Formal identical | 24/24 on both DUTs with the same property/depth set | PASS |
| Structural identical | S8 SV synth 1712 cells / 385 FF (337+45+3); VLG the same | PASS |
| Divergences | Comparator reports 0 divergent test keys/statuses; `equivalence.md` §8 says none | PASS |

Comparison limits (must not be over-claimed): no simultaneous SV+VLG
VCD/FST diff and no cycle-by-cycle lockstep transaction trace was performed.
Each run is checked by the same cocotb monitor, S1-model scoreboard, and
pin-level SPI slave/checker. The comparison basis is identical tests, seeds,
coverage summary, formal set, and synthesis profile. This is recorded as
GAP-EQ-01: the `task.yaml` DoD wording says "waveform comparison", so ACCEPT
should either accept this documented basis or request a separate cross-DUT
waveform run.

---

## 10. Waivers

| ID | Scope | Owner / approval | Status |
|---|---|---|---|
| W-001 | Mid-burst CPOL/MODE change while `spi_cs_n` low | `G3 reviewer`, 2026-12-09T11:00Z | inherited, approved |
| W-COV-001 | `CX-001` bin `mode_change_during_burst_cpol_flip` | `G3 reviewer`, 2026-12-09T11:00Z | inherited, approved |
| W-COV-002 | Illegal-state `2'b11` line/toggle only if synthesis optimizes it | `G3 reviewer`, 2026-12-09T11:00Z | inherited, approved; branch not optimized |
| CX-004/rx_full0_discard | RX not full at completion + discard | `verif-planner`; approved by G3/ACCEPT reviewer 2026-12-10 | inherited, logically impossible |
| CX-004/rx_full1_push | RX full at completion + push | `verif-planner`; approved by G3/ACCEPT reviewer 2026-12-10 | inherited, logically impossible |

No new VLG waiver was introduced. No must-pass `VF-xxx` or `F-xxx` is waived
wholesale. The CX-004 bins remain registered in `coverage.yaml`; they are not
deleted and not counted as unwaived holes. GAP-WAIVER-01: the source waiver
records have no explicit expiry field; ACCEPT is the review point.

---

## 11. Integration notes

The delivery view is `deliver/SPI_MASTER_VLG/`; its `README.md` has the full
integration notes. Summary:

- **Clock/reset**: one `PCLK` (50 MHz target); `PRESETn` async assert, sync
  deassert through two flops. No CDC. `spi_miso` is sampled at generated SCLK
  sample edges; the external slave must meet the half-period window.
- **APB3**: 32-bit data, 12-bit byte address, `PREADY=1`, `PSLVERR=0`, zero wait
  states; side effects once at the access-phase edge. `regmap.yaml` is the
  frozen register map.
- **IRQ**: active-high level, `|(INT_STATUS & INT_EN)`; sticky W1C flags, set
  wins over clear; sample after the PCLK edge.
- **CS_HOLD**: CS stays low across a burst while enabled and TX non-empty;
  deasserts at least one SCLK half-period after the final edge; BUSY is 1 in
  ACTIVE and CS_HOLD.
- **DIV**: SCLK half-period `(DIV+1)` PCLK cycles; `DIV=0` is `PCLK/2`; change
  only while `BUSY=0`.
- **Loopback**: `CTRL.LOOPBACK=1` feeds `spi_mosi` to the RX sampler; `spi_mosi`
  still drives the pin.
- **Unsupported**: mid-burst MODE/CPOL changes; software must change them only
  while `STATUS.BUSY=0`.
- **Derived-port caveat**: the RTL is a mechanical Verilog-2001 port of the
  `SPI_MASTER` SV sources; the `DUT=sv` build profile points outside the
  delivery view and is not part of the delivered tree. The delivered default is
  `DUT=vlg`.
- **Runnable tree**: `deliver/SPI_MASTER_VLG/S6_tb/sim/` preserves the S6
  relative paths; `rtl/` and `tb/` are convenience copies. S8 executed
  `make -C deliver/SPI_MASTER_VLG/S6_tb/sim smoke` in the delivery tree:
  **70/70 PASS** (`evidence/deliver_smoke.log`).

---

## 12. Residual risks and what would invalidate the signoff

### 12.1 Residual risks

| ID | Risk | Impact | Mitigation / disposition |
|---|---|---|---|
| R-001 | Mid-burst CPOL/MODE unsupported | Slave protocol violation if software ignores `BUSY=0` | G2-R2; W-001/W-COV-001; idle-time mode tests |
| R-002 | S1 model not cycle-accurate for CS_HOLD | False fail/hidden CS bug if used as pin oracle | Waveform checker/F-023; FP-003/004/015 |
| R-003 | Formal DIV abstraction (0/1 only) | Bug only at large DIV could escape formal | VS-017/VS-018 DIV sweep incl. 65535; full frame in full |
| R-004 | DIV=65535 full frame only in full | Smoke misses end-of-frame max-divider bug | Full regression includes one complete frame |
| R-005 | External MISO timing | Board may violate DIV=0 window | System constraint; increase DIV |
| R-006 | 4-core/3 GB pressure | Timeouts/OOM | 4 workers max; no timeout observed |
| R-007 | Illegal-state branch optimized | Line/toggle gap | FP-001 + recovery; W-COV-002 |
| R-008 | Same-cycle API ordering in model | Wrong TB prediction | FP-008/VS-054 define RTL ordering |
| R-009 | Icarus is compatibility-only | Tool-specific difference not fully checked | Verilator signoff; Icarus smoke + `-g2001` compile reported separately |
| R-VLG-01 | Copy-based TB maintenance | Future `SPI_MASTER` TB fixes do not propagate automatically | TB is a one-time copy; future fixes require explicit TB-owner propagation (S7 NM-2/RR-05) |
| R-VLG-02 | No cross-DUT waveform diff | A divergence invisible to scoreboard/coverage/formal could escape | Same monitor/scoreboard/coverage/formal on both; limit stated in `equivalence.md` §7 |

S7 RR-01..RR-08 are dispositioned in `evidence.md#residual-risk`; none is an
open failure.

### 12.2 What would invalidate this signoff

- Any edit to the five `.v` files, the TB package, the seeds, the S4 plan, or
  the S6 formal harness after this audit (all output hashes would break).
- Adding, removing, or relaxing a must-pass `VF`/`F`/`FP`, seed, coverage bin,
  or hard gate without a new G3 review.
- A failing S8 re-run, a new lint/synthesis problem, or an unwaived coverage
  hole discovered later.
- Using the SV results as VLG evidence, or claiming unbounded proof for
  FP-003/FP-015/FP-019 or formal DIV > 1.

---

## 13. Signoff conclusion

All twelve hard gates are **PASS**. The independent S8 re-runs match the
recorded S6/S7 evidence: smoke 70/70, full 638/638, functional 217/217, cross
102/104 + 2 approved waivers, line 99.0% / toggle 92.1%, lint 0 errors /
0 warnings, synthesis 0 structural problems with 385 FF, formal 24/24, and a
PASS SV-vs-VLG comparator. The post-rerun hash audit confirms 156/156 hashed
S0-S7 outputs; all VLG gate and review hashes and the `SPI_MASTER` ACCEPT
manifest/review hashes match.

Findings are documentation/metadata only, not verification failures:
GAP-DOC-01/02 (inherited vplan evidence path names not materialized; the S8
index supplies the concrete VLG test paths), GAP-WAIVER-01 (waiver expiry field
absent; ACCEPT is the review point), GAP-FORMAL-01 (FP-003/FP-015/FP-019 use
the plan-sanctioned bounded `bmc` fallback), and GAP-EQ-01 (no simultaneous
SV/VLG waveform diff; the matched-basis limit is documented). Formal and
equivalence items must be re-accepted at ACCEPT.

**ACCEPT is not approved by this report.** The human must run the gate command
with the ACCEPT review report.

---

## 14. 验收结论（中文）

- **已完成**：对 `SPI_MASTER` 的 Verilog-2001 派生端口做 S8 独立签核审计，
  包括：复核 VLG G1/G2/G3 与 `SPI_MASTER` ACCEPT 记录；重算 S0-S7 全部
  manifest/gate 哈希；独立重跑 smoke/full/coverage/lint/synth/formal；
  复跑 SV-vs-VLG 等价性比对；完成 Icarus 兼容性定向用例；生成
  `deliver/SPI_MASTER_VLG/` 自包含交付视图及 `SHA256SUMS`。
- **完成标准**：回归 0 失败、断言 0 失败、lint 0 error、综合无 latch/多驱/
  悬空、19/19 形式属性通过或按计划 bounded fallback、覆盖率缺口有批准
  waiver、交付视图自包含且与 S5/S6 源逐字节一致。
- **结果**：smoke 70/70，full 638/638（38 directed + 600 random），
  functional 217/217，cross 102/104 + 2 个继承 CX-004 waiver，line 99.0%、
  toggle 92.1%，formal 24/24（FP-003 40/72、FP-015 24、FP-019 20/40 为
  bounded bmc），lint/synth 全绿，等价性 comparator PASS，交付树 smoke
  70/70。上述硬门槛全部 PASS。
- **未覆盖 / 残余风险**：无 STA 与板级时序收敛；形式仅覆盖 DIV=0/1；
  FP-003/FP-015/FP-019 为有界证明；无 SV/VLG 同时例化的逐周期波形 diff；
  mid-burst CPOL/MODE 为不支持用例（W-001）；TB 为一次性拷贝，后续
  `SPI_MASTER` TB 修复需显式传播。
- **结论**：S8 审计 PASS；**ACCEPT 仍为 pending，必须由人工批准**，并请在
  批准时显式 re-accept FP-003/FP-015/FP-019 的 bounded 结果与继承 waiver。
- **复验入口**：`flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence.md`、
  `tool_report.md` 和 `S8_signoff/evidence/` 下的原始日志。
- **下一步**：
  1. `python3 -m rtlctl review SPI_MASTER_VLG ACCEPT`
  2. PASS 后由人工执行
     `python3 -m rtlctl gate SPI_MASTER_VLG ACCEPT --by "<human reviewer>" --review-report reviews/ACCEPT-review.md`
