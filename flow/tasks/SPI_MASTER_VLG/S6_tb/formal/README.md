# SPI_MASTER / SPI_MASTER_VLG formal harness (S6 Phase 3)

## Status

This directory is the `SPI_MASTER_VLG` S6 formal harness. It is a copy of the
frozen `SPI_MASTER` S6 harness; only the DUT source list was adapted from the
SystemVerilog `.sv` files to the Verilog-2001 `.v` files: each `.sby` `[files]`
entry now names `../../S5_rtl/rtl/core/spi_*.v`, and `gen_*.ys` reads the DUT
with `read -formal` (no `-sv`). The property wrappers, environment wrappers,
assertions, assumptions, modes, and depths are unchanged. All 24 wrapper files
are byte-identical to their `SPI_MASTER` sources, all 24 `.sby` files differ
only in the DUT file extension, and all 5 `gen_*.ys` files differ only in the
DUT read line.

- Command: `python3 -m rtlctl formal SPI_MASTER_VLG` (runs every `*.sby` in this
  directory).
- Result: **24/24 sby runs pass**, covering all 19 formal properties from
  `S4_vplan/formal.yaml` plus the FP-001 illegal-state recovery companion.
- Toolchain: Yosys `0.71+218` (git `6291ebf7e`), SBY `v0.71-7-gb21f778`,
  solver `yices`.
- Per-run logs: `FP-*.log`; machine-readable summary: `formal_summary.log`.
- VLG probe verification: every `rename -output` target in `gen_*.ys` resolves
  on the Verilog RTL, and `gen_engine_recovery.ys` still targets
  `$procdff$248`, which is the `state` flip-flop created by the state process
  at `spi_engine.v:165`. No probe name, property, or depth was changed.
- No RTL, spec, microarchitecture, vplan, or `coverage.yaml` files were
  modified by this harness. No `assume` statement was added.

`make run-logs` reruns every `.sby` in sorted order and captures the sby
console as `<config>.log`; `make collect-logs` then regenerates
`formal_summary.log` from those logs.

## Harness structure

Yosys 0.71's native frontend does not accept concurrent SVA
(`assert property @(posedge ...)`); the harness therefore uses immediate
`assert`/`cover` statements with explicit previous-cycle registers. Each
property wrapper is a normal SystemVerilog module.

The internal control signals named by the formal plan (`state`, `div_cnt`,
`half_edge`, `mode_q`, `int_status_q`, ...) are not module ports. The
`gen_*.ys` scripts read the **real RTL**, run `proc` and `flatten`, promote the
required internal wires to outputs with `rename -output`, and write a JSON
netlist. The property wrapper then instantiates that probe-instrumented DUT.
This is a Yosys elaboration of the real RTL, not a handwritten copy; the
generation runs inside every `.sby`, so the netlist always matches the current
RTL hashes.

| File | Role |
|---|---|
| `gen_engine.ys` | Flatten/probe `spi_engine` (FSM, divider, shift registers) |
| `gen_engine_recovery.ys` | Engine with the state FF D input routed through a one-cycle fault-injection input |
| `gen_fifo.ys` | Probe `spi_fifo` pointer registers |
| `gen_apb.ys` | Probe interrupt, threshold, and side-effect strobes in `spi_apb_regs` |
| `gen_top.ys` | Flatten/probe the full `spi_master_top` |
| `formal_engine_env.sv` | Structural port wrapper for the engine DUT |
| `formal_fifo_env.sv` | Structural port wrapper for the FIFO DUT |
| `formal_apb_env.sv` | Structural port wrapper for the APB register DUT |
| `formal_top_env.sv` | Structural port wrapper for the full top |
| `fp_XXX.sv` | Property wrappers with immediate assertions and covers |
| `FP-XXX*.sby` | Proof configuration, depth, engine, script, file list |
| `Makefile` | Per-property development targets, `collect-logs`, `clean-scratch` |

Reset for the module-level proofs is a harness reset counter that releases
`rst_sync_n` after two cycles; `FP-010`/`FP-017` use the real two-flop reset
synchronizer with a driven or free `PRESETn`.

No `assume` statements are used. The plan's environment (APB traffic, free
`spi_miso`, FIFO occupancy, event strobes) is modeled by free inputs and by the
real APB/FIFO/engine structure. The top-level `FP-010`/`FP-017` harnesses drive
the real APB port; the module-level `FP-008`/`FP-009`/`FP-011`/`FP-013`/`FP-016`
proofs use free APB inputs, which is a superset of legal APB3 traffic.

## Property results

| Property | Mode | Depth | Result |
|---|---|---:|---|
| FP-001 state legality | prove, k-induction | 12 | PASS |
| FP-001 recovery companion | prove, k-induction | 6 | PASS |
| FP-002 16 edges, DIV=0/1 | prove, k-induction | 40 / 72 | PASS |
| FP-003 CS setup/hold, DIV=0/1 | bmc | 40 / 72 | PASS (bounded) |
| FP-004 CS invariant | prove, k-induction | 10 | PASS |
| FP-005 FIFO push/pop qualification | prove, k-induction | 20 | PASS |
| FP-006 FIFO level invariant | prove, k-induction | 14 | PASS |
| FP-007 event set equations | prove, k-induction | 20 | PASS |
| FP-008 W1C set priority | prove, k-induction | 10 | PASS |
| FP-009 threshold flags | prove, k-induction | 20 | PASS |
| FP-010 reset abort | prove, k-induction | 24 | PASS |
| FP-011 APB zero wait | prove, k-induction | 6 | PASS |
| FP-012 config stability, DIV=0/1 | prove, k-induction | 24 / 40 | PASS |
| FP-013 IRQ equation | prove, k-induction | 6 | PASS |
| FP-014 no start when disabled/empty | prove, k-induction | 12 | PASS |
| FP-015 BUSY/CS/SCLK relation | bmc | 24 | PASS (bounded) |
| FP-016 invalid APB side effects | prove, k-induction | 6 | PASS |
| FP-017 reset values | prove, k-induction | 8 | PASS |
| FP-018 FIFO pointer exclusivity | prove, k-induction | 8 | PASS |
| FP-019 MOSI sample/shift rules, DIV=0/1 | bmc | 20 / 40 | PASS (bounded) |

## Deviations and harness corrections

These are recorded as formal-harness decisions, not RTL waivers.

1. **SVA subset.** Immediate assertions are used instead of `assert property`
   because the installed Yosys native frontend rejects concurrent SVA. Each
   property still asserts the same relation, with explicit previous-cycle
   registers replacing `$past`.
2. **Bounded proofs.** `FP-003`, `FP-015`, and `FP-019` use `mode bmc`.
   The unbounded induction step is not inductive without the full edge-history
   invariant; the bounded depths cover at least one complete frame
   (DIV=0) and the relevant DIV=1 edge sequence. `FP-015` depth is 24 rather
   than the planned 8 so the CS_HOLD cover is reachable from reset.
   `FP-010` depth is 24 rather than 10 so reset during CS_HOLD is reachable.
   `FP-017` depth is 8 rather than 4 so the synchronizer release event is
   reachable. `FP-019_div1` uses depth 40 to cover a complete DIV=1 frame.
3. **FP-005 read-data sub-property.** `spi_fifo.rdata` is a combinational read
   of `mem[rd_ptr]`; after an earlier valid pop (or a concurrent push into the
   same empty entry) `rdata` legitimately differs from its previous-cycle
   value. The harness proves the meaningful underflow invariants instead:
   `pop && empty -> !pop_ok` and the next-cycle `rd_ptr` stability. The
   FIFO state is not consumed.
4. **FP-007 level.** The event equations are proven at the APB level with free
   `frame_complete`, `rx_push_ok`, `tx_push_ok` inputs, so both event and
   no-event sides are reachable. The top-level `rx_push = frame_complete` is a
   direct continuous assignment; the RX-full discard event itself is covered
   by directed/random VS-058/VS-059 in the S6 simulation suite.
5. **FP-010 reset event.** The `|=>` assertion is triggered by the
   reset-assertion event (`$past(rst_sync_n) && !rst_sync_n`). The reset
   synchronizer holds `rst_sync_n` low for the following cycle(s), so the
   consequent is checked while reset is still active. The same-cycle `while
   !rst_sync_n` no-completion assertions are checked on every low cycle.
6. **FP-019 boundary drive.** When a continuing frame boundary coincides with
   the old frame's last CPHA=1 sample edge and the newly latched CPHA is 0, the
   RTL drives the next frame's first bit at that boundary. The sample-stability
   check excludes that drive cycle; the sampled value is still the old
   `mosi_q`. This is the FP-012 boundary-configuration behavior.
7. **FP-014 / S6-Q1.** The IDLE-start antecedent uses `enable_eff` (the
   G2-R1 APB-priority effective enable), and the harness explicitly asserts
   `start == (state == IDLE && enable_eff && !tx_empty)`. This resolves
   S6-Q1 in favor of the RTL start condition.
8. **Recovery cell name.** `gen_engine_recovery.ys` reconnects the state
   flip-flop D input by the Yosys `proc` cell name `$procdff$248`. That name is
   stable for the locked Yosys 0.71 toolchain and RTL hash in this manifest; the
   Verilog-2001 source creates the same cell name for the `state` process
   (`spi_engine.v:165`). If the toolchain or the state process order changes,
   regenerate the probe script and rerun `FP-001-recovery.sby`.

## Reproduction

```bash
# Full formal suite (all .sby, sorted)
python3 -m rtlctl formal SPI_MASTER_VLG

# Run every config and capture per-config logs, then build the summary
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal run-logs
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal collect-logs

# Development: one property or group
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal fp-001
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal fp-002
make -C flow/tasks/SPI_MASTER_VLG/S6_tb/formal fp-019
```

`FP-*` work directories contain the sby work products (model, SMT2, traces).
They are regenerated on every run; the durable evidence is the `FP-*.log`
files and `formal_summary.log`. `make clean-scratch` removes only development
probe files.
