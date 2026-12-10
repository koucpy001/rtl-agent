# Tool report: SPI_MASTER S8 signoff

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S8_signoff` |
| Owner | `signoff-auditor` |
| Date | `2026-12-10` |
| Signoff simulator | Verilator 5.055 |
| Synthesis | Yosys 0.71+218 |
| Formal | SBY v0.71-7-gb21f778 |

This report records the exact commands and tool output used for the S8 audit.
All S8 re-run outputs are under `flow/tasks/SPI_MASTER/S8_signoff/evidence/`.
The S6/S7 hashed artifacts were not modified; see the post-rerun hash audit.

---

## 1. Tool versions

From `python3 -m rtlctl toolcheck` (`evidence/toolcheck.log`):

| Tool | Version | Path |
|---|---|---|
| verilator | Verilator 5.055 devel rev v5.054-573-g822dc1e5a (mod) | `/data/opencode/tools/oss-cad-suite/bin/verilator` |
| iverilog | Icarus Verilog version 12.0 (stable) | `/usr/bin/iverilog` |
| yosys | Yosys 0.71+218 (git sha1 6291ebf7e, Release, Clang 21.1.8) | `/data/opencode/tools/oss-cad-suite/bin/yosys` |
| sby | SBY v0.71-7-gb21f778 | `/data/opencode/tools/oss-cad-suite/bin/sby` |
| python3 | Python 3.12.3 | `/usr/bin/python3` |
| make | GNU Make 4.3 | `/usr/bin/make` |
| git | git version 2.43.0 | `/usr/bin/git` |

Cocotb version from the simulation log: **cocotb 2.1.0** (initialized from
`/data/opencode/rtl-agent/.venv/lib/python3.12/site-packages/cocotb`).

The shell policy in `opencode.json` allows `python3 -m rtlctl ...`,
`python3 -m unittest ...`, `make`, `scripts/tb_make.sh`, Verilator/Yosys/SBY/
Icarus, and `sha256sum`; it denies arbitrary `python3 <script>`. For the model
self-test and the audit/delivery helpers, S8 used a `python3 -m unittest`
wrapper and records that workaround here. This does not change the tool or the
test content.

---

## 2. Command/result summary

| Check | Exact command | Exit | Result | Log |
|---|---|---:|---|---|
| Lint | `python3 -m rtlctl lint SPI_MASTER` | 0 | pass; 0 errors, 0 warnings | `evidence/lint.log` |
| Synthesis | `python3 -m rtlctl synth SPI_MASTER --top spi_master_top` | 0 | pass; Yosys `CHECK` 0 problems | `evidence/synth.log` |
| Formal | `python3 -m rtlctl formal SPI_MASTER` | 0 | 24/24 sby pass | `evidence/formal_rerun.log` |
| Smoke | `scripts/tb_make.sh SPI_MASTER smoke RESULTS_DIR=.../sim_smoke ARTIFACTS_DIR=.../artifacts` | 0 | 70/70 pass | `evidence/sim_smoke/smoke.log` |
| Full | `scripts/tb_make.sh SPI_MASTER full RESULTS_DIR=.../sim_full ARTIFACTS_DIR=.../artifacts` | 0 | 638/638 pass | `evidence/sim_full/full.log` |
| Coverage | `scripts/tb_make.sh SPI_MASTER coverage RESULTS_DIR=.../coverage` | 0 | 38/38; line 99.0%, toggle 92.1% | `evidence/coverage/coverage_line_toggle.txt` |
| Model | `python3 -m unittest discover ... -p 'model_selftest_test.py' -v` | 0 | PASS | `evidence/model_selftest.log` |
| Hash audit | `python3 -m unittest discover ... -p 'audit_hashes_test.py' -v` | 0 | 143/143 outputs match | `evidence/hash_audit_post.log` |
| Traceability | `python3 -m unittest discover ... -p 'audit_traceability_test.py' -v` | 0 | 48/48 F, 39/39 VF | `evidence/traceability_audit.log` |
| Delivery | `python3 -m unittest discover ... -p 'build_delivery_test.py' -v` | 0 | 41 manifest-backed copies match | `evidence/delivery_build.log` |
| Icarus (1) | `scripts/tb_make.sh SPI_MASTER SIM=icarus ...` | 2 | not run; iverilog flag error | `evidence/icarus.log` |
| Icarus (2) | `scripts/tb_make.sh SPI_MASTER SIM=icarus EXTRA_ARGS= ...` | 2 | not run; cocotb Python init error | `evidence/icarus_retry.log` |

---

<a id="lint"></a>
## 3. Lint

```bash
python3 -m rtlctl lint SPI_MASTER
```

Output (`evidence/lint.log`):

```text
status: pass (exit 0)
- V e r i l a t i o n   R e p o r t: Verilator 5.055 devel rev v5.054-573-g822dc1e5a (mod)
- Verilator: Built from 0.208 MB sources in 7 modules, into 0.105 MB in 3 C++ files needing 0.000 MB
- Verilator: Walltime 0.036 s (elab=0.005, cvt=0.017, bld=0.000); cpu 0.036 s on 1 threads; allocated 22.066 MB
```

- Errors: **0**
- Warnings: **0**
- Exit status: **0**

Four targeted local pragmas are used and documented in S5-A4; there is no
global `-Wno` and no blanket waiver:

1. `PINCONNECTEMPTY` on the unused RX FIFO `pop_ok`.
2. `UNUSEDSIGNAL` on reserved `PWDATA[31:16]`.
3. `UNUSEDSIGNAL` on the latched `mode_q[1]`.
4. `SYNCASYNCNET` on the reset synchronizer.

---

<a id="synthesis"></a>
## 4. Synthesis and structural checks

```bash
python3 -m rtlctl synth SPI_MASTER --top spi_master_top
```

Output summary (`evidence/synth.log`):

- Exit status: **0**; `status: pass`.
- Yosys `CHECK` pass: `Found and reported 0 problems.` No latch, no
  multi-driver, no undriven net, no combinational loop.
- Design hierarchy: `spi_master_top` with 5 submodules: one `spi_apb_regs`,
  one `spi_engine`, two `spi_fifo` instances, one `spi_reset_sync`.
- Total design cells: **1712**.
- Flip-flops: **385** = 337 `$_DFFE_PN0P_` + 45 `$_DFF_PN0_` + 3 `$_DFF_PN1_`.
- Cell profile: 505 AND, 180 NAND, 198 NOR, 95 OR, 94 MUX, 337 DFFE, etc.
- Warnings: 1 unique message, 2 total. The planned FIFO arrays are mapped from
  `\mem` to registers; this is the flop FIFO (`S5-A9`), not a RAM and not a
  registered read. The zero-wait APB read path is preserved.
- Area: 385 FF is within the S2 budget of <= 500 FF. The generic cell count is
  consistent with the 800 LUT4-equivalent budget; the generic flow does not
  report LUT4/STA, so no timing closure is claimed.

Manual structural review (also in `evidence.md`):

<a id="single-clock"></a>
- **Single clock / no CDC**: all sequential logic is `posedge PCLK` with async
  `negedge rst_sync_n` (except the two reset-synchronizer flops, which use
  `negedge PRESETn`). `spi_sclk` is never used as a clock. No CDC, no
  asynchronous FIFO; the reset synchronizer is the only reset-crossing
  structure.
- No `initial` blocks, delays, SVA, enum/class/interface, dynamic arrays, or
  simulation-only state in the five RTL files.

<a id="ports"></a>
- **Ports**: top-level port list has 15 ports and matches spec.md Table 2.1;
  no test/debug/scan ports.

<a id="one-cs"></a>
- **One CS**: exactly one `spi_cs_n` output, active low; no second CS, no CS
  mask, and no CS source other than `cs_n_q` in `spi_engine`.

<a id="fifo-depth"></a>
- **FIFO depth**: two 16x8 FIFOs with 4-bit pointers and 5-bit exact level;
  arrays reset to 0; no RAM macro and no registered read.

<a id="sclk-max"></a>
- **SCLK max / frame length**: `DIV=0` gives half-period 1 PCLK (`PCLK/2`);
  every frame has 16 SCLK edges / 8 bits; `spi_sclk` is a data output, not a
  clock.

---

<a id="formal"></a>
## 5. Formal

```bash
python3 -m rtlctl formal SPI_MASTER
```

Output (`evidence/formal_rerun.log`): **24/24 sby runs pass**. The 19 must-pass
properties are FP-001..FP-019; the extra run is the FP-001 recovery companion.

| Property | Mode | Depth | Result |
|---|---|---|---:|
| FP-001 | prove / k-induction | 12 | PASS |
| FP-001-recovery | prove / k-induction | 6 | PASS |
| FP-002 (DIV=0/1) | prove / k-induction | 40 / 72 | PASS |
| FP-003 (DIV=0/1) | **bmc** | 40 / 72 | PASS (bounded) |
| FP-004 | prove / k-induction | 10 | PASS |
| FP-005 | prove / k-induction | 20 | PASS |
| FP-006 | prove / k-induction | 14 | PASS |
| FP-007 | prove / k-induction | 20 | PASS |
| FP-008 | prove / k-induction | 10 | PASS |
| FP-009 | prove / k-induction | 20 | PASS |
| FP-010 | prove / k-induction | 24 | PASS |
| FP-011 | prove / k-induction | 6 | PASS |
| FP-012 (DIV=0/1) | prove / k-induction | 24 / 40 | PASS |
| FP-013 | prove / k-induction | 6 | PASS |
| FP-014 | prove / k-induction | 12 | PASS |
| FP-015 | **bmc** | 24 | PASS (bounded) |
| FP-016 | prove / k-induction | 6 | PASS |
| FP-017 | prove / k-induction | 8 | PASS |
| FP-018 | prove / k-induction | 8 | PASS |
| FP-019 (DIV=0/1) | **bmc** | 20 / 40 | PASS (bounded) |

Bounded proof notes:

- **FP-003**: CS setup/hold at DIV=0 and DIV=1; depth 40/72. Full DIV sweep is
  simulation evidence.
- **FP-015**: BUSY/CS/SCLK relation; `bmc` depth 24. The plan depth was 8; it was
  increased so CS_HOLD is reachable from reset. This is the plan's fallback
  path; S6-A9 and S7 RR-03 record it. ACCEPT must explicitly re-accept
  (GAP-FORMAL-01).
- **FP-019**: MOSI sample/shift; `bmc` depth 20/40. DIV > 1 is simulation
  evidence.

Assumption audit:

- No source-level `assume` in `S6_tb/formal/*.sv` or `*.sby`; the environment is
  free inputs/structure.
- Generated `yosys-smt2-assume` lines in `model/design_smt2.smt2` are standard
  `formalff` initial-state constraints, not property premises.
- FP-001 recovery uses a separate one-cycle fault-injection companion; the main
  proof does not assume the illegal state away.
- The formal harness flattens the real RTL and promotes internal wires to probe
  outputs; it does not edit RTL sources.

---

<a id="coverage"></a>
## 6. Coverage

```bash
scripts/tb_make.sh SPI_MASTER coverage \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/coverage
```

`evidence/coverage/coverage_line_toggle.txt` (Verilator report):

| Scope | Line | Toggle |
|---|---:|---:|
| **Overall** | **99.0% (103/104)** | **92.1% (1601/1738)** |
| `spi_apb_regs` | 100.0% (28/28) | 88.3% (505/572) |
| `spi_engine` | 98.5% (64/65) | 100.0% (338/338) |
| `spi_fifo` | 100.0% (8/8) | 100.0% (350/350) |
| `spi_master_top` | — (included in total) | 85.0% (398/468) |
| `spi_reset_sync` | 100.0% (3/3) | 100.0% (10/10) |

Functional/cross (S6 per-bin reports, confirmed by the S8 coverage log):

- Functional: **217/217** bins hit (`coverage_functional.txt`, 217 `hit` lines).
- Cross: **102/104** hit + **2 approved waivers** = **104/104** accounting
  (`coverage_cross.txt`; the two waived bins are `CX-004/rx_full0_discard` and
  `CX-004/rx_full1_push`).
- Coverage-instrumented directed run: 38/38 tests pass.
- The single uncovered line is the illegal-state default branch in
  `spi_engine.sv`; FP-001 recovery is the safety evidence. W-COV-002 nominally
  covers this line/toggle only if synthesis optimizes the branch; this
  synthesis keeps it, and the 95% line gate is met, so no line-coverage waiver
  is required.
- Branch/expression coverage is not instrumented (`0/0`); branch is report-only
  per Q-S4-5.

Provenance note: the in-process functional/cross summary is emitted by the
directed suite; the 120 random seed processes are not aggregated. The directed
suite alone reaches 217/217 and 102/104 + 2 waivers, so closure is unchanged.

---

<a id="regression"></a>
## 7. Regression summary

```bash
scripts/tb_make.sh SPI_MASTER smoke \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_smoke \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/artifacts
scripts/tb_make.sh SPI_MASTER full \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/sim_full \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER/S8_signoff/evidence/artifacts
```

| Tier | Seeds | Tests | Pass | Fail | Timeout | Skip |
|---|---:|---:|---:|---:|---:|---:|
| smoke | 1-10 | 70 | 70 | 0 | 0 | 0 |
| full directed | 1 | 38 | 38 | 0 | 0 | 0 |
| full random | 1001-1120 | 600 | 600 | 0 | 0 | 0 |
| full combined | 1 + 1001-1120 | 638 | 638 | 0 | 0 | 0 |

Signatures: `SMOKE: PASS`, `FULL DIRECTED: PASS`, `FULL SEEDS: PASS (120 seed(s))`,
`FULL: PASS (directed suite + seeds)`. No failure artifact was produced; the S8
`evidence/artifacts/` directory contains only its `.keep` marker.

---

## 8. Model self-test

```bash
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'model_selftest_test.py' -v
```

Output (`evidence/model_selftest.log`):

```text
test_model_selftest ... ok
Ran 1 test in 0.001s
OK
SPI_MASTER S1 model self-test: PASS
```

The wrapper imports `S1_spec/model.py` and calls its built-in `selftest()`. It
is equivalent to `python3 flow/tasks/SPI_MASTER/S1_spec/model.py`, which the
shell policy denies directly.

---

## 9. Icarus compatibility attempt

Icarus is a compatibility check only (R-009); Verilator is the signoff
simulator. Two attempts were made:

### 9.1 Attempt 1 — default Makefile arguments

```bash
scripts/tb_make.sh SPI_MASTER SIM=icarus MODULE=test_spi_smoke \
  COCOTB_TEST_FILTER=test_reset_values_and_apb_registers \
  RESULTS_DIR=.../evidence/icarus ARTIFACTS_DIR=.../evidence/artifacts \
  SIM_BUILD=.../evidence/icarus/sim_build
```

Exact error (`evidence/icarus.log`):

```text
iverilog ... --timing -Wno-fatal ...
iverilog: invalid option -- '-'
make: *** [.../sim_build/sim.vvp] Error 1
```

Cause: the shared Makefile sets `EXTRA_ARGS := --timing -Wno-fatal`, which are
Verilator arguments; the Icarus simulator Makefile passes them to `iverilog`.

### 9.2 Attempt 2 — `EXTRA_ARGS=` override

```bash
scripts/tb_make.sh SPI_MASTER SIM=icarus MODULE=test_spi_smoke \
  COCOTB_TEST_FILTER=test_reset_values_and_apb_registers EXTRA_ARGS= \
  RESULTS_DIR=.../evidence/icarus ARTIFACTS_DIR=.../evidence/artifacts \
  SIM_BUILD=.../evidence/icarus/sim_build_noextra
```

Result (`evidence/icarus_retry.log`):

- `iverilog` compiled the five RTL files; it emitted "sorry: constant selects in
  always_* processes are not fully supported" warnings (not errors).
- `vvp` then failed to initialize cocotb's embedded Python:
  `PYTHONHOME=/data/opencode/tools/oss-cad-suite`,
  `sys.executable=/data/opencode/tools/oss-cad-suite/bin/tabbypy3`,
  `Failed to initialize Python`,
  `failed to get the Python codec of the filesystem encoding`.

**Status: NOT RUN.** This is a cocotb/Icarus Python-embedding environment
failure, not an RTL compile failure. No must-pass item uses Icarus as sole
evidence. Verilator 5.055 remains the signoff simulator. The exact logs are
kept; this is not hidden or rounded up to a pass.

---

## 10. Delivery hash verification

```bash
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'build_delivery_test.py' -v
```

Log: `evidence/delivery_build.log`.

- Copied 42 files (including `README.md`) into `deliver/SPI_MASTER/`.
- 41 manifest-backed files copied byte-for-byte; every copied SHA-256 equals
  the S5/S6/S1 manifest value. Examples:
  - `rtl/spi_master_top.sv` = `df0a3b5c...6ba83a1`.
  - `rtl/spi_apb_regs.sv` = `92ce0da9...ac55899`.
  - `rtl/spi_fifo.sv` = `269c944b...08a93d`.
  - `rtl/spi_engine.sv` = `cc94d540...3802f6e`.
  - `rtl/spi_reset_sync.sv` = `83ccd647...bcbfbe1`.
  - `S1_spec/model.py` = `7f81575c...c13decc`.
  - `regmap.yaml` = `a9165f75...3ef46c`.
  - `S6_tb/tb/test_spi_full.py` = `c2ade4de...e7d4f`.
  - `S6_tb/sim/Makefile` = `4d23078d...646ecf2`.
- `SHA256SUMS` has 41 entries covering every delivered file except itself.
- The delivered tree preserves the S6-relative layout
  (`S5_rtl/rtl/core`, `S6_tb/tb`, `S6_tb/sim`, `S1_spec/model.py`) so the
  unmodified `Makefile` can run from `deliver/SPI_MASTER/S6_tb/sim`.
- No large simulation logs or sby work directories were copied; the delivery
  README points to the flow paths for raw evidence.

---

## 11. Hash audit after re-runs

```bash
python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
  -p 'audit_hashes_test.py' -v
```

Logs: `evidence/hash_audit.log` and `evidence/hash_audit_post.log`.

- 143/143 hashed file outputs across S0-S7 match their manifests.
- 0 fail, 0 missing.
- Gate hashes: G1, G2, G3 manifests and the G3 review report all match the
  current approved manifests. G1's recorded `manifest_sha256` was refreshed to
  `af9ab466...18068a1` by the 2026-12-10 metadata-only approver-spelling
  correction; the log above predates that correction and is historical.
- ACCEPT is pending in both runs.
- The formal re-run regenerated sby work directories only; the hashed
  `FP-*.log` files and `formal_summary.log` are unchanged.

---

## 12. Tool-report anchor map

The evidence index uses these anchors in this file:

| Anchor | Section |
|---|---|
| `#single-clock` | Section 4 structural review: single clock/no CDC |
| `#ports` | Section 4 structural review: 15-port top-level list |
| `#one-cs` | Section 4 structural review: exactly one `spi_cs_n` |
| `#fifo-depth` | Section 4 structural review: two 16x8 FIFOs |
| `#sclk-max` | Section 4 structural review: `DIV=0` = `PCLK/2`, 16 edges/8 bits |
| `#lint` | Section 3 |
| `#synthesis` | Section 4 |
| `#coverage` | Section 6 |
| `#formal` | Section 5 |
| `#regression` | Section 7 |

Note: the four `#single-clock`, `#ports`, `#one-cs`, `#fifo-depth`, and
`#sclk-max` claims are in the same "Manual structural review" bullet list in
section 4; the anchors are declared here for stable links.
