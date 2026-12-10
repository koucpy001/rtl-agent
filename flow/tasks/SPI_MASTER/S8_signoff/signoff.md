# Signoff report: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S8_signoff` |
| Owner | `signoff-auditor` |
| Audit date | `2026-12-10` |
| Gate | `ACCEPT` (pending, human-only) |
| Audit verdict | **PASS** for the S8 evidence audit; ACCEPT is a human decision |
| Evidence index | `flow/tasks/SPI_MASTER/S8_signoff/evidence.md` |
| Tool report | `flow/tasks/SPI_MASTER/S8_signoff/tool_report.md` |

This report is an independent audit. The agent did not modify RTL, TB, spec, or
other stage artifacts, and did not run `rtlctl gate`. All S8 re-runs were
written under `S8_signoff/evidence/`; the post-rerun hash audit proves the S6/S7
hashed artifacts are unchanged.

---

## 1. Scope delivered

### 1.1 Delivered design

- **RTL**: five SystemVerilog files under `S5_rtl/rtl/core/`
  - `spi_master_top.sv` — top-level integration and frozen 15-port G1 interface.
  - `spi_apb_regs.sv` — APB3 decode, register file, read mux, FIFO side effects,
    W1C flags, threshold history, IRQ.
  - `spi_fifo.sv` — 16x8 circular flop FIFO with 4-bit pointers, 5-bit exact
    level, combinational read, pre-cycle push/pop qualification.
  - `spi_engine.sv` — IDLE/ACTIVE/CS_HOLD frame engine, 16-bit divider, 4-bit
    half-edge counter, TX/RX shift registers, latched MODE/DIV/LOOPBACK.
  - `spi_reset_sync.sv` — two-flop async-assert/sync-deassert reset
    synchronizer.
- **TB**: cocotb package, APB driver, SPI monitor, external SPI slave,
  scoreboard, coverage model, directed/full/coverage tests, Makefile, fixed
  seed files, and summary script under `S6_tb/`.
- **Documents**: `S1_spec/spec.md`, `regmap.yaml`, `model.py`; S2 architecture
  and decision; S3 microarchitecture/FSM/timing/coding plan; S4 vplan,
  coverage, formal, signoff; S6 formal harness; S7 triage.
- **Delivery view**: `deliver/SPI_MASTER/` with RTL copies, TB copies, model,
  register map, integration README, and `SHA256SUMS`.

### 1.2 Known exclusions

The G1 scope excludes multi-chip-select, DMA, 16/32-bit frames, quad/dual SPI,
CDC, scan/DFT, and power management. The S8 audit also does not claim STA/timing
closure, board-level SPI timing, formal proof for DIV > 1, or an Icarus run.
See section 8.

---

## 2. Gate history

| Gate | Status | Approved by | Date | Note |
|---|---|---|---|---|
| G1 | approved | `G1-reviewer` | `2026-12-09T07:25:42+00:00` | `SPI_MASTER-G1-20261209-01:SPI_MASTER G1 spec-freeze review`; approver spelling corrected `Gl-reviewer` -> `G1-reviewer` on 2026-12-10 (metadata only, approval unchanged; `manifest_sha256` refreshed to the corrected S1 manifest); manifest hash `af9ab466...18068a1` |
| G2 | approved | `G2-reviewer` | `2026-12-09T09:21:02+00:00` | `SPI_MASTER-G2-20261209-01: microarchitecture review accepted`; manifest hash `702120...1a4256` |
| G3 | approved | `G3 reviewer` | `2026-12-09T12:47:29+00:00` | `SPI_MASTER-G3-20261209-01:verification plan accepted`; manifest hash `ffdae8...5511b6`; review `reviews/G3-review.md` hash `1eee14...a660f` |
| ACCEPT | pending | — | — | human-only; not run by this agent |

Gate order is strict (G1 < G2 < G3). No stage is self-approved. S0-S7 manifests
are `approved` with `blockers: []`; every question is `resolved` or `waived` by
a named human. The G1 `approved_by` spelling was corrected on 2026-12-10 from
`Gl-reviewer` to `G1-reviewer` as a metadata-only fix; the approval, approver
identity, and gate order are unchanged, and the G1 `manifest_sha256` was
refreshed to the corrected `S1_spec/manifest.yaml` (`af9ab466...18068a1`).
G1/G2 do not record a `review_report` field; only G3 does, which is the gate
record required by the task brief. See `evidence.md#gate-history` and
`evidence.md#hash-audit`.

---

## 3. Verification evidence

| Item | Method | Evidence | Result | Waiver |
|---|---|---|---|---|
| HG-001 regression | smoke + full fixed seeds | `S8_signoff/evidence/sim_smoke/smoke.log`, `.../sim_full/full.log` | PASS 70/70, 638/638; 0 fail/timeout/skip | none |
| HG-002 assertions | cocotb assertions, monitor, scoreboard, formal | `S6_tb/sim/results/assertions.log`, `S8_signoff/evidence/formal_rerun.log` | PASS 0 AssertionError; 24/24 sby | none |
| HG-003 lint | Verilator `-Wall` | `S8_signoff/evidence/lint.log` | PASS 0 errors, 0 warnings | 4 local pragmas, documented |
| HG-004 synthesis | Yosys `synth` + `check` | `S8_signoff/evidence/synth.log` | PASS 0 structural problems; 385 FF | 1 planned memory-to-registers warning |
| HG-005 formal | 19 properties, 24 sby runs | `S8_signoff/evidence/formal_rerun.log` | PASS; FP-003/015/019 bounded | FP-015 fallback note |
| HG-006 functional/cross | full directed coverage report | `coverage_functional.txt`, `coverage_cross.txt`, `S8_signoff/evidence/coverage/coverage/coverage.log` | PASS 217/217; 102/104 + 2 approved = 104/104 | CX-004 x2 |
| HG-007 code coverage | Verilator line/toggle | `S8_signoff/evidence/coverage/coverage_line_toggle.txt` | PASS line 99.0% (103/104), toggle 92.1% (1601/1738) | 1 unreachable line; line gate met; W-COV-002 if optimized |
| HG-008 must-pass evidence | F/VF evidence index | `S8_signoff/evidence.md#traceability`, `.../vf-index` | PASS 48/48 F, 39/39 VF | GAP-DOC-01/02 |
| HG-009 gate order/blockers | gates.yaml + manifests | `gates.yaml`, `rtlctl status` | PASS G1<G2<G3; ACCEPT pending; 0 blockers | none |
| HG-010 oracle health | S1 model self-test | `S8_signoff/evidence/model_selftest.log` | PASS | model cycle limits |
| HG-011 seeds/reproduction | fixed seed files | `seeds_smoke.txt`, `seeds_full.txt`, `evidence.md#reproduction` | PASS 1-10 / 1001-1120; no failure | none |
| HG-012 waivers | human-approved waiver records | `coverage.yaml#waivers`, `vplan.yaml#unsupported_cases`, `coverage_waivers_proposed.md` | PASS; no wholesale waiver | expiry metadata gap |

---

## 4. Regression

S8 independent re-run, fixed seed lists:

| Tier | Seeds | Tests | Pass | Fail | Timeout | Skip |
|---|---:|---:|---:|---:|---:|---:|
| smoke | 1-10 | 70 | 70 | 0 | 0 | 0 |
| full directed | 1 | 38 | 38 | 0 | 0 | 0 |
| full random | 1001-1120 | 600 | 600 | 0 | 0 | 0 |
| **full combined** | **1 + 1001-1120** | **638** | **638** | **0** | **0** | **0** |

Signatures: `SMOKE: PASS`, `FULL DIRECTED: PASS`, `FULL SEEDS: PASS (120 seed(s))`,
`FULL: PASS (directed suite + seeds)`. S7 already had 0 failures; `failures.yaml`
is empty and there is no patch. The S8 full run includes one complete DIV=65535
frame in `test_cov_cx001_cx003_div_modes` and all 38 directed tests, including
the boundary-write, reset, CS_HOLD, and threshold cases.

---

## 5. Static checks

- **Lint**: `python3 -m rtlctl lint SPI_MASTER` -> exit 0; Verilator 5.055
  reports 0 errors and 0 warnings. Four targeted local pragmas are documented
  in S5-A4; no global `-Wno`.
- **Synthesis**: `python3 -m rtlctl synth SPI_MASTER --top spi_master_top` ->
  exit 0; Yosys `CHECK` reports **0 problems** (no latch, multi-driver,
  undriven net, or combinational loop). 1712 design cells, 385 flip-flops
  (337 DFFE + 45 DFF + 3 DFF1), 5 submodules. 1 unique warning (2 total): the
  two FIFO arrays are mapped from `mem` to registers, which is the planned flop
  FIFO and not a RAM. 385 FF is within the S2 500-FF ceiling.
- **CDC/RDC**: single `PCLK` domain; `spi_sclk` is a generated data output, not
  a clock. The only reset-crossing structure is the two-flop reset
  synchronizer. No data CDC and no asynchronous FIFO.
- **Ports/CS/depth**: 15 top-level ports matching G1 Table 2.1; exactly one
  `spi_cs_n`; two 16x8 FIFOs with exact 5-bit levels; `DIV=0` gives `PCLK/2`
  and every frame has 16 SCLK edges / 8 bits.

---

## 6. Coverage

- Functional: **217/217** bins hit.
- Cross: **102/104** hits + **2 approved CX-004 waivers** = **104/104
  accounting**; no unwaived cross hole.
- Code: line **99.0% (103/104)**; toggle **92.1% (1601/1738)**. HG-007 targets
  (line >= 95%, toggle >= 85%) are met.
- Per-file toggle: `spi_apb_regs` 88.3% (505/572), `spi_engine` 100%
  (338/338), `spi_fifo` 100% (350/350), `spi_master_top` 85.0% (398/468),
  `spi_reset_sync` 100% (10/10).
- The single uncovered line is the illegal-state default branch in
  `spi_engine.sv`, unreachable from reset; FP-001 recovery is the safety
  evidence. W-COV-002 nominally covers this line/toggle only if synthesis
  optimizes the branch; this synthesis keeps the branch, and the 95% line gate
  is met, so no line-coverage waiver is required.
- Coverage provenance: the in-process summary is emitted by the 38-test
  directed suite; the 120 random seed processes are not aggregated. The
  directed suite alone closes all bins, so this does not change closure
  (OBS-03).

See `evidence.md#coverage`, `#coverage-holes`, and `#code-coverage`.

---

## 7. Formal

S8 re-ran all 24 sby configs: **24/24 pass**, covering all 19 must-pass
properties plus the FP-001 recovery companion.

- Closed by k-induction: FP-001, FP-001-recovery, FP-002, FP-004, FP-005,
  FP-006, FP-007, FP-008, FP-009, FP-010, FP-011, FP-012, FP-013, FP-014,
  FP-016, FP-017, FP-018.
- **Bounded `bmc`**:
  - FP-003 (CS setup/hold): depth 40 at DIV=0, 72 at DIV=1.
  - FP-015 (BUSY/CS/SCLK relation): depth 24.
  - FP-019 (MOSI sample/shift): depth 20 at DIV=0, 40 at DIV=1.
- No source-level `assume` statement removes a property. The generated Yosys
  `formalff` SMT2 initial-state constraints are standard reset/initial-state
  handling, not user premises. FP-001's illegal state is injected in a separate
  recovery companion, not assumed away.
- FP-015's bmc is the plan's documented fallback because induction needs the
  full edge-history invariant. S6-A9 and S7 RR-03 record it; ACCEPT must
  explicitly re-accept it (GAP-FORMAL-01).
- The full DIV sweep (0, 1, 3, 15, 255, 65535) is simulation evidence; formal
  fixes DIV=0/1. This is a formal abstraction, not a waiver of F-013 (R-003).

---

## 8. What is not covered / residual risk

### 8.1 Not covered

- STA / placed-and-routed timing closure; S3/S5 timing is an estimate and S8
  reports Yosys cell counts only.
- Board-level SPI timing (external slave setup/hold, board delay).
- Formal proof for DIV > 1.
- Icarus execution: attempted, but the cocotb/Icarus Python embedding failed;
  Verilator is the signoff simulator.
- Mid-burst CPOL/MODE change: unsupported case, waived.
- Scan/DFT, power management, clock gating (out of scope).
- Branch/expression coverage: not instrumented; report-only.
- Random-seed coverage aggregation: directed suite closes all bins; seed hits
  are not aggregated.

### 8.2 Residual risks

| ID | Risk | Impact | Mitigation / disposition |
|---|---|---|---|
| R-001 | Mid-burst CPOL/MODE unsupported | Slave protocol violation if software ignores `BUSY=0` | G2-R2 constraint; W-001/W-COV-001; idle-time mode tests |
| R-002 | S1 model not cycle-accurate for CS_HOLD | False fail/hidden CS bug if used as pin oracle | Waveform checker/F-023; model only at transaction boundaries |
| R-003 | Formal DIV abstraction | Bug only at large DIV could escape formal | VS-017/VS-018 sweep and full DIV=65535 frame |
| R-004 | DIV=65535 full frame only in full | Smoke misses max-divider end-of-frame | Full regression includes one complete frame |
| R-005 | External MISO timing | Board may violate DIV=0 window | System constraint; software increases DIV |
| R-006 | 4-core/3 GB pressure | Timeouts/OOM | 4 sim workers max; formal serial; no timeout observed |
| R-007 | Illegal state branch optimized | Line/toggle gap | FP-001 + recovery; W-COV-002 |
| R-008 | Same-cycle API ordering in model | Wrong TB prediction | FP-008/VS-054 define RTL ordering |
| R-009 | Icarus compatibility-only | Tool difference not checked | Verilator signoff; Icarus reported not run |

S7 RR-01..RR-15 are carried and dispositioned in `evidence.md#residual-risk`.
The most important are RR-01 (CX-004 waivers), RR-02/03/04 (bounded FP-003 /
FP-015 / FP-019), RR-05 (W-001), RR-07 (DIV abstraction), and RR-13 (Icarus).

---

## 9. Waivers

| ID | Scope | Owner / approval | Review point | Expiry |
|---|---|---|---|---|
| W-001 | Mid-burst CPOL/MODE change (unsupported) | G3 reviewer; risk owner software integration + verif-planner | G3 / ACCEPT | Not recorded; ACCEPT revalidates |
| W-COV-001 | CX-001 `mode_change_during_burst_cpol_flip` bin | G3 reviewer | G3 / ACCEPT | Not recorded; ACCEPT revalidates |
| W-COV-002 | Illegal-state line/toggle if optimized | G3 reviewer | G3 / ACCEPT | Not recorded; ACCEPT revalidates |
| CX-004/rx_full0_discard | Logically impossible discard at non-full RX | verif-planner; approved by G3/ACCEPT reviewer | G3 / ACCEPT | Not recorded; ACCEPT revalidates |
| CX-004/rx_full1_push | Logically impossible push at full RX | verif-planner; approved by G3/ACCEPT reviewer | G3 / ACCEPT | Not recorded; ACCEPT revalidates |

No must-pass VF or F is waived wholesale. See `evidence.md#waivers`.

---

## 10. Integration notes

The delivery view is `deliver/SPI_MASTER/`; its `README.md` has the full
integration notes. Summary:

- **Clock/reset**: one `PCLK` (50 MHz target); `PRESETn` async assert, sync
  deassert through two flops. No CDC. `spi_miso` is sampled at generated SCLK
  sample edges; external slave must meet the half-period window.
- **APB3**: 32-bit data, 12-bit byte address, `PREADY=1`, `PSLVERR=0`, zero wait
  states; side effects once at the access-phase edge. Register map is
  `regmap.yaml`.
- **IRQ**: active-high level, `|(INT_STATUS & INT_EN)`; sticky W1C flags, set
  wins over clear; sample after the PCLK edge.
- **CS_HOLD**: CS stays low across a burst while enabled and TX non-empty;
  deasserts at least one SCLK half-period after the final edge; BUSY is 1 in
  ACTIVE and CS_HOLD.
- **DIV**: SCLK half-period `(DIV+1)` PCLK cycles; `DIV=0` is `PCLK/2`; change
  only while `BUSY=0`.
- **Loopback**: `CTRL.LOOPBACK=1` feeds `spi_mosi` to the RX sampler; `spi_mosi`
  still drives the pin.
- **Unsupported**: mid-burst MODE/CPOL changes. Software must change
  MODE/CPOL/LOOPBACK only while `STATUS.BUSY=0`.
- **Delivery runnable tree**: `deliver/SPI_MASTER/S6_tb/sim/` preserves the S6
  relative paths; `rtl/` and `tb/` are convenience copies. See the delivery
  README for the quickstart.

---

## 11. Signoff conclusion

All twelve hard gates are **PASS**. The independent re-runs match the recorded
evidence: smoke 70/70, full 638/638, coverage 217/217 and 102/104 + 2 waivers,
line 99.0% / toggle 92.1%, lint 0 errors / 0 warnings, synthesis 0 structural
problems, formal 24/24. The post-rerun hash audit confirms 143/143 S0-S7 hashed
outputs; all gate hashes match the current approved manifests, with G1's
recorded hash refreshed by the 2026-12-10 metadata-only correction.

The only findings are documentation/metadata, not verification failures:
GAP-DOC-01/02 (vplan evidence path names not materialized; S8 index supplies the
real paths), GAP-WAIVER-01 (waiver expiry field absent; ACCEPT is the review
point), and GAP-FORMAL-01 (FP-015 bmc is the plan fallback). They are explicitly
listed in `evidence.md#gaps` for the human reviewer.

**ACCEPT is not approved by this report.** The human must run the gate command
with the ACCEPT review report.

---

## 12. 验收结论（中文）

- **已完成**：S8 独立签核审计与交付视图。独立重跑 smoke/full/coverage/formal/lint/synth/model，
  复核 S0-S7 manifest 与 gate 哈希，建立 F-001..F-048 -> VF-001..VF-039 证据矩阵，
  生成 `deliver/SPI_MASTER/` 及 `SHA256SUMS`。
- **验收标准**：回归 0 失败、断言 0 失败、lint 0 error、综合无 latch/多驱/悬空、
  关键形式属性通过或有批准的 bounded fallback、覆盖缺口有批准豁免、`deliver/` 自包含。
- **结论**：上述硬门槛全部 PASS；ACCEPT 仍为 pending，需人工批准。
- **未覆盖/残余风险**：无 STA/板级时序收敛；形式仅证明 DIV=0/1；Icarus 因
  cocotb Python embedding 失败未运行（Verilator 为签核仿真器）；mid-burst CPOL
  为不支持用例；FP-003/FP-015/FP-019 为 bounded 证明；代码覆盖仅 line/toggle。
- **证据**：`S8_signoff/evidence.md`、`S8_signoff/tool_report.md`、
  `S8_signoff/evidence/` 下的原始日志。
- **下一步**：由 gate-reviewer 运行 `python3 -m rtlctl review SPI_MASTER ACCEPT`，
  PASS 后由人工执行 `python3 -m rtlctl gate SPI_MASTER ACCEPT --by "<human reviewer>" --review-report reviews/ACCEPT-review.md`。
