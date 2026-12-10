# Coding plan: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S3_microarch` |
| Owner | `microarchitect` |
| Gate | `G2` |
| Inputs | `microarch.md`, `fsm.md`, `timing.md`, `../S1_spec/regmap.yaml`, `../S2_arch/decision.md` |
| Owner of RTL | `rtl-designer` (S5, `S5_rtl/rtl/core/`) |
| RTL in this document | None. This is the file, parameter, naming, reset, and coding contract. |

This plan tells S5 how to turn `microarch.md` and `fsm.md` into five
SystemVerilog files without re-deciding architecture. It also tells S4/S6 which
internal names, assertions, and coverage points to use.

---

## 1. Module-to-file mapping

| Module | File | Responsibility | Category | Depends on |
|---|---|---|---|---|
| `spi_reset_sync` | `rtl/core/spi_reset_sync.sv` | Two-flop async-assert / sync-deassert reset synchronizer. | Storage | `PCLK`, `PRESETn` |
| `spi_fifo` | `rtl/core/spi_fifo.sv` | 16x8 circular flop FIFO: pointers, exact level, push/pop qualification, combinational read. Instantiated twice. | Storage + datapath | `PCLK`, `rst_sync_n` |
| `spi_apb_regs` | `rtl/core/spi_apb_regs.sv` | APB3 decode, register file, `PRDATA` mux, side-effect strobes, interrupt/threshold block. | Control + datapath + storage | `PCLK`, `rst_sync_n`, FIFO status, `frame_complete`, `busy` |
| `spi_engine` | `rtl/core/spi_engine.sv` | Frame FSM, divider, half-edge counter, shift registers, SCLK/CS/MOSI, config latch, loopback mux. | Control + datapath + storage | `PCLK`, `rst_sync_n`, `cfg_*`, APB write strobes, TX FIFO read data/empty, `spi_miso` |
| `spi_master_top` | `rtl/core/spi_master_top.sv` | Top-level ports, reset synchronizer, FIFO x2, register file, engine wiring, output assignment. | Integration | All modules |

No additional modules. Do not create a separate `spi_regs`, `spi_int`, or
`spi_frame` module; the partition above is the G2 contract. If a module must be
split for lint/area, raise it at G2 first.

---

## 2. Parameters and localparams

| Module | Parameter | Default | Meaning |
|---|---|---:|---|
| `spi_reset_sync` | `STAGES` | 2 | Number of synchronizer flops. Keep 2; a 1-flop version is not a synchronizer. |
| `spi_fifo` | `DW` | 8 | Data width. |
| `spi_fifo` | `DEPTH` | 16 | Entries. Fixed by F-027. |
| `spi_fifo` | `PTR_W` | 4 | Pointer width, `$clog2(DEPTH)`. |
| `spi_fifo` | `LEVEL_W` | 5 | Level width, 0..DEPTH. |
| `spi_apb_regs` | `ADDR_W` | 12 | APB byte address width. |
| `spi_apb_regs` | `DATA_W` | 32 | APB data width. |
| `spi_apb_regs` | `LEVEL_W` | 5 | FIFO level width. |
| `spi_engine` | `DIV_W` | 16 | Divider width. |
| `spi_engine` | `DATA_W` | 8 | Frame data width. |

Localparams in `spi_apb_regs`:

```text
WORD_CTRL       = 10'd0
WORD_CLK_DIV    = 10'd1
WORD_STATUS     = 10'd2
WORD_INT_EN     = 10'd3
WORD_INT_STATUS = 10'd4
WORD_TX_DATA    = 10'd5
WORD_RX_DATA    = 10'd6
WORD_TX_THRESH  = 10'd7
WORD_RX_THRESH  = 10'd8
LAST_REG        = 10'd8
```

Localparams in `spi_engine`:

```text
ST_IDLE    = 2'b00
ST_ACTIVE  = 2'b01
ST_CS_HOLD = 2'b10
```

Do not use `enum` for the state. Use `localparam logic [1:0]` and a `case`
with a `default`.

---

## 3. Port order and signal naming

### 3.1 Port order

Use the order below so the top-level instantiation is readable and the S6
hierarchical paths are predictable.

`spi_reset_sync`: `PCLK`, `PRESETn`, `rst_sync_n`.

`spi_fifo`: `PCLK`, `rst_sync_n`, `push`, `push_data`, `pop`, `rdata`, `full`,
`empty`, `level`, `level_next`, `push_ok`, `pop_ok`.

`spi_apb_regs`: `PCLK`, `rst_sync_n`, `PADDR`, `PSEL`, `PENABLE`, `PWRITE`,
`PWDATA`, `PRDATA`, `PREADY`, `PSLVERR`, then FIFO status inputs, then
`frame_complete`, `busy`, then `cfg_*`, APB write strobes/data, `tx_push`,
`tx_push_data`, `rx_pop`, `spi_irq`.

`spi_engine`: `PCLK`, `rst_sync_n`, `cfg_enable`, `cfg_mode`, `cfg_loopback`,
`cfg_div`, `apb_ctrl_wr`, `apb_ctrl_wdata`, `apb_div_wr`, `apb_div_wdata`,
`tx_rdata`, `tx_empty`, `spi_miso`, `spi_sclk`, `spi_cs_n`, `spi_mosi`, `busy`,
`tx_pop`, `frame_complete`, `rx_push_data`.

`spi_master_top`: exactly the G1 Table 2.1 port list, in the order:
`PCLK`, `PRESETn`, `PADDR`, `PSEL`, `PENABLE`, `PWRITE`, `PWDATA`, `PRDATA`,
`PREADY`, `PSLVERR`, `spi_sclk`, `spi_cs_n`, `spi_mosi`, `spi_miso`,
`spi_irq`.

No extra ports. No debug ports. No scan ports.

### 3.2 Naming

| Suffix/prefix | Meaning |
|---|---|
| `*_q` | Registered state. |
| `*_next`, `*_d` | Combinational next value. |
| `*_en` | Enable. |
| `*_ok` | Qualified FIFO operation (`push_ok`, `pop_ok`). |
| `cfg_*` | Live register output (`cfg_enable`, `cfg_mode`, `cfg_loopback`, `cfg_div`). |
| `*_eff` | Same-cycle APB-priority effective value (`enable_eff`, `mode_eff`, `div_eff`, `loopback_eff`). |
| `mode_q`, `div_q`, `loopback_q` | Frame-latched config. |
| `state`, `div_cnt`, `half_edge`, `tx_shift`, `rx_shift` | Engine state/counters/shifters. |
| `sclk_q`, `mosi_q`, `cs_n_q` | Registered SPI outputs. |
| `apb_access`, `apb_read`, `apb_write` | Qualified APB strokes. |
| `word_addr` | `PADDR[11:2]`. |
| `int_status_q`, `int_en_q`, `tx_thresh_q`, `rx_thresh_q` | Interrupt registers. |
| `tx_low_prev_q`, `rx_high_prev_q` | Threshold history. |
| `rst_sync_n` | Synchronized active-low reset. |
| `spi_cs_n` | Active-low chip select (the only signal with `_n` on the SPI side). |

Do not use `reset`, `rst_n`, `clk`, or `cs` abbreviations that differ from the
G1 names. Do not rename the stable signals in `microarch.md` section 11.2.

### 3.3 Width and signedness

- All signals are unsigned unless there is a reason otherwise. Do not use
  signed arithmetic.
- Use explicit constants: `16'd0`, `5'd1`, `4'hF`, `10'd8`.
- The 5-bit level arithmetic must be explicitly 5 bits. Do not let
  SystemVerilog extend it to 32 bits:

```text
level_next = level_q + (push_ok ? 5'd1 : 5'd0) - (pop_ok ? 5'd1 : 5'd0);
```

- The 16-bit counter decrement must be 16 bits:
  `div_cnt <= div_cnt - 16'd1;`.
- The pointer increment must be 4 bits: `wr_ptr <= wr_ptr + 4'd1;` (wrap is
  intentional at 16).

---

## 4. Reset values

S5 must implement exactly these reset values. The reset is `rst_sync_n`
(asynchronous assert, synchronous deassert) for every module except
`spi_reset_sync`, which uses `PRESETn`.

| Module | Register/signal | Reset value |
|---|---|---|
| `spi_reset_sync` | `sync_q[1:0]` | `2'b00` (async clear from `PRESETn`) |
| `spi_fifo` | `wr_ptr` | `4'h0` |
| `spi_fifo` | `rd_ptr` | `4'h0` |
| `spi_fifo` | `level_q` | `5'h0` |
| `spi_fifo` | `mem[*]` | `8'h00` |
| `spi_apb_regs` | `cfg_enable` | `1'b0` |
| `spi_apb_regs` | `cfg_mode` | `2'b00` |
| `spi_apb_regs` | `cfg_loopback` | `1'b0` |
| `spi_apb_regs` | `cfg_div` | `16'h0000` |
| `spi_apb_regs` | `int_en_q` | `5'h00` |
| `spi_apb_regs` | `int_status_q` | `5'h00` |
| `spi_apb_regs` | `tx_thresh_q` | `5'h00` |
| `spi_apb_regs` | `rx_thresh_q` | `5'h01` |
| `spi_apb_regs` | `tx_low_prev_q` | `1'b1` |
| `spi_apb_regs` | `rx_high_prev_q` | `1'b0` |
| `spi_engine` | `state` | `ST_IDLE` |
| `spi_engine` | `cs_n_q` | `1'b1` |
| `spi_engine` | `sclk_q` | `1'b0` |
| `spi_engine` | `mosi_q` | `1'b0` |
| `spi_engine` | `div_cnt` | `16'h0000` |
| `spi_engine` | `div_q` | `16'h0000` |
| `spi_engine` | `half_edge` | `4'h0` |
| `spi_engine` | `tx_shift` | `8'h00` |
| `spi_engine` | `rx_shift` | `8'h00` |
| `spi_engine` | `mode_q` | `2'b00` |
| `spi_engine` | `loopback_q` | `1'b0` |

Continuous outputs:

- `PRDATA = 0` when no read access.
- `PREADY = 1`.
- `PSLVERR = 0`.
- `spi_cs_n = 1`.
- `spi_sclk = 0`.
- `spi_mosi = 0`.
- `spi_irq = 0`.

The S6 TB must assert `PRESETn` at time 0. The RTL has no `initial` values and
no simulation-only reset.

---

## 5. RTL structure per module

### 5.1 `spi_reset_sync`

```text
always_ff @(posedge PCLK or negedge PRESETn)
  if (!PRESETn) sync_q <= 2'b00;
  else          sync_q <= {sync_q[0], 1'b1};

assign rst_sync_n = sync_q[1];
```

- No combinational logic between the two stages.
- `STAGES = 2` is fixed; do not parameterize to 1.
- Do not use `rst_sync_n` as an input to this module.

### 5.2 `spi_fifo`

Structure:

- `logic [DW-1:0] mem [0:DEPTH-1];`
- `logic [PTR_W-1:0] wr_ptr, rd_ptr;`
- `logic [LEVEL_W-1:0] level_q;`
- `push_ok`, `pop_ok`, `level_next` are combinational.
- `rdata = mem[rd_ptr]` is combinational.
- The memory has one synchronous write port; reset uses a `for` loop.
- No `initial` block, no `$readmemh`, no RAM macro.

Pseudocode:

```text
assign push_ok   = rst_sync_n && push && (level_q != DEPTH);
assign pop_ok    = rst_sync_n && pop  && (level_q != 0);
assign level_next = level_q + (push_ok ? 5'd1 : 5'd0)
                             - (pop_ok  ? 5'd1 : 5'd0);
assign full      = (level_q == DEPTH);
assign empty     = (level_q == 0);
assign rdata     = mem[rd_ptr];

always_ff @(posedge PCLK or negedge rst_sync_n)
  if (!rst_sync_n) begin
    wr_ptr  <= 0;
    rd_ptr  <= 0;
    level_q <= 0;
    for (i = 0; i < DEPTH; i = i + 1) mem[i] <= 0;
  end else begin
    if (push_ok) mem[wr_ptr] <= push_data;
    if (push_ok) wr_ptr  <= wr_ptr + 1;
    if (pop_ok)  rd_ptr  <= rd_ptr + 1;
    level_q <= level_next;
  end
```

- `level_next` must be computed with 5-bit operands, not 32-bit.
- The reset of `mem` is deliberate (S3-A5 / G2-R4). Do not remove it without a
  G2 decision.
- Do not add a flush input. `ENABLE = 0` does not clear the FIFO.

### 5.3 `spi_apb_regs`

Structure:

- Decode and `PRDATA` mux are `always_comb` with a default assignment.
- The register file, flags, and threshold history are one `always_ff` block
  (or a small number of clearly separated blocks, one per register group).
- `PREADY` and `PSLVERR` are continuous assignments.
- The `PRDATA` mux uses `sel_rx`/`sel_reg` as defined in `microarch.md`
  section 5.3. Do not build a 9:1 mux in series with the 16:1 RX mux.

Key equations to implement exactly:

```text
word_addr   = PADDR[11:2];
addr_aligned = (PADDR[1:0] == 2'b00);
addr_hit    = addr_aligned && (word_addr <= 10'd8);
apb_access  = PSEL && PENABLE && PREADY;
apb_write   = apb_access && PWRITE  && addr_hit;
apb_read    = apb_access && !PWRITE && addr_hit;

sel_rx  = rst_sync_n && apb_read && (word_addr == 10'd6) && !rx_empty;
sel_reg = rst_sync_n && apb_read && ((word_addr != 10'd6) || rx_empty);
PRDATA  = sel_rx ? {24'h0, rx_rdata}
                 : (sel_reg ? regfile_rdata : 32'h0);
```

W1C and set priority:

```text
w1c_mask      = wr_int_status ? PWDATA[4:0] : 5'h0;
set_mask      = {rx_ovf_set, tx_ovf_set, tx_done_set,
                 rx_thresh_set, tx_thresh_set};
int_status_q <= (int_status_q & ~w1c_mask) | set_mask;
spi_irq       = |(int_status_q & int_en_q);
```

Threshold history:

```text
tx_cond_pre   = wr_tx_thresh ? (tx_level <= PWDATA[4:0]) : tx_low_prev_q;
tx_cond_next  = (tx_level_next <= tx_thresh_eff);
tx_thresh_set = tx_pop_ok && tx_cond_next && !tx_cond_pre;
tx_low_prev_q <= tx_cond_next;

rx_cond_pre   = wr_rx_thresh ? (rx_level >= PWDATA[4:0]) : rx_high_prev_q;
rx_cond_next  = (rx_level_next >= rx_thresh_eff);
rx_thresh_set = rx_push_ok && rx_cond_next && !rx_cond_pre;
rx_high_prev_q <= rx_cond_next;
```

Event definitions:

```text
tx_ovf_set  = rst_sync_n && tx_push && !tx_push_ok;
rx_ovf_set  = frame_complete && !rx_push_ok;
tx_done_set = frame_complete;
```

- `tx_push` is the `TX_DATA` write strobe; `rx_pop` is the `RX_DATA` read
  strobe.
- `frame_complete` comes from the engine; the RX FIFO push is
  `frame_complete` with `rx_push_data`.
- The `rst_sync_n` term in `sel_rx`/`sel_reg` forces `PRDATA = 0` during reset,
  as required by F-009. It is a static 1 during normal operation and does not
  add a data-path stage.
- `STATUS` is the concatenation in `microarch.md` section 5.2.
- `CTRL`/`CLK_DIV`/`INT_EN`/`TX_THRESH`/`RX_THRESH` update on their strobes.
- `cfg_*` are the live register outputs; `apb_ctrl_wr`/`apb_ctrl_wdata` and
  `apb_div_wr`/`apb_div_wdata` are the same-cycle bypass for the engine.
- Do not add an APB FSM, wait state, or `PSLVERR` logic.

### 5.4 `spi_engine`

Structure:

- One `always_comb` for `state_next`, the edge decode, and the datapath
  enables.
- One `always_ff` for the state, counters, shift registers, latched config, and
  output registers.
- Continuous assignments for `spi_sclk`, `spi_cs_n`, `spi_mosi`, `busy`.

Key equations:

```text
enable_eff   = apb_ctrl_wr ? apb_ctrl_wdata[0]   : cfg_enable;
mode_eff     = apb_ctrl_wr ? apb_ctrl_wdata[2:1] : cfg_mode;
cpol_eff     = mode_eff[1];
cpha_eff     = mode_eff[0];
loopback_eff = apb_ctrl_wr ? apb_ctrl_wdata[3]   : cfg_loopback;
div_eff      = apb_div_wr  ? apb_div_wdata        : cfg_div;

start     = (state == ST_IDLE) && enable_eff && !tx_empty;
continue  = enable_eff && !tx_empty;
half_tick = (state == ST_ACTIVE) && (div_cnt == 16'h0);
half_tick_h = (state == ST_CS_HOLD) && (div_cnt == 16'h0);
last_edge = (half_edge == 4'hF);
is_sample = (half_edge[0] == mode_q[0]);
is_shift  = ~is_sample;
tx_shift_en = is_shift
              && !((mode_q[0] == 1'b1) && (half_edge == 4'h0))
              && !((mode_q[0] == 1'b0) && (half_edge == 4'hF));
frame_complete = (state == ST_ACTIVE) && half_tick && last_edge;
tx_pop = start || (frame_complete && continue);
miso_sel = loopback_q ? mosi_q : spi_miso;
rx_byte_next = is_sample ? {rx_shift[6:0], miso_sel} : rx_shift;
```

`tx_shift` priority:

1. Reset: 0.
2. Frame start (IDLE start or ACTIVE boundary continue): `tx_rdata`.
3. ACTIVE `half_tick`, last edge && `continue`: `tx_rdata` (new frame).
4. ACTIVE `half_tick` with `tx_shift_en`: `{tx_shift[6:0], 1'b0}`.
5. Hold.

`mosi_q` priority (as in `fsm.md` section 3.3):

1. Reset: 0.
2. Frame start (IDLE start or ACTIVE boundary continue): `cpha_eff=0` loads
   `tx_rdata[7]`; `cpha_eff=1` holds.
3. `mode_q[0]=1`, `half_edge=0`: loads `tx_shift[7]`.
4. `tx_shift_en`: loads `tx_shift[6]`.
5. Hold.
6. `CS_HOLD -> IDLE`: 0.

`rx_shift` priority:

1. Reset: 0.
2. Frame start: 0.
3. ACTIVE `half_tick` at `half_edge=15 && continue`: 0 (new frame).
4. ACTIVE `half_tick` with `is_sample`: `{rx_shift[6:0], miso_sel}`.
5. Hold.

`div_cnt` priority:

1. Reset: 0.
2. `start`: `div_eff`.
3. ACTIVE `half_tick`, last edge && `continue`: `div_eff`.
4. ACTIVE `half_tick` otherwise: `div_q` (reload for the next half-period of the
   current frame; a mid-frame `DIV` write does not change it).
5. ACTIVE non-tick: `div_cnt - 1`.
6. CS_HOLD non-terminal: `div_cnt - 1`.
7. CS_HOLD terminal / IDLE: 0.

`half_edge`:

1. Reset / IDLE / CS_HOLD: 0.
2. `start`: 0.
3. ACTIVE `half_tick`: `half_edge + 1` (wrap).
4. Else hold.

`mode_q`/`div_q`/`loopback_q`:

1. Reset: 0.
2. Frame start (IDLE start or ACTIVE boundary continue): latch
   `mode_eff`/`div_eff`/`loopback_eff`.
3. Else hold (a mid-frame write does not change the frame in progress).

`sclk_q`:

1. Reset: 0.
2. `start`: `cpol_eff`.
3. ACTIVE `half_tick`, last edge && continue: `cpol_eff`.
4. ACTIVE `half_tick`: `~sclk_q`.
5. Else hold.

`cs_n_q`:

```text
cs_n_q <= (state_next == ST_IDLE);
```

- Do not derive CS from a combinational decode of the current state; use the
  registered `cs_n_q` so CS and SCLK have the same flop timing.
- Do not add a separate `BUSY` register; `busy = (state != ST_IDLE)`.
- Do not add a frame counter or a bit counter; `half_edge[3:1]` is the bit
  index.

### 5.5 `spi_master_top`

- Instantiate `spi_reset_sync`, `spi_fifo` (TX), `spi_fifo` (RX),
  `spi_apb_regs`, and `spi_engine`.
- Wire the signals exactly as in `microarch.md` section 4.5.
- The TX FIFO push is `tx_push`/`tx_push_data` from the register block; the TX
  FIFO pop is `tx_pop` from the engine.
- The RX FIFO push is `frame_complete`/`rx_push_data` from the engine; the RX
  FIFO pop is `rx_pop` from the register block.
- The engine gets `tx_rdata`, `tx_empty`, `cfg_*`, the APB write strobes, and
  `spi_miso`.
- The register block gets the FIFO status/level/next/ok signals,
  `frame_complete`, and `busy`.
- The top-level outputs are direct assignments:
  `PREADY`, `PSLVERR`, `PRDATA`, `spi_sclk`, `spi_cs_n`, `spi_mosi`,
  `spi_irq`.
- No glue logic that changes timing or handshakes.

---

## 6. Coding rules

### 6.1 SystemVerilog subset

Use only constructs accepted by both Verilator and Yosys:

- `module`/`endmodule`, `input`/`output`, `logic`, `wire`, `assign`.
- `always_ff @(posedge PCLK or negedge rst_sync_n)`.
- `always_comb`.
- `localparam`, `parameter`, `case`, `if`/`else`, `for` loops with constant
  bounds.
- One-dimensional packed arrays and one unpacked memory array
  (`logic [7:0] mem [0:15]`).

Do not use:

- `interface`, `modport`, `class`, `struct`, `union`, `enum`.
- Dynamic arrays, queues, associative arrays, strings.
- `initial`, `#delay`, `force`, `release`, `wait`, `fork`/`join`.
- `real`, `time`, `realtime`, `$display`, `$finish` in synthesizable code.
- `always @(*)` with incomplete assignments; use `always_comb` and assign a
  default to every output.
- Multiple `always` blocks driving the same signal.
- Gated clocks, derived clocks, or `spi_sclk` used as a clock.
- `casex`/`casez` with don't-care state encodings; use a plain `case` with a
  `default`.

### 6.2 Sequential logic

- Every domain flop uses `always_ff @(posedge PCLK or negedge rst_sync_n)`.
- The reset branch is first and assigns every register in that block.
- The clocked branch assigns or explicitly holds every register; no
  combinational feedback.
- No `initial` values; S6 asserts `PRESETn` at time 0.
- The only flops with `PRESETn` (not `rst_sync_n`) are the two synchronizer
  flops in `spi_reset_sync`.

### 6.3 Combinational logic

- Every `always_comb` starts with a default assignment for each output
  (`state_next = state;`, `regfile_rdata = 32'h0;`, etc.).
- No incomplete `if`/`case` that could infer a latch.
- The FSM `case` has a `default` that maps to `ST_IDLE`.
- No combinational loop between `state_next` and an output.
- Do not compute `PRDATA` with a 32-bit adder or comparator; it is a mux.

### 6.4 FIFO memory

- One synchronous write port, one combinational read port.
- Reset the array with a `for` loop in the reset branch.
- No `$readmemh`, no `initial`, no RAM primitive.
- The write index is `wr_ptr`; the read index is `rd_ptr`.
- The array must not be inferred as a RAM with a registered read. S5 must check
  the Yosys log for a `$mem`/RAM mapping; a registered read would break the
  zero-wait APB read.

### 6.5 Widths and arithmetic

- No implicit 32-bit arithmetic. Use explicitly sized constants and operands.
- The only arithmetic is:
  - 16-bit `div_cnt` decrement/compare;
  - 5-bit FIFO level increment/decrement/compare;
  - 4-bit pointer increment;
  - 5-bit threshold compare;
  - 12-bit APB address slice.
- Do not add a CRC, parity, or other arithmetic.

### 6.6 Reset qualification

- FIFO `push_ok`/`pop_ok` include `rst_sync_n`.
- Engine `start`/`continue` are only evaluated in the legal states; during
  reset the state is `IDLE`.
- No side effect can commit while `rst_sync_n` is low.
- The APB register flops are async-cleared; a write during reset has no effect.

### 6.7 Assertions and debug

- Do not put SVA/`assert`/`assume` in the synthesizable RTL. S6 adds a bind
  file or a separate assertion module.
- Do not add debug ports. Keep the internal signal names from `microarch.md`
  section 11.2 visible for hierarchical probes.
- Do not use `(* keep *)` attributes unless the synthesis flow requires them;
  if used, document why.

---

## 7. Dependency order and build steps

### 7.1 Implementation order

1. `spi_reset_sync.sv` — no dependencies; compile/lint alone.
2. `spi_fifo.sv` — no dependencies; compile/lint alone; run a small FIFO-only
   simulation if desired.
3. `spi_apb_regs.sv` — depends on the FIFO status interface and the engine's
   `frame_complete`/`busy`; compile/lint with the FIFO.
4. `spi_engine.sv` — depends on the register outputs and the FIFO read
   data/empty; compile/lint with the register block.
5. `spi_master_top.sv` — instantiate all; elaborate and lint.
6. Run Verilator lint and Yosys synthesis on the top.
7. Hand off to S6 for the TB; S5 does not write the TB.

### 7.2 Commands (S5)

Use the project toolchain; do not install packages. Example commands (adjust to
`scripts/env.sh`):

```bash
source scripts/env.sh
verilator --lint-only -Wall -sv rtl/core/spi_master_top.sv \
  rtl/core/spi_apb_regs.sv rtl/core/spi_fifo.sv \
  rtl/core/spi_engine.sv rtl/core/spi_reset_sync.sv
yosys -p "read_verilog -sv rtl/core/*.sv; hierarchy -top spi_master_top; proc; opt; check; stat"
```

- `check` must report no latch, no multi-driver, no undriven.
- `stat` reports the FF/LUT count for the area check.
- If Yosys maps the FIFO to a RAM with a registered read, change the coding
  style (for example, a flop array with a `case` read mux) until it maps to
  flops/LUTs, or raise a G2 issue before changing the architecture.

### 7.3 Lint/synthesis acceptance for S5

- Verilator: 0 errors; warnings triaged (width, unused, case).
- Yosys: no latch, no multi-driver, no undriven; FSM default present; FIFO
  array reset present.
- No `initial`, no delays, no `$display`.
- All outputs driven in every state.
- The top-level port list matches G1 exactly.

---

## 8. Verification hooks for S4/S6

### 8.1 Stable internal names

S5 must keep these names (see `microarch.md` section 11.2 for the full list):

- `spi_master_top`: `rst_sync_n`, `tx_level`, `rx_level`, `tx_pop`,
  `frame_complete`, `busy`, `spi_irq`.
- `spi_engine`: `state`, `half_edge`, `div_cnt`, `div_q`, `tx_shift`,
  `rx_shift`, `mode_q`, `loopback_q`, `sclk_q`, `mosi_q`, `cs_n_q`,
  `half_tick`, `is_sample`, `is_shift`, `rx_byte_next`.
- `spi_fifo`: `wr_ptr`, `rd_ptr`, `level_q`, `push_ok`, `pop_ok`, `mem`.
- `spi_apb_regs`: `word_addr`, `apb_access`, `apb_read`, `apb_write`,
  `int_status_q`, `int_en_q`, `tx_thresh_q`, `rx_thresh_q`, `tx_low_prev_q`,
  `rx_high_prev_q`.

### 8.2 Assertions to bind (S6)

- FSM legal state; `2'b11` never occurs.
- `spi_cs_n == (state == ST_IDLE)`; `busy == (state != ST_IDLE)`.
- 16 SCLK edges per frame; CS setup/hold; no extra inter-frame gap.
- MOSI changes only on shift/drive edges; stable on sample edges.
- FIFO level 0..16; `level_next == level + push_ok - pop_ok`.
- No push when full; no pop when empty; no same-address simultaneous
  push/pop.
- `int_status` next state; set priority; IRQ equation.
- Threshold flags only on qualifying false-to-true transitions.
- Config latch stable during a frame.
- Reset during a frame: no RX push, no `TX_DONE`.

### 8.3 Coverage (S4/S6)

- Modes 0-3 x `DIV` {0, 1, 3, 15, 255, 65535} x loopback {0, 1}.
- TX/RX levels 0..16; full/empty; simultaneous push/pop.
- Thresholds {0, 1, 15, 16, 17, 31}.
- W1C set/clear race for each flag.
- Burst lengths 1, 2, 16; TX empty at a boundary; RX full at completion.
- Reset in IDLE, ACTIVE (several `half_edge` values), and CS_HOLD.
- APB accesses at frame boundaries for `CTRL`, `CLK_DIV`, `TX_DATA`,
  `RX_DATA`, `INT_STATUS`, and the thresholds.
- Unaligned, reserved, RO-write, WO-read accesses.
- Loopback on/off and mid-frame changes.

### 8.4 Formal targets (S6)

- Legal-state proof for `state`.
- FIFO level invariant and no overflow/underflow.
- No push-full / no pop-empty.
- No same-address simultaneous push/pop.
- CS/SCLK frame protocol.
- IRQ equation and W1C set priority.
- Config latch stability.
- Reset-during-frame no-push/no-done.

### 8.5 TB cautions

1. The S1 model's `busy`/`cs_n` are coarse. The RTL keeps `BUSY = 1` and CS low
   through `CS_HOLD` (F-023). The RTL also keeps the latched CPOL on `spi_sclk`
   through `CS_HOLD` and switches to the live CPOL when CS deasserts; the model
   updates `sclk_idle_level` at the last sample. Do not compare the model's
   `busy`/`cs_n`/`sclk_idle_level` during the hold window; use the F-023
   definition and the waveform checker.
2. The model is transaction-level; do not use it for pin-level SCLK edge
   placement or CS setup/hold. Use the SCLK edge table in `fsm.md`.
3. The model does not model same-cycle push/pop bypass. Do not expect a byte
   pushed in a cycle to be popped in that cycle.
4. The model does not model the threshold-write rebase race. The RTL uses the
   pre-cycle condition under the new threshold; the TB must not rely on the
   other ordering.
5. The TB must assert `PRESETn` at time 0; the RTL has no `initial` values.

---

## 9. Review checklist for S5 handoff

- [ ] Five files exist with the exact module names and port order.
- [ ] No extra ports, no scan/DFT, no debug ports.
- [ ] `PREADY = 1`, `PSLVERR = 0`, `PRDATA = 0` outside a valid read.
- [ ] `PRDATA` mux uses the split RX/reg structure, not a 9:1 in series with
      the 16:1.
- [ ] APB side-effect strobes are qualified by `apb_access`, alignment, and
      address hit; exactly once per access.
- [ ] `TX_DATA` push and `RX_DATA` pop use the FIFO `push_ok`/`pop_ok`.
- [ ] FIFO pointers/level/mem reset; `level_next` is 5 bits.
- [ ] `start`, `continue`, `half_tick`, `last_edge`, `frame_complete` match
      `fsm.md`.
- [ ] `div_cnt` load/tick/reload rules match `fsm.md` section 3.1.
- [ ] `tx_shift_en`, `mosi_q`, `rx_shift`, `rx_byte_next` match `fsm.md`
      section 3.3/3.4.
- [ ] `cs_n_q` is registered; `spi_sclk` uses the IDLE mux; `spi_mosi = mosi_q`.
- [ ] `mode_q`/`div_q`/`loopback_q` latch at frame start and hold during
      ACTIVE.
- [ ] `int_status_q` next state and `spi_irq` equations match.
- [ ] Threshold history rebase and set equations match.
- [ ] Reset values match section 4.
- [ ] No latches, no multi-driver, no undriven; FSM `default` present.
- [ ] Verilator/Yosys clean; FIFO maps to flops, not a registered-read RAM.
- [ ] Internal signal names from section 8.1 are preserved.

---

## 10. Traceability and handoff

- The requirement trace is in `microarch.md` section 12; the FSM/control trace
  is in `fsm.md` section 10. No `F-xxx` is orphaned.
- The timing estimate is in `timing.md`; S5/S8 must replace it with actual
  Yosys/STA evidence.
- The G2 review items are in `microarch.md` section 13.1. S5 must not silently
  change them; if an implementation forces a different policy, raise it at G2.
- S5 owns `S5_rtl/rtl/core/**`; this document and `microarch.md`/`fsm.md`/
  `timing.md` are read-only inputs. Do not edit S1/S2/S3 artifacts from S5.
