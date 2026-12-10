# FSM and control: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S3_microarch` |
| Owner | `microarchitect` |
| Gate | `G2` |
| Inputs | `microarch.md`, `../S1_spec/spec.md`, `../S2_arch/decision.md` |
| Scope | Every FSM, every control equation that sequences the block, and the exact SCLK edge table for modes 0-3. |
| RTL in this document | None. |

This document is normative for S5. `microarch.md` defines the modules and
interfaces; this file defines the sequencing. If a state, transition, or edge
rule here conflicts with `microarch.md`, `microarch.md` wins for interfaces and
this file wins for sequencing; raise the conflict at G2 rather than choosing
silently.

---

## 1. FSM inventory

| FSM | Module | States | Exists? | Reason |
|---|---|---|---|---|
| Frame engine | `spi_engine` (M4) | `IDLE`, `ACTIVE`, `CS_HOLD` (+ illegal `2'b11`) | Yes | Sequences CS, SCLK edges, frame boundary, and CS hold. |
| APB side | `spi_apb_regs` (M2) | none | No | `PREADY` is tied high, so every transfer completes in one access cycle. The decode and side effects are combinational + registers; there is no wait state or error state to sequence. |
| FIFO control | `spi_fifo` (M3) | none | No | The FIFO is a pair of counters (pointers and level) with qualified enables. There is no protocol state; overflow/underflow are flags, not FSM states. |
| Reset synchronizer | `spi_reset_sync` (M5) | none | No | A two-flop shift register with asynchronous clear. |
| Interrupt/threshold | `spi_apb_regs` (M2) | none | No | Sticky flags and history bits; no sequencing state. |

Only one FSM exists: the frame engine. The other blocks are described here so
S5 does not invent hidden states.

---

## 2. Frame engine FSM

### 2.1 State encoding

| State | Encoding | Meaning |
|---|---:|---|
| `IDLE` | `2'b00` | No frame active; `spi_cs_n = 1`; SCLK at live CPOL; MOSI 0. |
| `ACTIVE` | `2'b01` | A frame is active; CS low; SCLK toggles on `half_tick`; shift/sample actions run. |
| `CS_HOLD` | `2'b10` | The last frame completed; CS stays low for one more half-period, then deasserts. |
| illegal | `2'b11` | Unused encoding. Recover to `IDLE` on the next `PCLK` edge. |

Use `localparam logic [1:0] ST_IDLE = 2'b00, ST_ACTIVE = 2'b01,
ST_CS_HOLD = 2'b10;`. Do not use an `enum` (keep the Yosys/Verilator subset
simple).

### 2.2 State outputs

The FSM is a Moore machine for the protocol-level outputs:

| Output | Type | Equation | Reset |
|---|---|---|---|
| `spi_cs_n` | registered Moore | `cs_n_q`, where `cs_n_q <= (state_next == ST_IDLE)` | `1` |
| `busy` | combinational Moore | `state != ST_IDLE` | `0` |
| `spi_sclk` | registered datapath output | `(state == ST_IDLE) ? cfg_mode[1] : sclk_q` | `0` |
| `spi_mosi` | registered datapath output | `mosi_q` | `0` |

`cs_n_q` is a register that follows the next state, so it is a Moore output of
the registered state and has the same timing as the SCLK/MOSI flops. `busy` is
a direct decode of the current state. The protocol pins (`spi_cs_n`, `busy`,
`spi_sclk`, `spi_mosi`) are Moore outputs of the registered state or registered
datapath outputs, not Mealy outputs of the APB inputs. The internal `tx_pop` and
`frame_complete` pulses are combinational control signals derived from the
state, `half_edge`, `enable_eff`, and `tx_empty`; they are not top-level
protocol outputs and do not create a combinational path to a pad.

### 2.3 Transition table

Definitions:

```text
start        = (state == ST_IDLE) && enable_eff && !tx_empty
continue     = enable_eff && !tx_empty
half_tick    = (state == ST_ACTIVE) && (div_cnt == 16'h0)
half_tick_h  = (state == ST_CS_HOLD) && (div_cnt == 16'h0)
last_edge    = (half_edge == 4'hF)
```

`enable_eff` is the APB-priority effective enable:
`apb_ctrl_wr ? apb_ctrl_wdata[0] : cfg_enable`. See section 8.

The frame-start effective values are:

```text
mode_eff     = apb_ctrl_wr ? apb_ctrl_wdata[2:1] : cfg_mode
cpol_eff     = mode_eff[1]
cpha_eff     = mode_eff[0]
loopback_eff = apb_ctrl_wr ? apb_ctrl_wdata[3]   : cfg_loopback
div_eff      = apb_div_wr  ? apb_div_wdata        : cfg_div
```

The current frame's latched values are `mode_q[1]` (CPOL), `mode_q[0]` (CPHA),
`div_q`, and `loopback_q`.

| Current state | Condition | Next state | Actions at the `PCLK` edge |
|---|---|---|---|
| `IDLE` | `!start` | `IDLE` | Hold; `cs_n_q = 1`; `mosi_q = 0`; `div_cnt = 0`; `half_edge = 0`. |
| `IDLE` | `start` | `ACTIVE` | `cs_n_q = 0`; latch `mode_q`/`div_q`/`loopback_q`; `sclk_q = cpol_eff`; `div_cnt = div_eff`; `half_edge = 0`; `tx_pop = 1`; load `tx_shift = tx_rdata`; drive first bit for CPHA=0; clear `rx_shift`. |
| `ACTIVE` | `half_tick && !last_edge` | `ACTIVE` | Execute edge `half_edge` (sample/shift, SCLK toggle); `half_edge = half_edge + 1`; `div_cnt = div_q` (reload for the next half-period). |
| `ACTIVE` | `half_tick && last_edge && continue` | `ACTIVE` | Execute edge 15; push RX byte; set `TX_DONE`; `tx_pop = 1` for the next byte; latch new config; `half_edge = 0`; `div_cnt = div_eff`; SCLK at the next frame's CPOL; next frame starts in the same cycle. |
| `ACTIVE` | `half_tick && last_edge && !continue` | `CS_HOLD` | Execute edge 15; push RX byte; set `TX_DONE`; `half_edge = 0`; `div_cnt = div_q` for the hold; CS stays low. |
| `CS_HOLD` | `!half_tick_h` | `CS_HOLD` | Hold CS low; `div_cnt = div_cnt - 1`. |
| `CS_HOLD` | `half_tick_h` | `IDLE` | `cs_n_q = 1`; `mosi_q = 0`; `div_cnt = 0`. |
| illegal `2'b11` | any | `IDLE` | `cs_n_q = 1`; `mosi_q = 0`; reset-style counters; no RX push, no `TX_DONE`. |

The `default` branch of the state `case` must map to `IDLE`. A simulation
assertion flags any `state == 2'b11`.

### 2.4 Entry/exit conditions

- `IDLE` is the reset state and the after-reset state. It is left only when
  `enable_eff = 1` and the TX FIFO is non-empty at the start of the cycle.
- `ACTIVE` is entered from `IDLE` on `start`, or stays in `ACTIVE` at a
  continuing boundary. It is left for `CS_HOLD` at the last edge when
  `continue = 0`.
- `CS_HOLD` is entered only from `ACTIVE` at the last edge. It is left only
  when the hold counter reaches 0. A TX push or an `ENABLE` change during
  `CS_HOLD` does not cancel the pending deassert.
- `IDLE` after `CS_HOLD` can start a new frame on the next cycle. There is at
  least one cycle of CS high between bursts.

### 2.5 Reset behavior

When `rst_sync_n` is low (asynchronously asserted by `PRESETn`):

- `state = IDLE`, `cs_n_q = 1`, `sclk_q = 0`, `mosi_q = 0`.
- `div_cnt = 0`, `half_edge = 0`, `tx_shift = 0`, `rx_shift = 0`.
- `mode_q = 0`, `div_q = 0`, `loopback_q = 0`.
- `tx_pop = 0`, `frame_complete = 0`.
- No RX push and no `TX_DONE` for an aborted frame.
- `spi_cs_n = 1`, `spi_sclk = 0`, `spi_mosi = 0`, `spi_irq = 0`.

The reset is asynchronous on assertion, so the abort does not wait for a clock
edge. The reset synchronizer then holds the block in reset until two `PCLK`
edges after the pin deasserts.

### 2.6 Illegal-state recovery

- The 2-bit encoding uses three of four codes. `2'b11` is illegal.
- The combinational next-state `case` has `default: state_next = ST_IDLE`.
- `cs_n_q <= (state_next == ST_IDLE)` therefore deasserts CS one cycle after an
  illegal state is entered.
- The datapath actions are guarded by `state == ST_ACTIVE`, so an illegal state
  cannot pop, push, or set `TX_DONE`.
- A simulation assertion (`VH-14`) checks `state inside {ST_IDLE, ST_ACTIVE,
  ST_CS_HOLD}` after reset. A formal target proves the same.
- Recovery is deterministic and does not depend on the illegal state's history.

### 2.7 Deadlock, livelock, unreachable states

| Concern | Analysis |
|---|---|
| Deadlock in `IDLE` | `IDLE` waits for software (`enable_eff`) and a TX byte. This is the intended idle, not a deadlock; the block is not required to make progress without a request. |
| Deadlock in `ACTIVE` | `div_cnt` always reaches 0 because it decrements every cycle and is reloaded only at a tick. `half_edge` always advances. The frame always terminates. |
| Deadlock in `CS_HOLD` | `div_cnt` always reaches 0; the state always returns to `IDLE`. |
| Livelock | None. There is no retry loop and no state that can bounce without progress. |
| Unreachable states | `2'b11` is unreachable from reset under the legal transitions; the proof obligation is that it stays unreachable. |
| Impossible transition | `CS_HOLD -> ACTIVE` is not allowed; a new frame always goes through `IDLE`, which creates the CS-high cycle. |

### 2.8 New request while busy, abort, error

- **New TX request while busy:** a `TX_DATA` write pushes into the FIFO. The
  engine uses it at the next frame boundary if the FIFO is non-empty at the
  start of that cycle. No separate request handshake exists.
- **`ENABLE` 1-to-0 while active:** the current frame completes. At the
  boundary, `enable_eff = 0` prevents the next frame and the engine enters
  `CS_HOLD`. FIFOs are retained (F-024).
- **`ENABLE` 0-to-1 before the boundary:** `enable_eff = 1` at the boundary, so
  the burst continues normally (F-024).
- **Abort:** only reset aborts a frame. There is no software abort that stops
  SCLK mid-frame.
- **Error:** overflow/underflow are flags, not FSM errors. The FSM has no error
  state and never stalls on an error.
- **TX FIFO empty at a boundary:** the frame completes, `TX_DONE` sets, and the
  engine enters `CS_HOLD`. No error flag is set (F-025).

---

## 3. Frame datapath control

### 3.1 Half-period counter

`div_cnt` is a 16-bit down-counter. The load value and reload rule are:

| Event | `div_cnt` next | Effect |
|---|---|---|
| `IDLE` start | `div_eff` | First half-period of the first frame. |
| `ACTIVE` non-last `half_tick` | `div_q` | Next half-period of the current frame. |
| `ACTIVE` last edge, `continue` | `div_eff` | First half-period of the next frame (new `DIV` applies). |
| `ACTIVE` last edge, `!continue` | `div_q` | Starts the CS-hold timer with the current frame's `DIV`. |
| `CS_HOLD` non-terminal | `div_cnt - 1` | Counts the hold. |
| `CS_HOLD` terminal | `0` | CS deasserts; engine returns to `IDLE`. |
| `IDLE` no start | `0` | Idle counter. |

`half_tick = (state == ST_ACTIVE) && (div_cnt == 0)`.
`half_tick_h = (state == ST_CS_HOLD) && (div_cnt == 0)`.

The load on a frame start takes priority over the tick. Therefore:

- First edge after CS assert: `(DIV + 1)` cycles.
- SCLK half-period: `(DIV + 1)` cycles.
- Frame duration (CS assert to last edge): `16 * (DIV + 1)` cycles.
- CS hold: `(DIV + 1)` cycles after the last edge.
- Back-to-back gap (last edge to next first edge): `(DIV_new + 1)` cycles.

For `DIV = 0`, the counter loads 0 and ticks on the next cycle. For
`DIV = 65535`, it counts 65535 down to 0 and ticks 65536 cycles later; the
16-bit counter covers this because the terminal count is 0.

### 3.2 Half-edge counter

`half_edge` is 4 bits, 0..15:

- Load 0 at frame start.
- Increment on every `half_tick` in `ACTIVE`; 15 + 1 wraps to 0.
- Hold 0 in `IDLE` and `CS_HOLD`.

Edge decode:

```text
bit_index = half_edge[3:1]          // 0 -> b7, ..., 7 -> b0
is_sample = (half_edge[0] == mode_q[0])
is_shift  = ~is_sample
```

### 3.3 TX shift and MOSI output

`tx_shift` is loaded from `tx_rdata` at every frame start (IDLE start or ACTIVE
boundary continue). The TX FIFO pop (`tx_pop`) occurs in the same cycle.

`tx_shift_en` (shift on this edge):

```text
tx_shift_en = is_shift
              && !((mode_q[0] == 1'b1) && (half_edge == 4'h0))
              && !((mode_q[0] == 1'b0) && (half_edge == 4'hF))
```

- `CPHA = 1`, edge 0: no shift; the preloaded b7 is driven as the first bit.
- `CPHA = 0`, edge 15: no shift; the last sample was edge 14 and the frame is
  complete.
- Every other shift edge: `tx_shift <= {tx_shift[6:0], 1'b0}`.

`mosi_q` rules, in priority order:

1. Reset: 0.
2. Frame start (`IDLE` start or ACTIVE boundary continue):
   - `cpha_eff = 0`: `mosi_q <= tx_rdata[7]` (drive b7 at CS assert).
   - `cpha_eff = 1`: hold `mosi_q` (b7 is driven at edge 0).
3. `CPHA = 1`, `half_edge = 0`: `mosi_q <= tx_shift[7]` (drive b7 at the first
   leading edge).
4. `tx_shift_en`: `mosi_q <= tx_shift[6]` (the next bit).
5. Otherwise hold.
6. On the `CS_HOLD -> IDLE` transition: `mosi_q <= 0`.

`spi_mosi = mosi_q`. In loopback, the RX sampler uses `mosi_q`; this is the same
value as the `spi_mosi` pin.

### 3.4 RX shift and sample

`miso_sel = loopback_q ? mosi_q : spi_miso`.

On every sample edge:

```text
rx_shift <= {rx_shift[6:0], miso_sel}
```

`rx_shift` is cleared at frame start and at a continuing boundary. The
combinational completed byte at the last edge is:

```text
rx_byte_next = is_sample ? {rx_shift[6:0], miso_sel} : rx_shift
rx_push_data = rx_byte_next
```

At `half_edge = 15`:

- `CPHA = 0`: edge 15 is not a sample edge; `rx_shift` already holds the byte
  from edge 14. `rx_byte_next = rx_shift`.
- `CPHA = 1`: edge 15 is the 8th sample; `rx_byte_next` includes the new bit.

The RX FIFO push is `frame_complete`; the push data is `rx_byte_next`.

### 3.5 Frame completion and CS hold

`frame_complete = (state == ST_ACTIVE) && half_tick && (half_edge == 4'hF)`.

At that cycle:

- The RX push (or discard) and `TX_DONE` occur.
- If `continue`: the next frame starts in the same cycle. CS stays low; the
  next first edge is one half-period later (new `DIV` if it changed).
- If `!continue`: the engine enters `CS_HOLD` and reloads `div_cnt` with the
  current frame's `div_q`. CS deasserts `(div_q + 1)` cycles after the last
  edge.

The CS-hold rules are deliberately independent of a TX push: a push during
`CS_HOLD` does not cancel the pending deassert. The next burst starts from
`IDLE` with a fresh CS setup.

---

## 4. Exact SCLK edge table

### 4.1 Conventions

- Edge index `h` runs 0..15 from the first SCLK edge after CS asserts.
- Edge 0 is always the leading edge: the first edge away from the idle level.
- Even `h` is the leading edge of a bit; odd `h` is the trailing edge.
- `SCLK after h` is the level after the edge has toggled. Before edge 0, SCLK
  is at CPOL.
- `b7` is the TX/RX byte MSB; `b0` is the LSB.
- "Sample" means the RX sampler captures `miso_sel`.
- "Shift" means the TX shift register advances and `mosi_q` takes the next bit.
- "Drive" at edge 0 for CPHA=1 means `mosi_q` takes `tx_shift[7]`; the shift
  register itself does not advance.

### 4.2 Generic edge table (all four modes)

| Edge `h` | Transition | SCLK after (CPOL=0) | SCLK after (CPOL=1) | Bit pair | CPHA=0 action | CPHA=1 action |
|---:|---|---:|---:|---|---|---|
| 0 | leading (idle -> ~idle) | 1 | 0 | b7 | sample b7 | drive b7 (no shift) |
| 1 | trailing (~idle -> idle) | 0 | 1 | b7 | shift to b6 | sample b7 |
| 2 | leading | 1 | 0 | b6 | sample b6 | shift to b6 |
| 3 | trailing | 0 | 1 | b6 | shift to b5 | sample b6 |
| 4 | leading | 1 | 0 | b5 | sample b5 | shift to b5 |
| 5 | trailing | 0 | 1 | b5 | shift to b4 | sample b5 |
| 6 | leading | 1 | 0 | b4 | sample b4 | shift to b4 |
| 7 | trailing | 0 | 1 | b4 | shift to b3 | sample b4 |
| 8 | leading | 1 | 0 | b3 | sample b3 | shift to b3 |
| 9 | trailing | 0 | 1 | b3 | shift to b2 | sample b3 |
| 10 | leading | 1 | 0 | b2 | sample b2 | shift to b2 |
| 11 | trailing | 0 | 1 | b2 | shift to b1 | sample b2 |
| 12 | leading | 1 | 0 | b1 | sample b1 | shift to b1 |
| 13 | trailing | 0 | 1 | b1 | shift to b0 | sample b1 |
| 14 | leading | 1 | 0 | b0 | sample b0 | shift to b0 |
| 15 | trailing | 0 | 1 | b0 | no shift; frame complete | sample b0; frame complete |

The table is mode-independent except for the SCLK polarity. CPHA selects which
of the two actions at each edge is the sample and which is the shift/drive.

### 4.3 Per-mode table

| `MODE[1:0]` | CPOL | CPHA | SCLK idle | Leading edge | First-bit drive | Sample edges | Shift/drive edges | Last sample | Frame completion |
|---:|---:|---:|---:|---|---|---|---|---:|---|
| `00` | 0 | 0 | Low | Rising | `spi_cs_n` assert (frame start) | 0,2,4,6,8,10,12,14 | 1,3,5,7,9,11,13 (15 is no-op) | edge 14 | edge 15 |
| `01` | 0 | 1 | Low | Rising | edge 0 | 1,3,5,7,9,11,13,15 | 0 (drive only), 2,4,6,8,10,12,14 | edge 15 | edge 15 |
| `10` | 1 | 0 | High | Falling | `spi_cs_n` assert (frame start) | 0,2,4,6,8,10,12,14 | 1,3,5,7,9,11,13 (15 is no-op) | edge 14 | edge 15 |
| `11` | 1 | 1 | High | Falling | edge 0 | 1,3,5,7,9,11,13,15 | 0 (drive only), 2,4,6,8,10,12,14 | edge 15 | edge 15 |

### 4.4 Per-mode edge sequences

The sequence lists the action at each edge 0..15. `S(bn)` is a sample of bit
`n`; `H(bn)` is a shift to bit `n`; `D(b7)` is the CPHA=1 first-bit drive;
`H(-)` is the disabled last-edge shift.

| Mode | Edge sequence 0..15 |
|---|---|
| `00` (CPOL=0, CPHA=0) | `S(b7), H(b6), S(b6), H(b5), S(b5), H(b4), S(b4), H(b3), S(b3), H(b2), S(b2), H(b1), S(b1), H(b0), S(b0), H(-)` |
| `01` (CPOL=0, CPHA=1) | `D(b7), S(b7), H(b6), S(b6), H(b5), S(b5), H(b4), S(b4), H(b3), S(b3), H(b2), S(b2), H(b1), S(b1), H(b0), S(b0)` |
| `10` (CPOL=1, CPHA=0) | `S(b7), H(b6), S(b6), H(b5), S(b5), H(b4), S(b4), H(b3), S(b3), H(b2), S(b2), H(b1), S(b1), H(b0), S(b0), H(-)` |
| `11` (CPOL=1, CPHA=1) | `D(b7), S(b7), H(b6), S(b6), H(b5), S(b5), H(b4), S(b4), H(b3), S(b3), H(b2), S(b2), H(b1), S(b1), H(b0), S(b0)` |

The only difference between modes `00` and `10` is the SCLK polarity; the
sample/shift sequence is identical. The only difference between `01` and `11`
is the SCLK polarity.

### 4.5 CS setup and hold table

| Event | Absolute time (frame start `T`, divider `D`) | Spacing |
|---|---|---|
| CS assert | `T` | n/a |
| First SCLK edge | `T + (D + 1)` | CS setup = `(D + 1)` cycles = one half-period |
| Edge `h` | `T + (h + 1) * (D + 1)` | one half-period apart |
| Last SCLK edge (edge 15) | `T + 16 * (D + 1)` | frame duration = `16 * (D + 1)` |
| CS deassert (final frame) | `T + 16 * (D + 1) + (D + 1)` | CS hold = `(D + 1)` cycles = one half-period |
| Next first edge (back-to-back) | `T_last + (D_new + 1)` | no extra gap; new `DIV` applies to the next frame's first half-period |
| CS-low duration for `N` frames | `N * 16 * (D + 1) + (D + 1)` | `257` cycles for `N=16`, `D=0` |

At `D = 0` every spacing is 1 `PCLK` cycle. At `D = 65535` every spacing is
65536 cycles. The spacing is exact in `PCLK` cycles; S5/S8 must not add a
pipeline cycle to the CS/SCLK path.

### 4.6 First-bit setup

| CPHA | First bit driven at | First sample at | Setup from drive to sample |
|---:|---|---|---|
| 0 | Frame start (CS assert) | Edge 0 | `(D + 1)` cycles |
| 1 | Edge 0 (leading) | Edge 1 (trailing) | `(D + 1)` cycles |

For CPHA=0, the first bit is driven before the first leading edge, as required
by F-019 and the S1 Table 4.1 note. For CPHA=1, the first bit is driven at the
first leading edge and sampled at the first trailing edge.

### 4.7 Divider reload table

| Event | Value loaded into `div_cnt` | Consequence |
|---|---|---|
| `IDLE` start | `div_eff` (APB write or `cfg_div`) | First frame's first half-period. |
| `ACTIVE` non-last tick | `div_q` | Current frame's next half-period. |
| `ACTIVE` last edge, continue | `div_eff` | Next frame's first half-period uses the new `DIV` (S2-A2). |
| `ACTIVE` last edge, stop | `div_q` | CS hold uses the current frame's `DIV`. |
| `CS_HOLD` terminal | 0 | CS deasserts. |

A `CLK_DIV` write during a frame updates `cfg_div` but not `div_q`; the current
frame keeps its latched `DIV`. A write at a boundary with `continue` is visible
to the next frame through `div_eff`.

---

## 5. APB side: no FSM

The APB side is a zero-wait combinational/registered slave. There is no APB
state machine because:

1. `PREADY` is tied high, so every access phase is exactly one `PCLK` cycle.
2. There is no error response; `PSLVERR` is tied low.
3. The only sequencing is the APB master's setup/access phases, which the
   slave observes directly.

The APB control equations are:

```text
PREADY       = 1'b1
PSLVERR      = 1'b0
word_addr    = PADDR[11:2]
addr_aligned = (PADDR[1:0] == 2'b00)
addr_hit     = addr_aligned && (word_addr <= 10'd8)
apb_access   = PSEL && PENABLE && PREADY
apb_write    = apb_access && PWRITE  && addr_hit
apb_read     = apb_access && !PWRITE && addr_hit
```

The side-effect strobes and the `PRDATA` mux are defined in `microarch.md`
section 5. The same-cycle arbitration table is in `microarch.md` section 5.5 and
is repeated in section 8 below.

If a future change introduces APB wait states or `PSLVERR`, that is an interface
change and returns to G1. Do not add an APB FSM in S5.

---

## 6. FIFO control: no FSM

The FIFO has no state machine. Its control is a set of counters and qualified
enables:

```text
push_ok    = rst_sync_n && push && (level_q != 16)
pop_ok     = rst_sync_n && pop  && (level_q != 0)
level_next = level_q + push_ok - pop_ok          // 5 bits
full       = (level_q == 16)
empty      = (level_q == 0)
wr_ptr_next = push_ok ? (wr_ptr + 4'd1) : wr_ptr
rd_ptr_next = pop_ok  ? (rd_ptr + 4'd1) : rd_ptr
rdata      = mem[rd_ptr]                          // combinational
```

Reset: `level_q = 0`, `wr_ptr = 0`, `rd_ptr = 0`, `mem[*] = 0`.

There is no flush, no error state, and no retry. Overflow and underflow are
handled by the qualification:

- A push when full is rejected; `TX_OVF` or `RX_OVF` is generated by the APB
  block.
- A pop when empty is ignored; the `RX_DATA` read returns 0 and sets no flag.

The pre-cycle occupancy policy (S2-A1) is implemented by using `level_q` at the
start of the cycle for both qualifications. There is no bypass.

---

## 7. Interrupt/threshold control: no FSM

The interrupt block is a set of sticky registers and history bits:

```text
w1c_mask      = wr_int_status ? PWDATA[4:0] : 5'h0
set_mask      = {rx_ovf_set, tx_ovf_set, tx_done_set,
                 rx_thresh_set, tx_thresh_set}
int_status_q <= (int_status_q & ~w1c_mask) | set_mask
spi_irq       = |(int_status_q & int_en_q)
```

Threshold history:

```text
tx_cond_pre   = wr_tx_thresh ? (tx_level <= PWDATA[4:0]) : tx_low_prev_q
tx_cond_next  = (tx_level_next <= tx_thresh_eff)
tx_thresh_set = tx_pop_ok && tx_cond_next && !tx_cond_pre
tx_low_prev_q <= tx_cond_next

rx_cond_pre   = wr_rx_thresh ? (rx_level >= PWDATA[4:0]) : rx_high_prev_q
rx_cond_next  = (rx_level_next >= rx_thresh_eff)
rx_thresh_set = rx_push_ok && rx_cond_next && !rx_cond_pre
rx_high_prev_q <= rx_cond_next
```

Reset: `int_status_q = 0`, `int_en_q = 0`, `tx_thresh_q = 0`,
`rx_thresh_q = 1`, `tx_low_prev_q = 1`, `rx_high_prev_q = 0`.

There is no FSM: each flag is a single register with a next-state equation. The
set priority is algebraic (`| set` after the W1C mask), not a state.

---

## 8. Same-cycle arbitration summary

This table is normative and matches `microarch.md` section 5.5. G2 must approve
it (G2-R1 in `microarch.md`).

| Case | Ordering |
|---|---|
| `CTRL` write at a frame boundary | APB wins: the engine uses `PWDATA[3:0]` for the frame starting in that cycle. `ENABLE` 1->0 prevents it; 0->1 permits it; `MODE`/`LOOPBACK` applies to it. |
| `CLK_DIV` write at a boundary | APB wins: `div_eff` is loaded for the next frame's first half-period. |
| `TX_DATA` write at an ACTIVE boundary | The push is applied, but the frame-boundary TX-available decision uses the pre-cycle `tx_empty`. An empty FIFO does not start a frame in that cycle; the burst ends and restarts after `CS_HOLD`. |
| `RX_DATA` read at a frame completion | The read returns the pre-cycle head and pops it. The RX push uses the pre-cycle `rx_full`; if full, the byte is discarded and `RX_OVF` sets even though a pop occurs. |
| `INT_STATUS` W1C at a set event | Set wins: `next = (current & ~w1c) | set`. |
| Threshold write at a FIFO event | New threshold is used; history is rebased to the pre-cycle condition under the new threshold. A simultaneous pop/push may still set the flag on a genuine false-to-true transition; the write alone never sets it. |
| `INT_EN` write at a set event | The flag sets regardless. `spi_irq` uses the registered enable; the new enable is visible after the edge. |
| `STATUS`/`INT_STATUS` read at an event | Returns the pre-edge value; the event is visible after the edge. |

---

## 9. Assertions and formal properties for the FSMs/control

S4/S6 should implement these against the stable signal names in
`microarch.md` section 11.2.

### 9.1 Frame FSM assertions

1. `state` is always one of `IDLE`, `ACTIVE`, `CS_HOLD` after reset.
2. `state == 2'b11` is never asserted; if it is, the next state is `IDLE`.
3. `spi_cs_n == (state == IDLE)`.
4. `busy == (state != IDLE)`.
5. In `ACTIVE`, `half_edge` increments by 1 on every `half_tick` and wraps
   15 -> 0.
6. `div_cnt` is 0 only at a tick; after a tick it reloads to `div_q` or
   `div_eff`.
7. `tx_pop` is asserted only at an `IDLE` frame start or an `ACTIVE`
   continuing boundary, and only when `!tx_empty`.
8. `frame_complete` is asserted only when `state == ACTIVE && half_tick &&
   half_edge == 15`.
9. `CS_HOLD` is entered only from `ACTIVE` at `frame_complete`.
10. `CS_HOLD -> IDLE` occurs only when `half_tick_h`.
11. No `CS_HOLD -> ACTIVE` transition.
12. Reset: `state == IDLE`, `cs_n_q == 1`, `mosi_q == 0`, `sclk_q == 0` while
    `rst_sync_n` is low.

### 9.2 SCLK/CS assertions

1. CS asserts at least `(DIV+1)` cycles before the first SCLK edge.
2. CS deasserts no earlier than `(DIV+1)` cycles after the last SCLK edge.
3. Exactly 16 SCLK edges per frame.
4. In a CS-low burst, the gap between the last edge of a frame and the first
   edge of the next is `(DIV_new+1)` cycles.
5. `spi_mosi` changes only on shift/drive edges, plus the CPHA=0 frame-start
   drive and the CPHA=1 edge-0 drive. It is stable on sample edges.
6. `spi_sclk` idles at `cfg_mode[1]` in `IDLE`.
7. No SCLK edge while `state == IDLE`.

### 9.3 FIFO/control assertions

1. `level_q` is always 0..16.
2. `level_next == level_q + push_ok - pop_ok`.
3. `push_ok` implies `!full`; `pop_ok` implies `!empty`.
4. A simultaneous push/pop never addresses the same `mem` entry.
5. `rdata` is stable when no pop occurs.
6. `STATUS` levels equal `level_q`.

### 9.4 Interrupt assertions

1. `int_status_q` next state equals `(current & ~w1c) | set`.
2. `spi_irq == |(int_status_q & int_en_q)`.
3. `TX_DONE` sets exactly at `frame_complete`.
4. `RX_OVF` sets exactly at `frame_complete && !rx_push_ok`.
5. `TX_OVF` sets exactly at `tx_push && !tx_push_ok`.
6. Threshold flags set only on a qualifying pop/push false-to-true transition.
7. A threshold write alone never sets a threshold flag.
8. `INT_STATUS` read does not change the flags.

---

## 10. FSM/control requirement trace

| F | FSM/control element | Hook |
|---|---|---|
| F-008 | Reset synchronizer, async-clear state | VH-06 |
| F-009 | Reset values in state/registers/FIFOs | VH-06 |
| F-010 | Reset abort: no `frame_complete` in reset | VH-06 |
| F-011 | `IDLE` start condition | VH-06 |
| F-012 | Single clock, no generated clock | VH-13 |
| F-013 | `div_cnt` load/tick equations | VH-07 |
| F-014 | IDLE SCLK mux, CS_HOLD level | VH-08 |
| F-015 | Config latch at frame start | VH-08 |
| F-016 | `start` + 16 edges | VH-09 |
| F-017 | `tx_shift`/`rx_shift` MSB-first | VH-09 |
| F-018 | `is_sample = (half_edge[0] == CPHA)` | VH-08 |
| F-019 | `mosi_q` drive/shift rules | VH-04 |
| F-020 | `rx_shift` sample rules | VH-04 |
| F-021 | `miso_sel` loopback mux | VH-05 |
| F-022 | `continue`/`CS_HOLD` equations | VH-09 |
| F-023 | `busy = state != IDLE` | VH-03 |
| F-024 | `enable_eff` at boundary | VH-10 |
| F-025 | `!tx_empty` at boundary | VH-10 |
| F-026 | Latched config stable | VH-08 |
| F-027 | FIFO level/pointers | VH-03 |
| F-028 | `push_ok`/`TX_OVF` | VH-11 |
| F-029 | `pop_ok`/empty read | VH-11 |
| F-030 | `frame_complete` push/discard | VH-11 |
| F-031 | STATUS assembly | VH-03 |
| F-034 | Sticky flags | VH-12 |
| F-035 | Threshold history | VH-12 |
| F-036 | `frame_complete` -> `TX_DONE` | VH-12 |
| F-037 | OVF event equations | VH-12 |
| F-038 | W1C set priority | VH-12 |
| F-039 | `INT_EN` mask | VH-12 |
| F-040 | IRQ OR | VH-12 |
| F-041 | History rebase | VH-12 |
| F-042 | Start gated by enable | VH-10 |
| F-043 | DIV=0 half-period, 16 edges | VH-07 |
| F-044 | FIFO qualification | VH-11 |

The remaining requirements (F-001..F-007, F-032, F-033, F-045..F-048) are
mapped in `microarch.md` section 12; they are not FSM-specific. No requirement
is orphaned.
