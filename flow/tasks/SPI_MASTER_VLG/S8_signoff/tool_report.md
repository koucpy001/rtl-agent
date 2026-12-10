# Tool report: SPI_MASTER_VLG S8

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S8_signoff` |
| Owner | `signoff-auditor` |
| Audit date | `2026-12-10` |
| Purpose | Record exact tool versions, commands, and results for the S8 independent re-runs |

All outputs were written under
`flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/`. No S5/S6/S7 hashed artifact
was overwritten; the post-rerun hash audit in `evidence/hash_audit_post.log`
confirms 156/156 hashed outputs.

---

## 1. Toolchain

`python3 -m rtlctl toolcheck` → `evidence/toolcheck.log`:

| Tool | Version | Path |
|---|---|---|
| Verilator | `Verilator 5.055 devel rev v5.054-573-g822dc1e5a (mod)` | `/data/opencode/tools/oss-cad-suite/bin/verilator` |
| Icarus Verilog | `Icarus Verilog version 12.0 (stable)` | `/usr/bin/iverilog` |
| Yosys | `Yosys 0.71+218 (git sha1 6291ebf7e, Release, Clang 21.1.8)` | `/data/opencode/tools/oss-cad-suite/bin/yosys` |
| SBY | `SBY v0.71-7-gb21f778` | `/data/opencode/tools/oss-cad-suite/bin/sby` |
| Python (rtlctl) | 3.12.3 | `/usr/bin/python3` |
| Python (cocotb runs) | 3.12.12 (`.venv`) | `/data/opencode/rtl-agent/.venv/bin/python3` |
| cocotb | 2.1.0 | `.venv` site-packages |
| GNU Make | 4.3 | `/usr/bin/make` |
| Git | 2.43.0 | `/usr/bin/git` |

Solver for formal: `yices` (selected by the frozen sby configs).

---

## 2. Regression

Command (run through `scripts/tb_make.sh`, which sources `scripts/env.sh`):

```bash
scripts/tb_make.sh SPI_MASTER_VLG smoke DUT=vlg \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/sim_smoke \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/artifacts
scripts/tb_make.sh SPI_MASTER_VLG full DUT=vlg \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/sim_full \
  ARTIFACTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/artifacts
```

| Target | Result | Log |
|---|---|---|
| smoke | 10 seeds × 7 tests = **70/70**, 0 fail/timeout/skip, `SMOKE: PASS` | `evidence/sim_smoke/smoke.log`, `smoke_console.log` |
| full directed | **38/38**, 0 fail/timeout/skip, `FULL DIRECTED: PASS` | `evidence/sim_full/full_directed.log` |
| full random | 120 seeds × 5 tests = **600/600**, 0 fail, `FULL SEEDS: PASS (120 seed(s))` | `evidence/sim_full/full_seeds.log` |
| full combined | **638/638**, `FULL: PASS (directed suite + seeds)` | `evidence/sim_full/full.log`, `full_console.log` |

Failure-marker scan over every S8 log: no `FAIL seed`, `FAIL=[1-9]`,
`SKIP=[1-9]`, `Traceback`, `AssertionError`, `FATAL`, or `TIMEOUT` line.

The S8 XML (`evidence/sim_full/full_directed.xml`) contains 38 unique test
cases, 0 failures, 0 errors, 0 skipped; this is the set verified by the
traceability audit.

---

## 3. Lint

```bash
python3 -m rtlctl lint SPI_MASTER_VLG
```

Log: `evidence/lint.log`.

```
status: pass (exit 0)
- Verilator: Built from 0.209 MB sources in 7 modules, into 0.105 MB in 3 C++ files
```

- 0 errors, 0 warnings.
- 4 inherited local lint regions, documented in `S5_rtl/evidence/port_diff.md`
  §6.1: `SYNCASYNCNET` (reset synchronizer), `UNUSEDSIGNAL` (`PWDATA[31:16]`),
  `UNUSEDSIGNAL` (`mode_q`), `PINCONNECTEMPTY` (`u_rx_fifo.pop_ok`).
- No global `-Wno` and no blanket waiver.

---

## 4. Synthesis

### 4.1 rtlctl synthesis

```bash
python3 -m rtlctl synth SPI_MASTER_VLG --top spi_master_top
```

Log: `evidence/synth.log`. Result: `status: pass (exit 0)`.

| Metric | Value |
|---|---|
| `CHECK` result | 0 problems |
| Design cells | 1712 |
| Flip-flops | 385 = 337 `$_DFFE_PN0P_` + 45 `$_DFF_PN0_` + 3 `$_DFF_PN1_` |
| Submodules | 5 (1 apb_regs, 1 engine, 2 fifo, 1 reset_sync) |
| Warnings | 1 unique (2 total): FIFO `mem` → registers (planned) |

### 4.2 Strict Verilog-2001 synthesis (no `-sv`)

`rtlctl synth` always passes `-sv` to `read_verilog`, so an independent strict
run was made through the pinned Yosys binary:

```bash
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal --eval='v2001: ; \
  <yosys> -p "read_verilog <five .v>; synth -top spi_master_top; check; stat"' v2001
```

Log: `evidence/synth_strict_v2001.log`. Result: `read_verilog` without `-sv`,
0 problems at every `check` pass, 1712 cells, 385 FF. One warning:
`Replacing memory \mem with list of registers` (planned flop FIFO).

### 4.3 SV baseline parity

```bash
python3 -m rtlctl synth SPI_MASTER --top spi_master_top
```

Log: `evidence/synth_sv_baseline.log`. Result: 1712 cells, 385 FF
(337+45+3), 0 problems — identical to VLG.

---

## 5. Functional and code coverage

```bash
scripts/tb_make.sh SPI_MASTER_VLG coverage DUT=vlg \
  RESULTS_DIR=/data/opencode/rtl-agent/flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence/coverage
```

Logs: `evidence/coverage/coverage/coverage.log`,
`evidence/coverage/coverage_line_toggle.txt`, `evidence/coverage_console.log`.

| Metric | Result |
|---|---|
| Directed tests in coverage run | 38/38 PASS |
| Functional bins | 217/217 |
| Cross bins | 102/104 (+2 approved CX-004 = 104/104) |
| Unknown | 0 |
| Line | 99.0% (103/104) |
| Toggle | 92.1% (1601/1738) |
| Branch / expression | 0/0 (not instrumented) |

Per-file line/toggle: `spi_apb_regs` 100.0%/88.3%, `spi_engine` 98.5%/100.0%,
`spi_fifo` 100.0%/100.0%, `spi_master_top` —/85.0%, `spi_reset_sync`
100.0%/100.0%.

The Verilator command line for the coverage build is recorded in
`evidence/profile_vlg_sources_s8_coverage.txt`: the five `.v` files, no `-sv`,
`--coverage-line --coverage-toggle`.

---

## 6. Formal

```bash
python3 -m rtlctl formal SPI_MASTER_VLG
```

Log: `evidence/formal_rerun.log`. Result: exit 0; **24/24 configs pass**.

| Config group | Configs | Result |
|---|---|---|
| FP-001 + recovery | `FP-001.sby`, `FP-001-recovery.sby` | PASS |
| FP-002 | `FP-002_div0.sby`, `FP-002_div1.sby` | PASS |
| FP-003 | `FP-003_div0.sby` (bmc 40), `FP-003_div1.sby` (bmc 72) | PASS |
| FP-004..FP-014, FP-016..FP-018 | one config each | PASS |
| FP-015 | `FP-015.sby` (bmc 24) | PASS |
| FP-012 | `FP-012_div0.sby` (24), `FP-012_div1.sby` (40) | PASS |
| FP-019 | `FP-019_div0.sby` (bmc 20), `FP-019_div1.sby` (bmc 40) | PASS |

Harness integrity:

```bash
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal -f sync.mk verify-copies
```

Log: `evidence/harness_verify_copies.log` →
`verify-copies: PASS (24 sby, 5 gen, 24 wrappers)`.

No `assume` statement exists in `S6_tb/formal/*.sv` or `*.sby`.

---

## 7. Equivalence comparator

```bash
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal compare
```

Log: `evidence/equivalence_compare.log`.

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

---

## 8. Icarus compatibility

### 8.1 Directed smoke

```bash
scripts/tb_make.sh SPI_MASTER_VLG sim SIM=icarus ICARUS_BIN_DIR=/usr/bin EXTRA_ARGS= \
  DUT=vlg SIM_BUILD=<S8>/sim_build_icarus COCOTB_RESULTS_FILE=<S8>/icarus_directed.xml \
  MODULE=test_spi_smoke COCOTB_TEST_FILTER=test_reset_values_and_apb_registers
```

Log: `evidence/icarus_smoke.log`. Result: **PASS**.

```
/usr/bin/iverilog -o .../sim.vvp -s spi_master_top -g2012 -f .../cmds.f <five .v>
/usr/bin/vvp -m .../libcocotbvpi_icarus.so .../sim.vvp
test_spi_smoke.test_reset_values_and_apb_registers PASS
** TESTS=1 PASS=1 FAIL=0 SKIP=0 **
```

Icarus runtime reports `Icarus Verilog version 12.0 (stable)`.

Caveat: cocotb's Icarus makefile forces `-g2012`; this run is a tool
compatibility check, not the strict Verilog-2001 parse evidence.

### 8.2 Strict `-g2001` compile

```bash
iverilog -g2001 -o /tmp/opencode/spi_master_top_vlg_s8.out -s spi_master_top <five .v>
```

Log: `evidence/icarus_g2001_compile.log` (empty; exit 0). Version recorded in
`evidence/iverilog_version.log` (12.0 stable).

---

## 9. Hash and traceability audit tools

| Command | Log | Result |
|---|---|---|
| `python3 -m unittest discover -s <S8> -p 'audit_hashes_test.py' -v` | `evidence/hash_audit_post.log` | 156/156 hashed files pass; 0 fail/missing; all gate/review hashes MATCH |
| `python3 -m unittest discover -s <S8> -p 'audit_traceability_test.py' -v` | `evidence/traceability_audit.log` | 48/48 F, 39/39 VF, 67/67 VS, 38/38 directed tests; 0 problems |
| `python3 -m unittest discover -s <S8> -p 'model_selftest_test.py' -v` | `evidence/model_selftest.log` | `SPI_MASTER S1 model self-test: PASS` |
| `python3 -m unittest discover -s <S8> -p 'build_delivery_test.py' -v` | `evidence/build_delivery.log` | 40 files copied and hash-verified; SHA256SUMS 41 entries; 0 problems |
| `python3 -m unittest discover -s <S8> -p 'deliver_smoke_test.py' -v` | `evidence/deliver_smoke_test.log` | delivery-tree smoke 70/70 PASS |

---

## 10. Notes and deviations

1. `rtlctl synth` hardcodes `read_verilog -sv`. The strict Verilog-2001 parse is
   covered by the separate no-`-sv` Yosys run, the Icarus `-g2001` compile, and
   the hash-verified S5 evidence.
2. `rtlctl formal` regenerates sby work directories under `S6_tb/formal/`.
   It does not rewrite `FP-*.log` or `formal_summary.log`; the post-rerun hash
   audit confirms every S6 formal output is unchanged.
3. The S8 smoke/full/coverage runs reused the per-DUT `sim_build_vlg` /
   `sim_build_cov_vlg` build caches under `S6_tb/sim/` (build directories are
   not hashed S6 outputs). The compiled source lists are recorded in
   `evidence/profile_vlg_sources_s8*.txt`.
4. The delivery smoke was run with results/build redirected to `/tmp/opencode`
   so the delivery view stays clean; the delivery `Makefile` and all source
   files are byte-identical to S6.
5. The Icarus directed run uses `-g2012` from the cocotb makefile; the strict
   `-g2001` compile is reported separately. Neither is used as must-pass
   evidence.
