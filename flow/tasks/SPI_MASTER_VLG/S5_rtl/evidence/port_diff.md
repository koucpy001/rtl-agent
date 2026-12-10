# S5 port diff: SPI_MASTER SystemVerilog -> SPI_MASTER_VLG Verilog-2001

| Field | Value |
|---|---|
| Task | `SPI_MASTER_VLG` |
| Stage | `S5_rtl` |
| Owner | `rtl-designer` |
| Source baseline | `flow/tasks/SPI_MASTER/S5_rtl/rtl/core/*.sv` (SPI_MASTER ACCEPT) |
| Destination | `flow/tasks/SPI_MASTER_VLG/S5_rtl/rtl/core/*.v` |
| Change class | Mechanical language port: Verilog-2001 (IEEE 1364-2001) |
| Behavior change | None intended; functional equivalence is deferred to S6 `DUT=sv|vlg` |

## 1. Source and destination files

| Module | SV source | SV sha256 | Verilog port | VLG sha256 |
|---|---|---|---|---|
| `spi_reset_sync` | `spi_reset_sync.sv` | `83ccd6472853551edca2da7f3d1f981b2da2119ffbb492dab0b91e7b9bcbfbe1` | `spi_reset_sync.v` | `e65111ff949979df77cbf05ad5efbb6b7d4c1f38cc439246fd8e1e107acd630c` |
| `spi_fifo` | `spi_fifo.sv` | `269c944baccb664cf3c6d252c7a9663a7b7470e4677a40675949911fdc08a93d` | `spi_fifo.v` | `2b94e6044101b6545c6f0f5d72241fa537de3fc28145770e2df962c4696ac155` |
| `spi_apb_regs` | `spi_apb_regs.sv` | `92ce0da991ed811b83ad292de73a3848541953ea52fc04c10fd9330a9ac55899` | `spi_apb_regs.v` | `b9cc40b59b618124fd1f31ee9ba07b56376c4668c0f32078e129b78f30e15514` |
| `spi_engine` | `spi_engine.sv` | `cc94d540d432a57ff3617ac2bbaa2003d1b72cf28799ccf3aaeef3c323802f6e` | `spi_engine.v` | `a6d74411f9e95837ba730a2efba471de7a9ca1f5105c991ebaa66e84235c8f69` |
| `spi_master_top` | `spi_master_top.sv` | `df0a3b5c77b92f1f91314faf6927245b203f5018e476b697f6307f6dc6ba83a1` | `spi_master_top.v` | `ffce312ba6cdab8f4be4dad199ac4b5c03d70b17553d7597349a3304e8bc4a1b` |

The five module names, file basenames, and instantiation hierarchy are unchanged.
No new module, port, parameter, package, or interface was added.

## 2. Parameter parity

The automated check in `evidence/port_parity.log` parses the ANSI parameter
list and port list of every SV/V pair and compares parameter name/default and
port direction/width/name/order. It reports `result: PASS` for 86 ports.

| Module | Parameters (SV = VLG) | Result |
|---|---|---|
| `spi_reset_sync` | `STAGES=2` | PASS |
| `spi_fifo` | `DW=8`, `DEPTH=16`, `PTR_W=4`, `LEVEL_W=5` | PASS |
| `spi_apb_regs` | `ADDR_W=12`, `DATA_W=32`, `LEVEL_W=5` | PASS |
| `spi_engine` | `DIV_W=16`, `DATA_W=8` | PASS |
| `spi_master_top` | none | PASS |

Verilog-2001 untyped parameters are 32-bit signed integer constants. Every
parameter here is used only as a positive constant in a width, part-select,
replication, or comparison; no signed arithmetic depends on a parameter.
`STAGES` remains fixed at 2, so `sync_q[STAGES-2:0]` is `sync_q[0:0]`.

## 3. Port parity

All 86 ports match in direction, width, name, and order. The full per-module
port dump is in `evidence/port_parity.log`. Summary:

| Module | Ports | Direction/width/order parity |
|---|---:|---|
| `spi_reset_sync` | 3 | PASS |
| `spi_fifo` | 12 | PASS |
| `spi_apb_regs` | 36 | PASS |
| `spi_engine` | 20 | PASS |
| `spi_master_top` | 15 | PASS |

Top-level ports are exactly the G1 Table 2.1 list, in order:
`PCLK`, `PRESETn`, `PADDR[11:0]`, `PSEL`, `PENABLE`, `PWRITE`,
`PWDATA[31:0]`, `PRDATA[31:0]`, `PREADY`, `PSLVERR`, `spi_sclk`,
`spi_cs_n`, `spi_mosi`, `spi_miso`, `spi_irq`.
There is no test, debug, scan, or additional SPI pin.

The only port-level syntax change is the SV `logic` type keyword:
ports driven by `assign` are `output wire`, and ports driven procedurally are
`output reg`. Direction, width, and name are unchanged.

## 4. SV -> Verilog-2001 construct mapping

| SV construct in the frozen source | Verilog-2001 port | Files |
|---|---|---|
| `parameter int unsigned STAGES = 2` | `parameter STAGES = 2` | `spi_reset_sync` |
| `parameter int DW = 8` (and similar) | `parameter DW = 8` (and similar) | `spi_fifo`, `spi_apb_regs`, `spi_engine` |
| `logic` net driven by `assign` | `wire` | all |
| `logic` state / procedural target | `reg` | all |
| `output logic` driven by `assign` | `output wire` | all |
| `output logic` driven in `always` | `output reg` | `spi_apb_regs`, `spi_engine` |
| `always_ff @(posedge PCLK or negedge rst) ...` | `always @(posedge PCLK or negedge rst) ...` | all sequential blocks |
| `always_comb begin ... end` | `always @* begin ... end` | `spi_apb_regs`, `spi_engine` |
| `localparam logic [N:0] NAME = ...` | `localparam [N:0] NAME = ...` | `spi_fifo`, `spi_apb_regs`, `spi_engine` |
| Packed `logic [N:0]` declaration | `wire`/`reg [N:0]` declaration | all |
| Unpacked memory `logic [7:0] mem [0:15]` | `reg [7:0] mem [0:15]` | `spi_fifo` |
| ANSI-style module header | ANSI-style module header (2001 feature) | all |

No `typedef`, `enum`, `struct`, `union`, `package`, `interface`, `class`,
`unique`, `priority`, `$clog2`, `$bits`, or `$size` exists in the SV source or
the Verilog port. No `initial`, delay, force/release, `wait`, or SVA is used.
The four local `/* verilator lint_off ... */` regions are inherited comments
with their original reasons; there is no global `-Wno` and no blanket waiver.

The pre-existing S5 naming note is unchanged: the frame-boundary term that
`fsm.md` calls `continue` is named `continue_run` in both the SV and Verilog
sources, because `continue` is a SystemVerilog keyword.

## 5. Preserved behavior contract

The port preserves, without redesign:

- **Interfaces and hierarchy:** same five modules, same ports, same parameter
  names/defaults, same top-level pin order.
- **Reset:** `PRESETn` asynchronous assertion / synchronous deassertion through
  the two-flop `spi_reset_sync`; every other flop uses `negedge rst_sync_n`;
  the same reset values, including FIFO array reset to 0 (G2-R4).
- **FSM:** `ST_IDLE=2'b00`, `ST_ACTIVE=2'b01`, `ST_CS_HOLD=2'b10`; illegal
  `2'b11` maps to `ST_IDLE` through the `case` default; transitions and
  `cs_n_q <= (state_next == ST_IDLE)` are unchanged.
- **Same-cycle priorities:** APB `CTRL`/`CLK_DIV` effective values at a frame
  boundary (G2-R1); pre-cycle `tx_empty` / `rx_full` / FIFO level qualification
  (G2-R5); W1C set priority; threshold-history rebase (G2-R6/R8).
- **FIFO:** circular 16 x 8, 4-bit pointers, 5-bit exact level, combinational
  `mem[rd_ptr]` read, no bypass, no flush, reset-to-zero data arrays.
- **Register map:** all offsets, fields, reset values, read/write side effects,
  reserved-bit behavior, and the split RX/register `PRDATA` mux.
- **SPI timing:** `div_cnt` load/tick/reload rules, 16 SCLK edges per frame,
  `CS_HOLD` one half-period, CPHA=0 first-bit drive at frame start, CPHA=1
  first-bit drive at edge 0, `spi_sclk` idle mux to live `cfg_mode[1]`.
- **Internal probe names:** `rst_sync_n`, `tx_level`, `rx_level`, `tx_pop`,
  `frame_complete`, `busy`, `spi_irq`; `state`, `half_edge`, `div_cnt`,
  `div_q`, `tx_shift`, `rx_shift`, `mode_q`, `loopback_q`, `sclk_q`, `mosi_q`,
  `cs_n_q`, `half_tick`, `is_sample`, `is_shift`, `rx_byte_next`; `wr_ptr`,
  `rd_ptr`, `level_q`, `push_ok`, `pop_ok`, `mem`; `word_addr`, `apb_access`,
  `apb_read`, `apb_write`, `int_status_q`, `int_en_q`, `tx_thresh_q`,
  `rx_thresh_q`, `tx_low_prev_q`, `rx_high_prev_q`.

## 6. Static evidence and FF/cell comparison

Tool versions (see the logs):

- Verilator 5.055 devel, `v5.054-573-g822dc1e5a (mod)`
- Yosys 0.71+218 (git sha1 6291ebf7e)
- Icarus Verilog 14.0 (devel), `s20260301-1436-gec8436c17-dirty`

### 6.1 Verilator lint

`verilator --lint-only -Wall -Wno-fatal --top-module spi_master_top` with the
five `.v` files: exit 0, 0 errors, 0 unsuppressed warnings (`evidence/lint.log`).
Four local, commented lint regions are inherited from the SV source:

| Waiver | Location | Reason |
|---|---|---|
| `SYNCASYNCNET` | `spi_reset_sync.v` `sync_q` | Intentional async-assert / sync-deassert reset synchronizer (G2-R3). |
| `UNUSEDSIGNAL` | `spi_apb_regs.v` `PWDATA[31:16]` | Reserved APB write bits ignored by the register map (F-007). |
| `UNUSEDSIGNAL` | `spi_engine.v` `mode_q` | Latched CPOL is retained for FP-015; `spi_sclk` uses `sclk_q` per coding plan 5.4. |
| `PINCONNECTEMPTY` | `spi_master_top.v` `u_rx_fifo.pop_ok` | RX pop qualification is internal; the APB read mux uses `rx_empty` (coding plan 5.5). |

### 6.2 Yosys synthesis

`read_verilog` (no `-sv`) on the five `.v` files, then
`synth -top spi_master_top; check; stat`: exit 0.
`check` reports **0 problems** at all three check points (0 latch,
0 multi-driver, 0 undriven, no combinational loop).

| Metric | SPI_MASTER SV baseline | SPI_MASTER_VLG Verilog | Delta |
|---|---:|---:|---:|
| Flip-flops | 385 | 385 | 0 |
| `$_DFFE_PN0P_` | 337 | 337 | 0 |
| `$_DFF_PN0_` | 45 | 45 | 0 |
| `$_DFF_PN1_` | 3 | 3 | 0 |
| Total generic cells | 1712 | 1712 | 0 |
| `AND` / `NAND` / `NOR` / `OR` | 505 / 180 / 198 / 95 | 505 / 180 / 198 / 95 | 0 |
| `MUX` | 94 | 94 | 0 |
| `ANDNOT` / `ORNOT` / `NOT` | 110 / 62 / 42 | 110 / 62 / 42 | 0 |
| `XNOR` / `XOR` | 29 / 12 | 29 / 12 | 0 |

Yosys emits the expected warning "Replacing memory `\mem` with list of
registers" for both 16x8 FIFO arrays; this is the planned flop FIFO, not a RAM
and not a registered read. It is the same warning class as the SV baseline.

### 6.3 Icarus Verilog 2001 compile

`iverilog -g2001 -o /tmp/opencode/spi_master_top_vlg.out -s spi_master_top`
with the five `.v` files: exit 0 (`evidence/icarus.log`). No SystemVerilog
option is used.

Environment note: the pinned OSS CAD Suite's `bin/iverilog` launcher is a
self-referential shell script in this install. The actual suite binary
`libexec/iverilog` (same pinned 14.0 release) was used, and the exact command
is recorded in `evidence/icarus.log`. This is a tool-wrapper issue, not an RTL
difference.

### 6.4 Mechanical port/parameter parity

`evidence/port_parity.log`: 86 ports compared across five modules, all
direction/width/name/order checks PASS; all parameter names/defaults PASS;
`result: PASS`.

## 7. No intended behavior change

**No intended behavior change.** The destination is a syntax-only port of the
signed-off SPI_MASTER RTL. The identical 385 FF count and identical 1712-cell
generic profile are structural corroboration, not a substitute for functional
equivalence: S6 must still run the frozen S4 must-pass scenarios, seeds,
scoreboard, assertions, and formal properties against `DUT=vlg`.

## 8. What S6 must check

1. **DUT selection:** keep the resolved build profile `DUT=sv|vlg`; `DUT=vlg`
   switches only the RTL source list to these five `.v` files. Test modules,
   drivers, monitors, scoreboard, assertions, seeds, coverage bins, and formal
   properties stay identical.
2. **Strict Verilog-2001 parse:** compile the VLG build with Verilator (no
   `-sv`), Yosys `read_verilog` (no `-sv`), and Icarus `-g2001`. A successful
   SV-only parse would defeat the purpose of the port.
3. **Functional equivalence:** run the same S4 must-pass scenarios and fixed
   seed lists; compare the transaction stream/scoreboard results and the
   pin-level waveform (CS setup/hold, 16 edges, MOSI/MISO sample/shift,
   `CS_HOLD`) against the SV DUT run. Record any divergence by scenario/seed.
4. **Startup semantics:** `always_comb` evaluates once at time 0, while
   `always @*` does not. `PRESETn` is asserted at time 0 (S3-A1), and all
   state is asynchronously reset, so no post-release functional difference is
   expected. S6 should still check that no output/status X escapes after
   `rst_sync_n` releases.
5. **Hierarchical probes:** the stable internal names in section 5 are kept in
   the Verilog source. Confirm the Verilator hierarchical/public paths used by
   the TB and formal harness still resolve for `DUT=vlg`.
6. **Formal harness:** point the `DUT=vlg` proof source list at the `.v` files
   and use `read_verilog` without `-sv`; keep the same 19 `FP-xxx` properties,
   assumptions, depths, and `DIV=0/1` abstraction.
7. **Structural re-check:** re-run the S6/S8 synthesis profile and confirm the
   VLG FF count remains 385 and the FIFO still maps to registers, not a RAM.
8. **Icarus wrapper:** if the environment's `bin/iverilog` launcher recurses,
   use `libexec/iverilog` from the same pinned suite and record the substitution
   in the S8 tool report.
