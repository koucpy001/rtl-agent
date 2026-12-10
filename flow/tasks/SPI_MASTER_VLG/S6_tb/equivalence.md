# SV vs VLG equivalence report — SPI_MASTER_VLG S6

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S6_tb` (Phase 2: formal and equivalence) |
| Owner | `tb-engineer` |
| Date | 2026-12-10 |
| SV baseline | `flow/tasks/SPI_MASTER/S5_rtl/rtl/core/*.sv` (SPI_MASTER ACCEPT, 2026-12-10) |
| VLG DUT | `flow/tasks/SPI_MASTER_VLG/S5_rtl/rtl/core/*.v` |
| Toolchain | Yosys 0.71+218 (git 6291ebf7e), SBY v0.71-7-gb21f778, solver yices, Verilator 5.055 devel, cocotb 2.1.0, Python 3.12.12 |
| Open questions resolved | `S6V-Q1` (equivalence), `S6V-Q2` (formal) |

## 1. Claim

The Verilog-2001 DUT is functionally equivalent to the signed-off
SystemVerilog DUT on the full frozen S4 verification basis: the same 67
scenarios, the same fixed seed lists, the same scoreboard/monitor/checkers, the
same 217+104 coverage model, and the same 19 formal properties at the same
modes and depths. Both DUTs pass every check, and the machine-readable
per-test and coverage results are identical.

No divergence was found. The limits of the comparison are stated in section 7;
this is not a claim of a cycle-by-cycle dual-instance waveform diff.

## 2. Simulation equivalence

Two matched full runs were performed in this stage with the same TB package and
the same seed files:

- `DUT=sv` → `SPI_MASTER/S5_rtl/rtl/core/*.sv`, results in
  `S6_tb/sim/results/dut_sv_full/`.
- `DUT=vlg` → `SPI_MASTER_VLG/S5_rtl/rtl/core/*.v`, results in
  `S6_tb/sim/results/`.

| Tier | SV (`DUT=sv`) | VLG (`DUT=vlg`) | Match |
|---|---:|---:|---|
| Smoke (seeds 1–10, 7 tests each) | 70/70 | 70/70 | 70 test keys, same statuses |
| Full directed (8 coverage + 30 full tests) | 38/38 | 38/38 | 38 test keys, same statuses |
| Full random (seeds 1001–1120, 5 tests each) | 600/600 | 600/600 | 600 test keys, 120/120 seed files, same statuses |
| **Total** | **638/638** | **638/638** | 0 fail, 0 timeout, 0 skip on both |

The SV smoke side is `results/dut_sv/smoke.log` (70/70); the SV full side is the
matched run `results/dut_sv_full/full.log`. The VLG side is `results/smoke.log`
and `results/full.log`. The SV full run is also consistent with the
SPI_MASTER S6 signed-off baseline (`SPI_MASTER/S6_tb/sim/results/full_summary.log`:
638/638).

The per-test comparison is reproducible:

```bash
cd flow/tasks/SPI_MASTER_VLG/S6_tb/formal
make compare
```

Result:

```
directed: vlg=38 sv=38
full-random: vlg=600 sv=600 seeds=120/120
coverage: identical (3 summary lines)
  functional: 217/217 bins hit
  cross:      102/104 bins hit
  MISSING CX-004: rx_full0_discard, rx_full1_push
RESULT: PASS
smoke: vlg=70 sv=70
RESULT: PASS
```

The seed lists are byte-identical between the two profiles:
`seeds_smoke.txt` = `4c6884608917cd7f4e7197673e7323910423b5423970770d7a21760bcb1f6cf5`
and `seeds_full.txt` = `db9d800193dc82a1ab44e4aad9af358e4f27243dcb66e863a6dc483ed68061d5`.

## 3. Coverage equivalence

Both DUTs report the same functional and cross coverage from the same frozen
`coverage.yaml` bins:

| Metric | SV | VLG | Accounting |
|---|---:|---:|---|
| Functional bins | 217/217 | 217/217 | closed |
| Cross bins | 102/104 | 102/104 | plus 2 inherited CX-004 waivers = 104/104 |
| Unknown | 0 | 0 | — |
| Missing bins | `rx_full0_discard`, `rx_full1_push` | same | W-COV-001 / inherited SPI_MASTER S6 approval |

Evidence: `results/dut_sv_full/full_directed.log` and
`results/full_directed.log` contain the identical `COVERAGE SUMMARY` block; the
comparator above checks those three lines exactly. No coverage bin was changed
or waived for the VLG port; the two CX-004 waivers are inherited unchanged from
`SPI_MASTER/S6_tb/coverage_waivers_proposed.md`.

## 4. Formal equivalence

The frozen `SPI_MASTER/S6_tb/formal` harness was copied and adapted only for
the DUT language:

- Every `.sby` `[files]` DUT entry now points at
  `../../S5_rtl/rtl/core/spi_*.v`.
- `gen_*.ys` reads the DUT with `read -formal` (no `-sv`); the
  SystemVerilog wrappers are still read with `-sv`.
- All 24 wrapper files (`fp_*.sv`, `formal_*_env.sv`) are byte-identical to the
  frozen SPI_MASTER sources.
- All 24 `.sby` files are identical to the frozen configs except the DUT file
  extension; all 5 `gen_*.ys` files are identical except the DUT read line.
  Verified mechanically by `make -f sync.mk verify-copies`:
  `PASS (24 sby, 5 gen, 24 wrappers)`.
- No `assume` statement exists in any wrapper; no property, mode, or depth was
  changed or weakened.
- All `rename -output` probes resolve on the Verilog RTL. The recovery
  companion still uses `$procdff$248`, which is the `state` flip-flop created
  by the state process at `spi_engine.v:165`.

### Results (both DUTs)

24/24 sby runs pass on both; 19/19 `formal.yaml` properties are covered
(FP-001 additionally has the illegal-state recovery companion run).

| Property | Mode | Depth | VLG | SV |
|---|---|---:|---|---|
| FP-001 state legality | prove (k-induction) | 12 | PASS | PASS |
| FP-001 recovery companion | prove (k-induction) | 6 | PASS | PASS |
| FP-002 16 edges, DIV=0 / DIV=1 | prove (k-induction) | 40 / 72 | PASS | PASS |
| FP-003 CS setup/hold, DIV=0 / DIV=1 | **bmc** | **40 / 72** | PASS (bounded) | PASS (bounded) |
| FP-004 CS invariant | prove (k-induction) | 10 | PASS | PASS |
| FP-005 FIFO push/pop qualification | prove (k-induction) | 20 | PASS | PASS |
| FP-006 FIFO level invariant | prove (k-induction) | 14 | PASS | PASS |
| FP-007 event set equations | prove (k-induction) | 20 | PASS | PASS |
| FP-008 W1C set priority | prove (k-induction) | 10 | PASS | PASS |
| FP-009 threshold flags | prove (k-induction) | 20 | PASS | PASS |
| FP-010 reset abort | prove (k-induction) | 24 | PASS | PASS |
| FP-011 APB zero wait | prove (k-induction) | 6 | PASS | PASS |
| FP-012 config stability, DIV=0 / DIV=1 | prove (k-induction) | 24 / 40 | PASS | PASS |
| FP-013 IRQ equation | prove (k-induction) | 6 | PASS | PASS |
| FP-014 no start when disabled/empty (`enable_eff`) | prove (k-induction) | 12 | PASS | PASS |
| FP-015 BUSY/CS/SCLK relation | **bmc** | **24** | PASS (bounded) | PASS (bounded) |
| FP-016 invalid APB side effects | prove (k-induction) | 6 | PASS | PASS |
| FP-017 reset values | prove (k-induction) | 8 | PASS | PASS |
| FP-018 FIFO pointer exclusivity | prove (k-induction) | 8 | PASS | PASS |
| FP-019 MOSI sample/shift, DIV=0 / DIV=1 | **bmc** | **20 / 40** | PASS (bounded) | PASS (bounded) |

**Bounded properties:** FP-003 `bmc` depth 40 (DIV=0) and 72 (DIV=1);
FP-015 `bmc` depth 24; FP-019 `bmc` depth 20 (DIV=0) and 40 (DIV=1). These are
the S4/S6-approved bounded targets; they are not new downgrades.

FP-014 uses `enable_eff` per the frozen harness (S6-Q1 resolution), and the
`start == (state == IDLE && enable_eff && !tx_empty)` assertion is present
unchanged.

Evidence:

- VLG: `formal/FP-*.log` (24 per-run logs plus the combined
  `FP-002.log`, `FP-003.log`, `FP-012.log`, `FP-019.log`),
  `formal/formal_summary.log` (24/24 pass), command
  `python3 -m rtlctl formal SPI_MASTER_VLG`. The per-run logs were captured by
  `make run-logs`; the canonical `rtlctl formal` command then re-ran the same
  24 configs and returned 0 with every config pass.
- SV: `SPI_MASTER/S6_tb/formal/formal_summary.log` (24/24 pass), same harness
  and same `.sby` depths/modes.

## 5. Structural equivalence

From `SPI_MASTER_VLG/S5_rtl/evidence/port_diff.md` §6.2, the Yosys generic
synthesis profile is identical:

| Metric | SV | VLG | Delta |
|---|---:|---:|---:|
| Flip-flops | 385 | 385 | 0 |
| Total generic cells | 1712 | 1712 | 0 |

`check` reports 0 latch, 0 multi-driver, 0 undriven, and no combinational loop
on both. The 16×8 FIFO maps to registers on both (the expected
"Replacing memory `\mem` with list of registers" warning appears on both).

## 6. What is identical in the verification basis

- TB package: `tb/apb_driver.py`, `tb/coverage_model.py`, `tb/scoreboard.py`,
  `tb/spi_monitor.py`, `tb/spi_slave.py`, `tb/tb_env.py`,
  `tb/test_spi_smoke.py`, and `tb/test_spi_coverage.py` are byte-identical to
  SPI_MASTER. `tb/test_spi_full.py` differs only in the VS-023/VS-044
  structural analysis, which selects `RTL_DIR`/`RTL_EXT` instead of hardcoded
  `.sv` paths.
- Scoreboard oracle: `S1_spec/model.py` has the same SHA-256
  (`7f81575c69a8b4c7c63c1ccb5ac91c134741ec476c247e14717fef494c13decc`) in both
  tasks.
- Seeds: both fixed lists are byte-identical (hashes above).
- Stimulus and checks: the same directed scenarios, the same 120 random seeds,
  the same cocotb monitor, the same S1-model transaction scoreboard, and the
  same pin-level SPI slave/checker run against both DUTs.
- Formal: same 19 properties, same assumptions (none), same modes and depths.
- Synthesis: same 385 FF / 1712 cell profile.

## 7. What was compared and what was not

Compared:

- Every directed test name and pass/fail status (38 keys), every smoke seed's
  test names/statuses (10 seeds × 7 = 70 keys), and every full-random seed's
  test names/statuses (120 seeds × 5 = 600 keys), from the cocotb XML results.
- The full coverage summary (functional hit count, cross hit count, missing-bin
  list) from the directed logs.
- Formal pass/fail per sby config, and the property/mode/depth set from the
  copied configs.
- Structural FF and generic-cell counts from Yosys synthesis.

Not compared (explicitly out of scope for this report):

- No side-by-side VCD/FST waveform diff and no cycle-by-cycle transaction trace
  diff between a simultaneous SV and VLG instance. Each run is checked by the
  shared monitor/scoreboard/pin-level checkers, not against the other run's
  waveform.
- No dual-instance lockstep co-simulation.
- No code line/toggle coverage rerun for VLG in this phase; line/toggle
  coverage remains an S8 item and was not used to claim equivalence.
- Board-level MISO timing and analog effects are out of block scope (S4 R-005).

Why this is sufficient for the port: the change is a mechanical language port
(`.sv` → Verilog-2001 `.v`) with identical ports, parameters, hierarchy, and
internal probe names (S5 `port_diff.md`), identical 385 FF / 1712 cell
synthesis, identical formal proofs on the same properties/depths, and identical
matched test/coverage results on the full frozen regression. A divergence that
is invisible to all of those would have to escape the S1-model scoreboard, the
pin-level monitor, all 67 scenarios, all coverage bins, and all 19 formal
properties on one of the two DUTs.

## 8. Divergences

None.

Expected, non-divergent tool messages: Yosys prints "Replacing memory `\mem`
with list of registers" for the flop-based FIFO in the FIFO/top proofs. This is
the planned FIFO implementation and appears on both DUTs.

## 9. Residual gaps (inherited, not new waivers)

- Formal divider abstraction: FP-002/FP-003/FP-012/FP-019 prove DIV=0 and
  DIV=1; DIV=2..65535 is covered by simulation VS-017/VS-018 (S4 R-003).
- FP-003, FP-015, FP-019 are bounded `bmc` proofs per the approved S4/S6
  disposition, not unbounded induction.
- No cross-DUT waveform diff (section 7).

These are the same residual risks accepted at G3 and recorded at SPI_MASTER S6;
the VLG port adds none.

## 10. Evidence index

| Item | Path | Command/result |
|---|---|---|
| VLG smoke | `sim/results/smoke.log` | 10 seeds × 7 tests = 70/70 |
| VLG full directed | `sim/results/full_directed.log` | 38/38; coverage 217/217, 102/104 + 2 waivers |
| VLG full random | `sim/results/full_seeds.log` | 120/120 seeds, 600/600 tests |
| VLG full combined | `sim/results/full.log` | 638/638, FULL PASS |
| SV matched full | `sim/results/dut_sv_full/full.log` | 638/638, FULL PASS |
| SV matched directed | `sim/results/dut_sv_full/full_directed.log` | 38/38; same coverage summary |
| SV matched random | `sim/results/dut_sv_full/full_seeds.log` | 120/120 seeds, 600/600 tests |
| SV smoke | `sim/results/dut_sv/smoke.log` | 70/70 |
| Per-test comparator | `formal/compare_equivalence.py` | PASS (38/38, 600/600, 70/70, identical coverage) |
| VLG formal logs | `formal/FP-*.log` | 24/24 PASS |
| VLG formal summary | `formal/formal_summary.log` | 24 sby runs pass |
| Formal harness adaptation check | `formal/README.md`, `.sby`/`gen_*.ys` | wrappers byte-identical; only DUT source lines changed |
| Structural comparison | `../S5_rtl/evidence/port_diff.md` §6.2 | 385 FF / 1712 cells identical |

## 验收结论

- **做了什么**：把 SPI_MASTER 的 24 个 sby 形式验证配置迁移到 Verilog-2001
  DUT，只改 DUT 源文件列表（`.sv` → `.v`），用同一套 19 个属性、相同
  assumption、相同 mode/depth 在 VLG RTL 上跑完 24/24；同时用同一 TB、同一
  固定 seed 列表在 SV 和 VLG 上各跑一次完整回归，并用脚本比对每个测试结果
  和覆盖率汇总。
- **完成标准**：仿真 70/70（smoke）、38/38（directed）、600/600（random）、
  总计 638/638，两侧一致；覆盖率 217/217、102/104 + 2 个继承 CX-004 waiver，
  两侧一致；形式验证 24/24 sby、19/19 属性，两侧一致，其中 FP-003（40/72）、
  FP-015（24）、FP-019（20/40）为有界 bmc；结构 385 FF / 1712 cells 一致；
  没有发现任何 divergence。
- **如何复验**：`python3 -m rtlctl formal SPI_MASTER_VLG`；
  `scripts/tb_make.sh SPI_MASTER_VLG full DUT=sv RESULTS_DIR=results/dut_sv_full`；
  `make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal compare`（使用
  `compare_equivalence.py`）。
