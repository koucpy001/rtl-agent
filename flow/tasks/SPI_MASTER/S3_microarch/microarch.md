# Microarchitecture: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S3_microarch` |
| Owner | `microarchitect` |
| Status | Ready for G2 review |
| Gate | `G2` |
| Inputs | `../task.yaml`, `../gates.yaml`, `../S1_spec/spec.md`, `../S1_spec/regmap.yaml`, `../S1_spec/model.py`, `../S1_spec/open_questions.md`, `../S2_arch/architecture.md`, `../S2_arch/decision.md`, `../S2_arch/perf_model.py` |
| Architecture | S2 Option A: one 8-bit frame engine + two circular flop-based 16x8 FIFOs |
| Interface/register change | None. The G1 pin list, register map, and F-001..F-048 are unchanged. |
| RTL in this document | None. This is an implementation contract for S5. |

This document implements S2 Option A. It partitions the block into datapath,
control, and storage, fixes every internal interface, fixes the APB/FIFO/engine
behaviour, and traces every frozen requirement to a module and a verification
hook. `fsm.md` contains the state machines and the exact SCLK edge table.
`timing.md` contains the timing estimate. `coding_plan.md` contains the S5 file
plan and coding rules.

---

## 1. Scope and invariants

### 1.1 What this document freezes

1. Module partition and module interfaces.
2. APB3 decode, register side effects, and `PRDATA` structure.
3. FIFO structure, depth, pointers, level counters, and same-cycle policy.
4. Frame engine structure, counter reload rules, CS/SCLK/MOSI generation.
5. Interrupt flag, threshold history, W1C, and IRQ equations.
6. Reset strategy and reset values.
7. Verification hooks for S4/S6.
8. The `F-001`..`F-048` trace.

### 1.2 Invariants carried from G1 and S2

| ID | Invariant | Source |
|---|---|---|
| INV-01 | One clock domain: `PCLK`, 50 MHz target. `spi_sclk` is a generated output, not a clock. | F-012, F-048, task.yaml |
| INV-02 | `PRESETn` active-low, asynchronous assertion, synchronous deassertion. | F-008, task.yaml |
| INV-03 | APB3 slave, 32-bit data, 12-bit byte address, `PREADY = 1`, `PSLVERR = 0`, zero wait states. | F-001..F-003 |
| INV-04 | TX and RX FIFOs are 16 entries x 8 bits, circular, flop-based, 4-bit pointers, 5-bit exact level, full/empty flags. | F-027, F-031 |
| INV-05 | Same-cycle FIFO push/pop uses pre-cycle occupancy (S2-A1). No push/pop bypass. | S2-A1 |
| INV-06 | Frame engine: one 8-bit TX shift register, one 8-bit RX shift register, one 16-bit half-period counter, one 4-bit half-edge counter. | S2 Option A |
| INV-07 | `MODE`, `DIV`, and `LOOPBACK` are latched at frame start. A `DIV` change takes effect at the next frame's first half-period. | F-015, F-026, S2-A2 |
| INV-08 | CS stays low across a back-to-back burst, with exactly one half-period between the last edge of a frame and the first edge of the next frame. | F-022 |
| INV-09 | Loopback is an internal mux at the RX sampler from `spi_mosi`; `spi_mosi` still drives the pin. | F-021, S2 |
| INV-10 | Interrupt flags are sticky W1C; set wins over clear; threshold flags are edge-triggered by a false-to-true history transition; `spi_irq = |(INT_STATUS & INT_EN)`. | F-034..F-041 |
| INV-11 | No interface or register-map change. A conflict must return to G1, not be silently changed. | G1 contract |

### 1.3 Module naming

| ID | Module | File | Category | Responsibility |
|---|---|---|---|---|
| M1 | `spi_master_top` | `rtl/core/spi_master_top.sv` | Integration | Top-level ports, reset synchronizer instantiation, FIFO x2, register file, engine wiring, output assignment. |
| M2 | `spi_apb_regs` | `rtl/core/spi_apb_regs.sv` | Control + datapath + storage | APB3 decode, register file, `PRDATA` mux, side-effect strobes, interrupt/threshold block. |
| M3 | `spi_fifo` | `rtl/core/spi_fifo.sv` | Storage + datapath | 16x8 circular flop FIFO: pointers, exact level, push/pop qualification, combinational read. Instantiated twice (TX, RX). |
| M4 | `spi_engine` | `rtl/core/spi_engine.sv` | Control + datapath + storage | Frame FSM, half-period counter, half-edge counter, TX/RX shift registers, latched config, SCLK/CS/MOSI, loopback mux. |
| M5 | `spi_reset_sync` | `rtl/core/spi_reset_sync.sv` | Storage | Two-flop reset synchronizer, async assert from `PRESETn`, sync deassert to `PCLK`. |

`spi_fifo` is a single RTL module instantiated twice. The TX and RX instances
are identical; only the push/pop wiring differs. There is no separate FIFO
control FSM and no APB FSM.

---

## 2. Block diagram

```text
                         +------------------------------------------------------+
 PCLK ------------------>| spi_reset_sync                                       |
 PRESETn -------------->|  async assert / sync deassert                        |
                         |  rst_sync_n --------------------------------------+  |
                         +---------------------------------------------------|--+
                                                                             |
 APB3 slave port          +------------------------------------------------+ |
 PADDR[11:0] ------------>| spi_apb_regs                                   | |
 PSEL ------------------->|  address decode (word_addr, aligned, hit)      | |
 PENABLE ---------------->|  register file: CTRL CLK_DIV STATUS INT_EN     | |
 PWRITE ----------------->|                  INT_STATUS TX_THRESH RX_THRESH | |
 PWDATA[31:0] ----------->|  side-effect strobes                            | |
 <----------- PRDATA[31:0]|  PRDATA mux (reg mux + RX FIFO 16:1 mux)       | |
 <----------- PREADY (=1) |  interrupt/threshold block                     | |
 <----------- PSLVERR (=0)|                                                | |
                         +--+----------------+----------------+-----------+--+
                            | tx_push        | rx_pop         | cfg_enable
                            | tx_push_data   |                | cfg_mode
                            |                |                | cfg_loopback
                            |                |                | cfg_div
                    +-------v------+  +------v-------+        | apb_ctrl_wr
                    | spi_fifo TX  |  | spi_fifo RX  |        | apb_div_wr
                    | 16 x 8       |  | 16 x 8       |        |
                    | circular     |  | circular     |        |
                    | wr/rd ptr    |  | wr/rd ptr    |        |
                    | 5-bit level  |  | 5-bit level  |        |
                    +-------+------+  +------^-------+        |
                            | tx_rdata       | rx_push_data   |
                            | tx_empty       | frame_complete |
                    +-------v----------------+---------------+--------+
                    | spi_engine                                      |
                    |  state: IDLE / ACTIVE / CS_HOLD                 |
                    |  div_cnt[15:0]  half_edge[3:0]                 |
                    |  tx_shift[7:0]  rx_shift[7:0]                  |
                    |  mode_q[1:0]    div_q[15:0]   loopback_q       |
                    |  sclk_q         mosi_q        cs_n_q            |
                    |  loopback mux:  rx sampler input =             |
                    |      loopback_q ? mosi_q : spi_miso            |
                    +---+----------------+----------------+-----------+
                        |                |                |
                    spi_sclk          spi_cs_n         spi_mosi
                        |                |                |
                        |                |                +--> external pin
                        |                |                +--> internal loopback
                        |                |
                        +----------------+---- spi_miso (input)
```

### 2.1 Datapath / control / storage split

| Category | Contents |
|---|---|
| Datapath | APB `PRDATA` mux; FIFO read mux and write data path; TX/RX shift registers; SCLK toggle and output mux; MOSI output register; 16-bit half-period counter; 4-bit half-edge counter; 5-bit FIFO level adders; 5-bit threshold comparators. |
| Control | APB address decode and side-effect strobes; frame FSM next-state logic; frame-start/boundary decision; FIFO `push_ok`/`pop_ok` qualification; `tx_shift_en`, `is_sample`, `is_shift`; config-latch enables; W1C/set arbitration; reset sequencing. |
| Storage | APB register file (`CTRL`, `CLK_DIV`, `INT_EN`, `INT_STATUS`, `TX_THRESH`, `RX_THRESH`); FIFO arrays, pointers, level counters (x2); engine state, counters, shift registers, latched config; threshold history bits; reset synchronizer flops. |

### 2.2 No extra pipeline stage

There is no pipeline register between the APB, the FIFOs, and the engine. Every
operation completes in one `PCLK` cycle. The FIFO read is combinational, so the
zero-wait APB read and the frame-boundary TX load are single-cycle operations.
The timing budget in `timing.md` shows that this closes at 50 MHz with margin.

---

## 3. Top-level interface

The top-level port list is frozen by G1 Table 2.1. It is repeated here so S5
does not invent ports.

| Signal | Direction | Width | Clock/reset domain | Reset value | Description |
|---|---|---:|---|---|---|
| `PCLK` | input | 1 | clock | n/a | System clock, 50 MHz target. |
| `PRESETn` | input | 1 | async assert, sync deassert to `PCLK` | n/a | Active-low reset. |
| `PADDR` | input | 12 | `PCLK` | n/a | APB3 byte address; valid accesses have `PADDR[1:0] = 00`. |
| `PSEL` | input | 1 | `PCLK` | n/a | APB3 select. |
| `PENABLE` | input | 1 | `PCLK` | n/a | APB3 enable. |
| `PWRITE` | input | 1 | `PCLK` | n/a | 1 = write, 0 = read. |
| `PWDATA` | input | 32 | `PCLK` | n/a | APB3 write data. |
| `PRDATA` | output | 32 | `PCLK` | `0x0000_0000` | APB3 read data, valid in the access phase. |
| `PREADY` | output | 1 | `PCLK` | `1` | Tied high; zero wait states. |
| `PSLVERR` | output | 1 | `PCLK` | `0` | Tied low. |
| `spi_sclk` | output | 1 | generated from `PCLK` | `0` | SPI serial clock; not a clock. |
| `spi_cs_n` | output | 1 | `PCLK` | `1` | Active-low chip select. |
| `spi_mosi` | output | 1 | `PCLK` | `0` | SPI master data output. |
| `spi_miso` | input | 1 | sampled by `PCLK` | n/a | SPI master data input; no synchronizer. |
| `spi_irq` | output | 1 | `PCLK` | `0` | Active-high level interrupt. |

Protocol rules:

1. `PREADY = 1` continuously; a compliant APB3 transfer is one setup cycle plus
   one access cycle.
2. `PSLVERR = 0` continuously; invalid accesses are ignored, not reported.
3. Side effects occur exactly once, at the rising `PCLK` edge ending the access
   phase (`PSEL = 1`, `PENABLE = 1`, `PREADY = 1`). The setup phase has no side
   effect.
4. `spi_sclk`, `spi_cs_n`, `spi_mosi`, and `spi_irq` are the only SPI-side
   outputs. No new ports are added for test or debug.
5. `spi_miso` is sampled only at the generated SCLK sample edges; it is ignored
   while no frame is active. The external slave must meet the half-period
   window (S1 A2, S2-A3).

---

## 4. Module interfaces

### 4.1 `spi_reset_sync` (M5)

Parameters: `STAGES = 2`.

| Signal | Direction | Width | Reset | Description |
|---|---|---:|---|---|
| `PCLK` | input | 1 | n/a | Clock. |
| `PRESETn` | input | 1 | n/a | Asynchronous active-low reset input. |
| `rst_sync_n` | output | 1 | `0` (asserted) | Synchronized active-low reset; async assert, sync deassert. |

Rules:

- Two flops in series, both with asynchronous clear from `PRESETn`.
- On `PRESETn` assertion, `rst_sync_n` goes low asynchronously (through the flop
  async clear).
- On `PRESETn` deassertion, `rst_sync_n` goes high after two `PCLK` edges
  (plus metastability resolution).
- No combinational logic between the synchronizer stages.
- `rst_sync_n` fans out to every domain flop except the synchronizer flops
  themselves.

### 4.2 `spi_fifo` (M3)

Parameters: `DW = 8`, `DEPTH = 16`, `PTR_W = 4`, `LEVEL_W = 5`.

| Signal | Direction | Width | Reset | Description |
|---|---|---:|---|---|
| `PCLK` | input | 1 | n/a | Clock. |
| `rst_sync_n` | input | 1 | n/a | Synchronized active-low reset. |
| `push` | input | 1 | n/a | Push request; qualified internally. |
| `push_data` | input | `DW` | n/a | Write data. |
| `pop` | input | 1 | n/a | Pop request; qualified internally. |
| `rdata` | output | `DW` | `0` | Combinational read data at `rd_ptr`; array reset to 0. |
| `full` | output | 1 | `0` | `level == DEPTH`. |
| `empty` | output | 1 | `1` | `level == 0`. |
| `level` | output | `LEVEL_W` | `0` | Exact occupancy, 0..DEPTH. |
| `level_next` | output | `LEVEL_W` | n/a | Combinational next occupancy. |
| `push_ok` | output | 1 | `0` | Qualified push (`push && !full && rst_sync_n`). |
| `pop_ok` | output | 1 | `0` | Qualified pop (`pop && !empty && rst_sync_n`). |

Internal/debug signals that S5 must keep named:

| Signal | Width | Description |
|---|---:|---|
| `wr_ptr` | 4 | Write pointer. |
| `rd_ptr` | 4 | Read pointer. |
| `level_q` | 5 | Exact level register. |
| `mem` | 16 x 8 | Register array. |

Rules:

- `push_ok = rst_sync_n && push && (level_q != DEPTH)`.
- `pop_ok = rst_sync_n && pop && (level_q != 0)`.
- `level_next = level_q + push_ok - pop_ok`, evaluated in 5 bits.
- `wr_ptr` increments on `push_ok`; `rd_ptr` increments on `pop_ok`; both wrap
  at 16.
- `rdata = mem[rd_ptr]` continuously; no read latency.
- On `push_ok`, `mem[wr_ptr] <= push_data`.
- Reset: `wr_ptr = 0`, `rd_ptr = 0`, `level_q = 0`, `mem[*] = 0`.
- No flush input. Only reset clears the FIFO (F-032).

### 4.3 `spi_apb_regs` (M2)

Parameters: `ADDR_W = 12`, `DATA_W = 32`, `LEVEL_W = 5`.

| Signal | Direction | Width | Reset | Description |
|---|---|---:|---|---|
| `PCLK` | input | 1 | n/a | Clock. |
| `rst_sync_n` | input | 1 | n/a | Synchronized active-low reset. |
| `PADDR` | input | 12 | n/a | APB byte address. |
| `PSEL` | input | 1 | n/a | APB select. |
| `PENABLE` | input | 1 | n/a | APB enable. |
| `PWRITE` | input | 1 | n/a | APB direction. |
| `PWDATA` | input | 32 | n/a | APB write data. |
| `PRDATA` | output | 32 | `0` | APB read data. |
| `PREADY` | output | 1 | `1` | Tied high. |
| `PSLVERR` | output | 1 | `0` | Tied low. |
| `tx_level` | input | 5 | n/a | TX exact occupancy. |
| `tx_full` | input | 1 | n/a | TX full. |
| `tx_empty` | input | 1 | n/a | TX empty. |
| `tx_push_ok` | input | 1 | n/a | TX qualified push (for TX_OVF). |
| `tx_pop_ok` | input | 1 | n/a | TX qualified pop (for TX_THRESH). |
| `tx_level_next` | input | 5 | n/a | TX next occupancy. |
| `rx_level` | input | 5 | n/a | RX exact occupancy. |
| `rx_full` | input | 1 | n/a | RX full. |
| `rx_empty` | input | 1 | n/a | RX empty. |
| `rx_push_ok` | input | 1 | n/a | RX qualified push (for RX_OVF, RX_THRESH). |
| `rx_level_next` | input | 5 | n/a | RX next occupancy. |
| `rx_rdata` | input | 8 | n/a | RX FIFO head. |
| `frame_complete` | input | 1 | n/a | Last SCLK edge of a frame; RX push and TX_DONE strobe. |
| `busy` | input | 1 | n/a | Engine busy (`state != IDLE`). |
| `cfg_enable` | output | 1 | `0` | Live `CTRL.ENABLE`. |
| `cfg_mode` | output | 2 | `0` | Live `CTRL.MODE`. |
| `cfg_loopback` | output | 1 | `0` | Live `CTRL.LOOPBACK`. |
| `cfg_div` | output | 16 | `0` | Live `CLK_DIV.DIV`. |
| `apb_ctrl_wr` | output | 1 | `0` | `CTRL` write strobe. |
| `apb_ctrl_wdata` | output | 4 | `0` | `PWDATA[3:0]` for same-cycle priority. |
| `apb_div_wr` | output | 1 | `0` | `CLK_DIV` write strobe. |
| `apb_div_wdata` | output | 16 | `0` | `PWDATA[15:0]` for same-cycle priority. |
| `tx_push` | output | 1 | `0` | `TX_DATA` write strobe. |
| `tx_push_data` | output | 8 | `0` | `PWDATA[7:0]`. |
| `rx_pop` | output | 1 | `0` | `RX_DATA` read strobe. |
| `spi_irq` | output | 1 | `0` | Active-high level IRQ. |

Internal/debug signals that S5 must keep named:

| Signal | Width | Description |
|---|---:|---|
| `word_addr` | 10 | `PADDR[11:2]`. |
| `apb_access` | 1 | `PSEL && PENABLE && PREADY`. |
| `apb_write` | 1 | Qualified write: access, `PWRITE`, aligned, hit. |
| `apb_read` | 1 | Qualified read: access, `!PWRITE`, aligned, hit. |
| `int_en_q` | 5 | Interrupt enables. |
| `int_status_q` | 5 | Sticky flags. |
| `tx_thresh_q` | 5 | TX threshold. |
| `rx_thresh_q` | 5 | RX threshold. |
| `tx_low_prev_q` | 1 | TX threshold history. |
| `rx_high_prev_q` | 1 | RX threshold history. |

Rules:

- `PREADY` and `PSLVERR` are continuous assignments; there is no APB FSM.
- All side effects are registered at the access-phase edge. The strobes are
  one-cycle pulses under a compliant APB master (S1 A1).
- `PRDATA` is combinational; there is no registered FIFO read and no wait
  state.
- A read of `RX_DATA` pops the head; a read of any other register has no side
  effect.
- A write to a read-only register or a read of a write-only register has no side
  effect.
- A reserved or unaligned access has no side effect and reads as 0.

### 4.4 `spi_engine` (M4)

Parameters: `DIV_W = 16`, `DATA_W = 8`.

| Signal | Direction | Width | Reset | Description |
|---|---|---:|---|---|
| `PCLK` | input | 1 | n/a | Clock. |
| `rst_sync_n` | input | 1 | n/a | Synchronized active-low reset. |
| `cfg_enable` | input | 1 | n/a | Live `CTRL.ENABLE`. |
| `cfg_mode` | input | 2 | n/a | Live `CTRL.MODE` (`[1]=CPOL`, `[0]=CPHA`). |
| `cfg_loopback` | input | 1 | n/a | Live `CTRL.LOOPBACK`. |
| `cfg_div` | input | 16 | n/a | Live `CLK_DIV.DIV`. |
| `apb_ctrl_wr` | input | 1 | n/a | `CTRL` write strobe for same-cycle priority. |
| `apb_ctrl_wdata` | input | 4 | n/a | `PWDATA[3:0]`. |
| `apb_div_wr` | input | 1 | n/a | `CLK_DIV` write strobe. |
| `apb_div_wdata` | input | 16 | n/a | `PWDATA[15:0]`. |
| `tx_rdata` | input | 8 | n/a | TX FIFO head. |
| `tx_empty` | input | 1 | n/a | TX FIFO empty. |
| `spi_miso` | input | 1 | n/a | MISO input. |
| `spi_sclk` | output | 1 | `0` | Generated SCLK. |
| `spi_cs_n` | output | 1 | `1` | Active-low CS. |
| `spi_mosi` | output | 1 | `0` | MOSI. |
| `busy` | output | 1 | `0` | `state != IDLE`. |
| `tx_pop` | output | 1 | `0` | TX FIFO pop request at frame start/boundary. |
| `frame_complete` | output | 1 | `0` | Last SCLK edge of a frame. |
| `rx_push_data` | output | 8 | `0` | Completed RX byte for the RX FIFO. |

Internal/debug signals that S5 must keep named:

| Signal | Width | Description |
|---|---:|---|
| `state` | 2 | FSM state (`IDLE`, `ACTIVE`, `CS_HOLD`). |
| `div_cnt` | 16 | Half-period down-counter. |
| `div_q` | 16 | Latched DIV for the current frame. |
| `half_edge` | 4 | SCLK edge index 0..15. |
| `tx_shift` | 8 | TX shift register. |
| `rx_shift` | 8 | RX shift register. |
| `mode_q` | 2 | Latched MODE. |
| `loopback_q` | 1 | Latched LOOPBACK. |
| `sclk_q` | 1 | SCLK register in ACTIVE/CS_HOLD. |
| `mosi_q` | 1 | MOSI output register. |
| `cs_n_q` | 1 | Registered CS output. |
| `half_tick` | 1 | Terminal count of `div_cnt` in ACTIVE. |
| `half_tick_hold` | 1 | Terminal count of `div_cnt` in CS_HOLD. |
| `is_sample` | 1 | `half_edge[0] == mode_q[0]`. |
| `is_shift` | 1 | `~is_sample`. |
| `rx_byte_next` | 8 | Combinational completed RX byte at the last edge. |

Rules:

- `spi_cs_n = cs_n_q`; `cs_n_q` follows `(state_next == IDLE)` and is reset to 1.
- `spi_mosi = mosi_q`; `mosi_q` is reset to 0 and forced to 0 in IDLE.
- `spi_sclk = (state == IDLE) ? cfg_mode[1] : sclk_q`.
- The engine is the only source of `tx_pop` and `frame_complete`.
- The engine does not need `rx_full`; the RX FIFO qualifies the push and the
  APB register block generates `RX_OVF` from `frame_complete && !rx_push_ok`.

### 4.5 `spi_master_top` (M1) wiring

| Source | Destination | Signal(s) |
|---|---|---|
| `spi_reset_sync` | all modules | `rst_sync_n` |
| `spi_apb_regs` | TX FIFO | `tx_push`, `tx_push_data` |
| `spi_apb_regs` | RX FIFO | `rx_pop` |
| `spi_apb_regs` | engine | `cfg_enable`, `cfg_mode`, `cfg_loopback`, `cfg_div`, `apb_ctrl_wr`, `apb_ctrl_wdata`, `apb_div_wr`, `apb_div_wdata` |
| TX FIFO | `spi_apb_regs` | `tx_level`, `tx_full`, `tx_empty`, `tx_push_ok`, `tx_pop_ok`, `tx_level_next` |
| RX FIFO | `spi_apb_regs` | `rx_level`, `rx_full`, `rx_empty`, `rx_push_ok`, `rx_level_next`, `rx_rdata` |
| `spi_engine` | TX FIFO | `tx_pop` |
| `spi_engine` | RX FIFO | `frame_complete` (push), `rx_push_data` |
| `spi_engine` | `spi_apb_regs` | `frame_complete`, `busy` |
| TX FIFO | `spi_engine` | `tx_rdata`, `tx_empty` |
| `spi_miso` | `spi_engine` | `spi_miso` |
| `spi_engine` | top outputs | `spi_sclk`, `spi_cs_n`, `spi_mosi` |
| `spi_apb_regs` | top outputs | `PRDATA`, `PREADY`, `PSLVERR`, `spi_irq` |

The top level contains no sequential logic other than the reset synchronizer.
It must not add glue that changes the handshake or the side-effect timing.

---

## 5. APB register file

### 5.1 Decode

```text
PREADY        = 1'b1
PSLVERR       = 1'b0
word_addr     = PADDR[11:2]                      // 10 bits
addr_aligned  = (PADDR[1:0] == 2'b00)
addr_hit      = addr_aligned && (word_addr <= 10'd8)
apb_access    = PSEL && PENABLE && PREADY
apb_write     = apb_access && PWRITE  && addr_hit
apb_read      = apb_access && !PWRITE && addr_hit
```

The implemented word addresses are 0..8:

| Offset | Word | Register |
|---:|---:|---|
| `0x000` | 0 | `CTRL` |
| `0x004` | 1 | `CLK_DIV` |
| `0x008` | 2 | `STATUS` |
| `0x00C` | 3 | `INT_EN` |
| `0x010` | 4 | `INT_STATUS` |
| `0x014` | 5 | `TX_DATA` |
| `0x018` | 6 | `RX_DATA` |
| `0x01C` | 7 | `TX_THRESH` |
| `0x020` | 8 | `RX_THRESH` |
| `0x024`-`0xFFF` | 9..1023 | Reserved: read 0, write ignored. |

`PADDR[11:2]` covers the byte offsets without aliasing. A word address above 8
is reserved. An unaligned access is treated as invalid and has no side effect.

### 5.2 Register behavior

| Offset | Name | Access | Reset | Fields | Write behavior | Read behavior |
|---:|---|---|---:|---|---|---|
| `0x000` | `CTRL` | RW | `0x0000_0000` | `ENABLE[0]`, `MODE[2:1]`, `LOOPBACK[3]` | Writes bits 3:0; reserved ignored. `ENABLE` is sampled at each frame boundary; `MODE`/`LOOPBACK` are latched at frame start. | Returns `{28'h0, LOOPBACK, MODE, ENABLE}`. |
| `0x004` | `CLK_DIV` | RW | `0x0000_0000` | `DIV[15:0]` | Writes bits 15:0; reserved ignored. Takes effect at the next frame start. | Returns `{16'h0, DIV}`. |
| `0x008` | `STATUS` | RO | `0x0000_0014` | `BUSY[0]`, `TX_FULL[1]`, `TX_EMPTY[2]`, `RX_FULL[3]`, `RX_EMPTY[4]`, `TX_LEVEL[9:5]`, `RX_LEVEL[14:10]` | Ignored. | Live combinational status; no side effect. |
| `0x00C` | `INT_EN` | RW | `0x0000_0000` | bits 4:0 | Writes bits 4:0; reserved ignored. | Returns `{27'h0, INT_EN}`. |
| `0x010` | `INT_STATUS` | W1C | `0x0000_0000` | bits 4:0 | Write 1 clears; write 0 leaves unchanged; set wins over clear in the same cycle. | Returns `{27'h0, INT_STATUS}`; read has no side effect. |
| `0x014` | `TX_DATA` | WO | `0x0000_0000` | `DATA[7:0]` | Pushes `DATA[7:0]` when TX is not full; ignored with `TX_OVF` when full. Accepted while `ENABLE = 0`. | Returns 0; no side effect. |
| `0x018` | `RX_DATA` | RO | `0x0000_0000` | `DATA[7:0]` | Ignored. | Pops and returns the oldest byte when non-empty; returns 0 when empty with no flag. |
| `0x01C` | `TX_THRESH` | RW | `0x0000_0000` | `THRESH[4:0]` | Writes bits 4:0. Rebases the threshold history; does not itself set the flag. | Returns `{27'h0, THRESH}`. |
| `0x020` | `RX_THRESH` | RW | `0x0000_0001` | `THRESH[4:0]` | Writes bits 4:0. Rebases the threshold history; does not itself set the flag. | Returns `{27'h0, THRESH}`. |

Status word assembly:

```text
STATUS = {17'h0, RX_LEVEL[4:0], TX_LEVEL[4:0],
          RX_EMPTY, RX_FULL, TX_EMPTY, TX_FULL, BUSY}
```

At reset this is `0x0000_0014` (TX_EMPTY and RX_EMPTY set).

### 5.3 `PRDATA` structure

The read mux is split so the 16:1 FIFO read mux is the only deep path:

```text
sel_rx   = rst_sync_n && apb_read && (word_addr == 6) && !rx_empty
sel_reg  = rst_sync_n && apb_read && ((word_addr != 6) || rx_empty)
rx_word  = {24'h0, rx_rdata}

regfile_rdata =
    word 0: {28'h0, cfg_loopback, cfg_mode, cfg_enable}
    word 1: {16'h0, cfg_div}
    word 2: STATUS
    word 3: {27'h0, int_en_q}
    word 4: {27'h0, int_status_q}
    word 5: 32'h0                      // TX_DATA is write-only
    word 6: 32'h0                      // RX_DATA is handled by sel_rx
    word 7: {27'h0, tx_thresh_q}
    word 8: {27'h0, rx_thresh_q}
    default: 32'h0

PRDATA = sel_rx ? rx_word : (sel_reg ? regfile_rdata : 32'h0)
```

- `sel_rx` and `sel_reg` are never both 1.
- During reset (`rst_sync_n = 0`), both selects are 0 and `PRDATA = 0`; this
  meets the F-009 reset-value table.
- For an empty `RX_DATA` read, `sel_rx = 0` and `sel_reg = 1`; the word-6 case
  returns 0, so the read returns 0 and no pop occurs.
- For a reserved or unaligned access, `apb_read = 0`; both selects are 0 and
  `PRDATA = 0`.
- For a write access, `apb_read = 0`; `PRDATA = 0`.
- The RX path is: `rx_rdata` -> 16:1 mux (4 LUT4 levels) -> final 2:1 select
  (1 level) = 5 levels. The address/empty select is parallel to the data path.

### 5.4 Side-effect strobes

| Strobe | Equation | Action |
|---|---|---|
| `wr_ctrl` | `apb_write && word_addr == 0` | Update `cfg_enable`, `cfg_mode`, `cfg_loopback`. |
| `wr_clk_div` | `apb_write && word_addr == 1` | Update `cfg_div`. |
| `wr_int_en` | `apb_write && word_addr == 3` | Update `int_en_q`. |
| `wr_int_status` | `apb_write && word_addr == 4` | W1C clear mask `PWDATA[4:0]`. |
| `wr_tx_data` | `apb_write && word_addr == 5` | `tx_push`, `tx_push_data = PWDATA[7:0]`. |
| `wr_tx_thresh` | `apb_write && word_addr == 7` | Update `tx_thresh_q`. |
| `wr_rx_thresh` | `apb_write && word_addr == 8` | Update `rx_thresh_q`. |
| `rd_rx_data` | `apb_read && word_addr == 6` | `rx_pop`. |

`STATUS` and `RX_DATA` have no write strobe. `TX_DATA` has no read strobe.
Reserved words have neither.

### 5.5 Same-cycle arbitration (S2-A7) — G2 review item

G1 does not specify the ordering when an APB access and a frame boundary occur
in the same `PCLK` cycle. S3 defines the following deterministic policy,
consistent with S2-A7 and the S1 model's API ordering:

| Cycle case | Policy |
|---|---|
| `CTRL` write at an IDLE start or ACTIVE boundary | The engine uses `PWDATA[3:0]` as the effective `ENABLE`/`MODE`/`LOOPBACK` for the frame starting in that cycle. A 1-to-0 `ENABLE` prevents the frame; a 0-to-1 `ENABLE` can start it; a `MODE`/`LOOPBACK` change applies to that frame. The register file also updates at the same edge. |
| `CLK_DIV` write at a boundary | The next frame's first half-period uses `PWDATA[15:0]`. The current frame's `div_q` is not changed. |
| `TX_DATA` write at an ACTIVE boundary | The push is applied to the FIFO, but the frame-boundary TX-availability check uses the pre-cycle `tx_empty`. If the FIFO was empty, the push does not start a frame in that cycle; the burst ends (CS_HOLD) and the next burst starts after the hold. This extends S2-A1's pre-cycle occupancy rule. |
| `RX_DATA` read at a frame completion | The read returns the pre-cycle head and pops it. The RX push is qualified by the pre-cycle `rx_full`: if full, the byte is discarded and `RX_OVF` sets even though a pop occurs. |
| `INT_STATUS` write at a set event | `next = (current & ~w1c) | set`; the set event wins. |
| `TX_THRESH`/`RX_THRESH` write at a FIFO event | The new threshold is used for the comparison; the history is rebased to the pre-cycle condition under the new threshold. A simultaneous pop/push may still set the flag if it makes a false-to-true transition under the new threshold; the write alone never sets it. |
| `INT_EN` write at a set event | The flag sets regardless of the enable. `spi_irq` is combinational from the registered flags and enables; the new enable is visible in the cycle after the write edge. |
| `STATUS`/`INT_STATUS` read at an event | The read returns the pre-edge register value. The event is visible in the cycle after the edge. This is normal synchronous-register behavior. |
| `CTRL` write that changes CPOL at an ACTIVE boundary | The next frame continues with the new CPOL. The SCLK idle level changes at the boundary, one half-period before the new first edge. This is a software-sequencing hazard; Q11 expects MODE changes while `BUSY = 0`. See section 7.6 and the G2 review items. |

These policies are microarchitecture decisions, not G1 changes. G2 must approve
them. S4/S6 must not rely on any other same-cycle ordering.

### 5.6 APB access during reset

- All register flops are asynchronously cleared while `rst_sync_n` is low.
- A write during reset has no effect; a read returns 0.
- `PREADY` remains 1 and `PSLVERR` remains 0.
- A reset that asserts during an access terminates it without a committed side
  effect. The APB master must retry after reset (S1 Q7).

---

## 6. FIFO structure

### 6.1 Sizing and depth rationale

Both FIFOs are fixed at 16 entries x 8 bits by F-027. The sizing is not a
convenience choice:

- At `DIV = 0`, one byte is consumed/produced every 16 `PCLK` cycles. A
  16-entry FIFO gives 16 x 16 = 256 `PCLK` = 5.12 us of service slack at
  50 MHz.
- The S2 16-byte burst trace fills TX from 16 to 0 and RX from 0 to 16 at the
  same frame boundary. A 17th unread completion is the first `RX_OVF`; a 17th
  push at the start is the first `TX_OVF`.
- The depth is frozen by G1; S3 cannot resize it. The architecture makes the
  16-frame margin usable by keeping the half-period counter continuous.

### 6.2 Pointers, level, and flags

| Item | Equation |
|---|---|
| `push_ok` | `rst_sync_n && push && (level_q != 16)` |
| `pop_ok` | `rst_sync_n && pop && (level_q != 0)` |
| `level_next` | `level_q + push_ok - pop_ok` (5 bits) |
| `full` | `level_q == 16` |
| `empty` | `level_q == 0` |
| `wr_ptr_next` | `push_ok ? wr_ptr + 4'd1 : wr_ptr` |
| `rd_ptr_next` | `pop_ok ? rd_ptr + 4'd1 : rd_ptr` |
| `rdata` | `mem[rd_ptr]` (combinational) |

### 6.3 Same-cycle push/pop policy (S2-A1)

- The FIFO uses the occupancy at the start of the cycle for both qualifications.
- A push into a FIFO that is full at the start of the cycle is rejected even if
  a pop occurs in the same cycle.
- A pop from a FIFO that is empty at the start of the cycle is ignored even if
  a push occurs in the same cycle.
- Simultaneous push and pop are supported for `1 <= level <= 15`: both pointers
  move, the level is unchanged.
- There is no push/pop bypass. A byte pushed in a cycle is not visible to a pop
  in that cycle.

### 6.4 Overflow and underflow behavior

| Event | Condition | Data effect | Flag |
|---|---|---|---|
| TX push overflow | `tx_push && (tx_level == 16)` | Write rejected; FIFO unchanged. | `INT_STATUS.TX_OVF` sets. |
| RX push overflow | `frame_complete && (rx_level == 16)` | Received byte discarded; FIFO unchanged; frame still completes. | `INT_STATUS.RX_OVF` sets; `INT_STATUS.TX_DONE` also sets. |
| RX pop underflow | `rd_rx_data && (rx_level == 0)` | Returns 0; FIFO unchanged. | None. |
| TX pop underflow | Cannot occur: `tx_pop` is asserted only when `!tx_empty`. | n/a | n/a |

### 6.5 Read-during-write safety

For a 16-entry circular FIFO, `wr_ptr == rd_ptr` exactly when the level is 0 or
16. At level 0, `pop_ok = 0`; at level 16, `push_ok = 0`. Therefore a
simultaneous qualified push and pop never addresses the same memory entry. No
read-during-write bypass or priority mux is needed. This invariant is a formal
target (`VH-14`).

### 6.6 FIFO reset

- Pointers and level reset to 0; `empty = 1`, `full = 0`.
- The data arrays are also reset to 0. S2-A5 allowed leaving them unreset; S3
  chooses to reset them so simulation and formal see deterministic data and no
  X on `rdata` before the first write. The flop count is unchanged; the cost is
  reset routing to 256 flops, which is acceptable at 50 MHz.
- There is no flush input. `ENABLE = 0` does not clear either FIFO (F-032).

### 6.7 Thresholds

The FIFO module is threshold-agnostic. The 5-bit comparators live in
`spi_apb_regs` because they use the `TX_THRESH`/`RX_THRESH` registers:

- TX condition: `tx_level <= tx_thresh`.
- RX condition: `rx_level >= rx_thresh`.
- Values 0..31 are legal. `TX_THRESH >= 16` makes the TX condition permanently
  true; `RX_THRESH >= 17` makes the RX condition permanently false.
- The flags are edge-triggered by a false-to-true transition with a qualifying
  pop (TX) or push (RX), not level-sensitive.
- A threshold write rebases the history bit but never sets the flag by itself.

The detailed equations are in section 8 and in `fsm.md`.

---

## 7. Frame engine structure

### 7.1 State and counters

The engine has three legal states (`IDLE`, `ACTIVE`, `CS_HOLD`) and one illegal
2-bit encoding that recovers to `IDLE`. The full state table is in `fsm.md`.

| Register | Width | Reset | Function |
|---|---:|---:|---|
| `state` | 2 | `IDLE` | Control state. |
| `div_cnt` | 16 | 0 | Half-period down-counter. |
| `div_q` | 16 | 0 | Latched `DIV` for the current frame. |
| `half_edge` | 4 | 0 | SCLK edge index 0..15. |
| `tx_shift` | 8 | 0 | TX shift register, MSB first. |
| `rx_shift` | 8 | 0 | RX shift register, MSB first. |
| `mode_q` | 2 | 0 | Latched `MODE` (`[1]=CPOL`, `[0]=CPHA`). |
| `loopback_q` | 1 | 0 | Latched `LOOPBACK`. |
| `sclk_q` | 1 | 0 | SCLK level in ACTIVE/CS_HOLD. |
| `mosi_q` | 1 | 0 | MOSI output. |
| `cs_n_q` | 1 | 1 | Registered CS output. |

### 7.2 Half-period counter

`div_cnt` is a 16-bit down-counter. At every frame start (IDLE start or ACTIVE
boundary continue) it is loaded with the effective `DIV`. It decrements on each
`PCLK`; `half_tick` is asserted when it is 0. The load takes priority over the
tick, so the first tick after a frame start is `(DIV + 1)` cycles later. This
gives:

- SCLK half-period = `(DIV + 1)` `PCLK` cycles.
- SCLK frequency = `f_pclk / (2 * (DIV + 1))`.
- `DIV = 0` gives a half-period of 1 cycle and `f_pclk / 2`.
- `DIV = 65535` gives a half-period of 65536 cycles; the 16-bit counter covers
  it because the terminal count is 0 and the reload value is `DIV`.

At an ACTIVE frame boundary, the counter is reloaded with the new frame's
effective `DIV`. At a non-continuing boundary it is reloaded with the current
frame's `div_q` for the CS-hold timer. The CS hold is therefore exactly one
half-period of the frame that just ended.

### 7.3 Half-edge counter and edge decode

`half_edge` counts 0..15 and wraps. `bit_index = half_edge[3:1]`; edges 0/1
belong to bit 7, edges 2/3 to bit 6, ..., edges 14/15 to bit 0.

```text
is_sample = (half_edge[0] == mode_q[0])
is_shift  = ~is_sample
```

For `CPHA = 0`, even edges are sample edges and odd edges are shift edges. For
`CPHA = 1`, even edges are shift edges and odd edges are sample edges. The
detailed edge table is in `fsm.md`.

### 7.4 TX path and MOSI

- At frame start, `tx_shift` is loaded with the TX FIFO head (`tx_rdata`) and
  `tx_pop` is asserted. This is the only TX pop in the engine.
- `tx_shift` shifts left on shift edges, except:
  - `CPHA = 1`, `half_edge = 0`: the first leading edge drives the already
    loaded first bit; no shift.
  - `CPHA = 0`, `half_edge = 15`: the last trailing edge is after the last
    sample; no shift.
- `mosi_q` is loaded with the first bit at frame start for `CPHA = 0`, and at
  the first leading edge (edge 0) for `CPHA = 1`. On subsequent shift edges it
  is loaded with the next bit. It holds through non-shift edges.
- `spi_mosi = mosi_q`. In loopback, the RX sampler uses `mosi_q`, which is the
  same value as the output pin.
- In IDLE, `mosi_q` is forced to 0. During CS_HOLD it holds the last value; it
  returns to 0 when the engine enters IDLE.

### 7.5 RX path and MISO

- The RX sampler input is `miso_sel = loopback_q ? mosi_q : spi_miso`.
- On every sample edge, `rx_shift <= {rx_shift[6:0], miso_sel}`.
- `rx_shift` is cleared at frame start. At a continuing boundary it is cleared
  for the new frame; the completed byte is captured combinationally in
  `rx_byte_next` and pushed at the same edge.
- `rx_byte_next = is_sample ? {rx_shift[6:0], miso_sel} : rx_shift`. At the
  last edge (`half_edge = 15`) this is the completed byte for both CPHA values:
  - `CPHA = 0`: the 8th sample was at edge 14; `rx_shift` already holds the
    complete byte.
  - `CPHA = 1`: the 8th sample is at edge 15; `rx_byte_next` includes it.

### 7.6 SCLK, CS, and the idle level

```text
spi_sclk = (state == IDLE) ? cfg_mode[1] : sclk_q
spi_cs_n = cs_n_q
cs_n_q  <= (state_next == IDLE)
```

- At frame start, `sclk_q` is loaded with the effective CPOL.
- On every `half_tick` in ACTIVE, `sclk_q` toggles. At a continuing boundary,
  `sclk_q` is loaded with the next frame's effective CPOL instead; for an
  unchanged CPOL this is identical to the toggle, because 16 edges leave SCLK
  at the old CPOL.
- After 16 edges, SCLK is at the latched CPOL. In CS_HOLD it remains there.
- In IDLE, the output mux selects the live `cfg_mode[1]`, so a MODE write while
  idle changes SCLK immediately at the next `PCLK` edge without a frame.
- If a MODE write changes CPOL at an ACTIVE boundary, the next frame continues
  with the new CPOL and SCLK changes level at the boundary. This is the
  documented G2 hazard: software should change MODE while `BUSY = 0` (Q11).
  Forcing CS high instead would conflict with F-022's CS-low requirement for a
  non-empty burst, so S3 keeps the burst and documents the constraint.

### 7.7 Config latching

At every frame start (IDLE start or ACTIVE boundary continue):

```text
mode_eff     = apb_ctrl_wr ? apb_ctrl_wdata[2:1] : cfg_mode
enable_eff   = apb_ctrl_wr ? apb_ctrl_wdata[0]   : cfg_enable
loopback_eff = apb_ctrl_wr ? apb_ctrl_wdata[3]   : cfg_loopback
div_eff      = apb_div_wr  ? apb_div_wdata        : cfg_div

mode_q     <= mode_eff
div_q      <= div_eff
loopback_q <= loopback_eff
```

During ACTIVE these registers hold. A write during a frame updates the live
`cfg_*` registers but not `mode_q`/`div_q`/`loopback_q`, so the frame in
progress is unchanged (F-026). At the next frame start the new values are
latched. This implements F-015 and S2-A2.

### 7.8 Back-to-back frames and CS hold

- At the last edge (`half_edge = 15`, `half_tick`), the frame completes.
- If `enable_eff && !tx_empty` at the start of that cycle, the engine continues
  in ACTIVE:
  - CS stays low.
  - `half_edge` wraps to 0.
  - `div_cnt` reloads with `div_eff` (the next frame's DIV).
  - `tx_pop` pops the next TX byte; `tx_shift` loads it.
  - The RX byte is pushed and `TX_DONE` sets in the same cycle.
  - The next first edge is exactly one half-period later.
- If not, the engine enters CS_HOLD:
  - CS stays low.
  - `div_cnt` reloads with the current frame's `div_q`.
  - After `(div_q + 1)` cycles, the engine enters IDLE and CS goes high.
  - The CS hold is exactly one half-period after the last SCLK edge.
- A TX push during CS_HOLD does not cancel the pending deassert. The burst
  ends; a new burst starts after IDLE with a fresh CS setup.
- The minimum CS-high time between a completed burst and a new burst is one
  `PCLK` cycle (the IDLE cycle). The next CS setup is a full half-period from
  the new CS assert to the first edge. This is a consequence of F-025; the spec
  does not require a longer CS-high pulse.

### 7.9 BUSY

`busy = (state != IDLE)`. It is 1 in ACTIVE and CS_HOLD (CS low), and 0 in
IDLE (CS high). This matches F-023, which defines BUSY as "a frame is active or
`spi_cs_n` is low". The S1 model deasserts its coarse `busy` at the last sample;
the RTL keeps BUSY=1 through the CS hold. The S1 model also updates its
`sclk_idle_level` to the live CPOL at the last sample, while the RTL keeps the
latched CPOL through CS_HOLD and switches to the live CPOL at CS deassert. S6
must use the F-023 definition and the waveform checker, not the model's coarse
`busy`/`cs_n`/`sclk_idle_level` fields, during CS_HOLD.

### 7.10 Reset and abort

- `rst_sync_n` asynchronously clears state to IDLE, `cs_n_q` to 1, `sclk_q` to
  0, `mosi_q` to 0, counters and shift registers to 0, `mode_q`/`div_q`/
  `loopback_q` to 0.
- A frame in progress aborts immediately: CS goes high, SCLK returns to 0
  (reset CPOL), MOSI goes to 0.
- No RX push occurs and `TX_DONE` is not set for the aborted frame, because
  `frame_complete` is not asserted when the state is reset.
- After reset deassertion the engine is idle; it starts only when
  `cfg_enable = 1` and the TX FIFO is non-empty.

---

## 8. Interrupt and threshold block

### 8.1 Flags and enables

| Bit | Flag | Set event | Clear |
|---:|---|---|---|
| 0 | `TX_THRESH` | TX pop makes `TX_LEVEL <= TX_THRESH` go false-to-true. | W1C or reset. |
| 1 | `RX_THRESH` | RX push makes `RX_LEVEL >= RX_THRESH` go false-to-true. | W1C or reset. |
| 2 | `TX_DONE` | `frame_complete` (last SCLK edge). | W1C or reset. |
| 3 | `TX_OVF` | `tx_push && !tx_push_ok` (TX full). | W1C or reset. |
| 4 | `RX_OVF` | `frame_complete && !rx_push_ok` (RX full). | W1C or reset. |

`INT_EN` is a 5-bit register with the same bit order. It masks only
`spi_irq`; it never masks the flags.

### 8.2 W1C and set priority

```text
w1c_mask       = wr_int_status ? PWDATA[4:0] : 5'h0
set_mask       = {rx_ovf_set, tx_ovf_set, tx_done_set,
                  rx_thresh_set, tx_thresh_set}
int_status_q  <= (int_status_q & ~w1c_mask) | set_mask
spi_irq        = |(int_status_q & int_en_q)
```

A set event in the same cycle as a W1C write leaves the flag set. A read of
`INT_STATUS` has no side effect. `spi_irq` is combinational from the registered
flags and enables; a set/clear at a `PCLK` edge is visible on `spi_irq` in the
next cycle.

### 8.3 Threshold history

```text
tx_thresh_eff = wr_tx_thresh ? PWDATA[4:0] : tx_thresh_q
tx_cond_pre   = wr_tx_thresh ? (tx_level <= PWDATA[4:0]) : tx_low_prev_q
tx_cond_next  = (tx_level_next <= tx_thresh_eff)
tx_thresh_set = tx_pop_ok && tx_cond_next && !tx_cond_pre
tx_low_prev_q <= tx_cond_next

rx_thresh_eff = wr_rx_thresh ? PWDATA[4:0] : rx_thresh_q
rx_cond_pre   = wr_rx_thresh ? (rx_level >= PWDATA[4:0]) : rx_high_prev_q
rx_cond_next  = (rx_level_next >= rx_thresh_eff)
rx_thresh_set = rx_push_ok && rx_cond_next && !rx_cond_pre
rx_high_prev_q <= rx_cond_next
```

- Reset: `tx_low_prev_q = 1` (`0 <= 0`), `rx_high_prev_q = 0` (`0 >= 1` false).
- The history updates every cycle, so a push that raises the TX level above the
  threshold, or a pop that lowers the RX level below it, arms the next event.
- A threshold write rebases the history to the pre-cycle level under the new
  threshold. The write alone cannot set the flag; a simultaneous pop/push can
  still set it if it produces a genuine false-to-true transition under the new
  threshold.
- `TX_THRESH >= 16` makes `tx_cond_next` permanently true; the history stays 1
  and no event occurs. `RX_THRESH = 0` makes `rx_cond_next` permanently true;
  no event occurs. `RX_THRESH >= 17` makes `rx_cond_next` permanently false; no
  event occurs.

### 8.4 Event definitions

```text
tx_push      = wr_tx_data
tx_ovf_set   = rst_sync_n && tx_push && !tx_push_ok
tx_done_set  = frame_complete
rx_ovf_set   = frame_complete && !rx_push_ok
```

`TX_OVF` is set on a rejected `TX_DATA` write, including a write at a frame
boundary where the FIFO was full at the start of the cycle even if a pop
occurs. `RX_OVF` is set on a discarded received byte, including a completion at
a boundary where the FIFO was full at the start of the cycle even if an
`RX_DATA` read occurs. These follow S2-A1. The `rst_sync_n` term in
`tx_ovf_set` prevents a reset-time APB write from setting the flag; the other
events are already zero during reset because `frame_complete`, `tx_pop_ok`, and
`rx_push_ok` are zero.

---

## 9. Clock, reset, and CDC

### 9.1 Clock

| Item | Decision |
|---|---|
| Clock | `PCLK`, 50 MHz target, one domain. |
| Generated clock | None. `spi_sclk` is a data output toggled by `PCLK` flops; it is not used as a clock. |
| CDC | None. No data crosses a clock boundary. |
| `spi_miso` | Sampled by a `PCLK` flop at the generated sample edge. No synchronizer. The external slave must meet the half-period setup/hold window (S1 A2, S2-A3). |
| `spi_sclk`/`spi_cs_n`/`spi_mosi` | Outputs of `PCLK` flops (CS is a registered decode of the next state); constrained as output delays, not as a generated clock. |

### 9.2 Reset

| Item | Decision |
|---|---|
| Source/polarity | `PRESETn`, active-low. |
| Assertion | Asynchronous. |
| Deassertion | Synchronous to `PCLK` through `spi_reset_sync`. |
| Synchronizer | Two flops, async clear from `PRESETn`; no logic between stages. |
| Distribution | `rst_sync_n` to all domain flops except the synchronizer. |
| Recovery | `rst_sync_n` releases two `PCLK` edges after the pin is sampled high; all state is already at reset values and outputs are valid within one `PCLK` edge after release. |
| RDC | Only the reset synchronizer; no async reset crosses a domain. |
| Constraints | `PRESETn` is an asynchronous reset with a synchronizer; no false path is used to hide a data crossing. |

The S1 timing table's "1 PCLK after `PRESETn` deassertion" is interpreted as
post-synchronizer recovery: once `rst_sync_n` releases, the block is defined
within one `PCLK` edge. The synchronizer itself adds the standard two-edge
deassert latency. This is recorded as a G2 review item.

### 9.3 Reset values

| State | Reset value |
|---|---|
| `CTRL` | `0x0000_0000` |
| `CLK_DIV` | `0x0000_0000` |
| `STATUS` | `0x0000_0014` |
| `INT_EN` | `0x0000_0000` |
| `INT_STATUS` | `0x0000_0000` |
| `TX_DATA` read | `0x0000_0000` |
| `RX_DATA` read | `0x0000_0000` |
| `TX_THRESH` | `0x0000_0000` |
| `RX_THRESH` | `0x0000_0001` |
| TX/RX FIFO | empty, pointers 0, level 0, arrays 0 |
| Engine | `state = IDLE`, `cs_n_q = 1`, `sclk_q = 0`, `mosi_q = 0`, all counters/shifters 0, latched config 0 |
| `PRDATA` | `0` |
| `PREADY` | `1` |
| `PSLVERR` | `0` |
| `spi_sclk` | `0` |
| `spi_cs_n` | `1` |
| `spi_mosi` | `0` |
| `spi_irq` | `0` |

---

## 10. Timing summary

The detailed estimate is in `timing.md`. In summary:

| Path | Budget | Estimate at 20 ns |
|---|---:|---:|
| P1 TX FIFO read mux -> TX shift load | <= 5 LUT4 levels | ~5 levels / ~5 ns, > 15 ns margin |
| P2 MISO/loopback -> RX shift/FIFO/level | <= 4 LUT4 levels | ~4 levels / ~4 ns, > 16 ns margin |
| P3 APB address -> RX FIFO read mux -> PRDATA | <= 5 LUT4 levels | ~5 levels / ~5 ns, > 15 ns margin |
| P4 APB decode -> TX FIFO push/level/flag | <= 4 LUT4 levels | ~4 levels + 5-bit carry / ~5 ns, > 15 ns margin |
| P5 16-bit divider -> SCLK toggle | <= 4 levels + carry chain | ~4-5 levels / ~5 ns, > 15 ns margin |
| P6 event/W1C -> INT_STATUS -> IRQ | <= 3-5 levels | ~5 levels for flag next, ~2 for IRQ, > 15 ns margin |

This is an estimate, not timing closure. S5/S8 must report actual Yosys cell
counts and any available STA/nextpnr timing.

---

## 11. Verification hooks

S4/S6 will use these hooks. The internal names in section 4 are part of the
contract; S5 must not rename or optimize them away.

### 11.1 Hook table

| ID | Hook | What it checks | Covers |
|---|---|---|---|
| `VH-01` | APB protocol monitor | `PREADY=1`, `PSLVERR=0`, setup/access phases, `PRDATA` valid in access, exactly one side effect per access, unaligned/reserved ignored. | F-001..F-007, F-046, F-047 |
| `VH-02` | Register access/reset checker | Reset values, RO/WO behavior, reserved bits, W1C read/no-clear. | F-005, F-007, F-009, F-045 |
| `VH-03` | STATUS/FIFO level checker | Exact `TX_LEVEL`/`RX_LEVEL` 0..16, full/empty, `BUSY`. | F-023, F-027, F-031 |
| `VH-04` | SPI waveform monitor | CS setup/hold, 16 edges, 8 bits MSB first, MOSI/MSO sample/shift per mode. | F-016..F-020, F-022, F-043 |
| `VH-05` | Loopback checker | RX byte equals TX byte; mux latched at frame start. | F-021, F-026 |
| `VH-06` | Reset checker | Async assert, sync deassert, reset during frame, no RX push/TX_DONE, post-reset idle. | F-008..F-011, F-042 |
| `VH-07` | Divider checker | SCLK half-period `(DIV+1)` cycles over the DIV sweep; CS setup/hold; max SCLK. | F-013, F-014, F-043 |
| `VH-08` | Config-latch checker | MODE/DIV/LOOPBACK mid-frame changes affect only the next frame; latched values stable during a frame. | F-015, F-018, F-026 |
| `VH-09` | Burst/frame checker | Back-to-back CS low, no extra gap, TX empty at boundary, frame completion/TX_DONE. | F-016, F-017, F-022, F-025, F-036 |
| `VH-10` | Enable/disable checker | Orderly stop, no new frame, FIFO retention, preload while disabled, re-enable. | F-024, F-032, F-033, F-042 |
| `VH-11` | FIFO push/pop checker | TX push/full/OVF, RX pop/empty/OVF, same-cycle pre-cycle policy, no overwrite/underflow. | F-027..F-030, F-044 |
| `VH-12` | Interrupt checker | Sticky flags, W1C, set priority, threshold edge/history, mask, IRQ equation, clear-while-true. | F-034..F-041, F-045 |
| `VH-13` | Structural/CDC checker | One clock, no generated clock, no CDC, reset synchronizer structure. | F-012, F-048 |
| `VH-14` | Formal invariants | FSM legal state, FIFO level 0..16, no push-full/pop-empty, no same-address push/pop, CS/SCLK protocol, IRQ equation. | F-016, F-022, F-027, F-040, F-044 |
| `VH-15` | Coverage | Modes 0-3, DIV sweep, thresholds 0/1/15/16/17/31, occupancy 0..16, W1C/set races, boundary writes, reset during each state, loopback on/off, burst lengths. | All |

### 11.2 Stable internal signals for hierarchical probes

S5 must keep these names visible (Verilator public or hierarchical paths):

- `spi_master_top`: `rst_sync_n`, `tx_level`, `rx_level`, `tx_pop`,
  `frame_complete`, `busy`, `spi_irq`.
- `spi_engine`: `state`, `half_edge`, `div_cnt`, `div_q`, `tx_shift`,
  `rx_shift`, `mode_q`, `loopback_q`, `sclk_q`, `mosi_q`, `cs_n_q`,
  `half_tick`, `is_sample`, `is_shift`, `rx_byte_next`.
- `spi_fifo`: `wr_ptr`, `rd_ptr`, `level_q`, `push_ok`, `pop_ok`, `mem`.
- `spi_apb_regs`: `word_addr`, `apb_access`, `apb_read`, `apb_write`,
  `int_status_q`, `int_en_q`, `tx_thresh_q`, `rx_thresh_q`, `tx_low_prev_q`,
  `rx_high_prev_q`.

No new ports are added for these probes. They are simulation-only hierarchical
paths.

### 11.3 Assertions S4/S6 should write

- FSM `state` is always one of the three legal encodings after reset; `2'b11`
  never occurs.
- `spi_cs_n == (state == IDLE)` and `busy == (state != IDLE)`.
- In ACTIVE, `half_edge` increments on every `half_tick` and wraps 15 -> 0.
- `div_cnt` is 0 only at a tick; after a tick it reloads to `div_q` or the new
  `div_eff`.
- CS is low for at least `(DIV+1)` cycles before the first SCLK edge and high no
  earlier than `(DIV+1)` cycles after the last edge.
- Exactly 16 SCLK edges per frame; `spi_mosi` changes only on shift edges (plus
  the CPHA=0 frame-start first-bit drive and the CPHA=1 edge-0 drive).
- `TX_LEVEL`/`RX_LEVEL` are 0..16; `level_next == level + push_ok - pop_ok`;
  `full == (level==16)`; `empty == (level==0)`.
- No push when full; no pop when empty; a simultaneous push/pop never addresses
  the same `mem` entry.
- `int_status_next == (int_status_q & ~w1c) | set`; set wins.
- `spi_irq == |(int_status_q & int_en_q)`.
- `TX_DONE` sets exactly at `frame_complete`; `RX_OVF` sets exactly at
  `frame_complete && !rx_push_ok`; `TX_OVF` sets exactly at
  `tx_push && !tx_push_ok`.
- Threshold flags set only on a qualifying pop/push false-to-true transition;
  a threshold write alone never sets them.
- `mode_q`, `div_q`, `loopback_q` are stable during ACTIVE.
- In IDLE, `spi_sclk == cfg_mode[1]`; no frame starts when `cfg_enable=0` or
  `tx_empty=1`.

### 11.4 Formal targets

- Legal-state proof for `state` (no `2'b11`).
- FIFO level invariant and no overflow/underflow.
- No push-full / no pop-empty.
- No same-address simultaneous push/pop.
- CS/SCLK frame protocol (16 edges, CS setup/hold).
- IRQ equation and W1C set priority.
- Config latch stability during a frame.
- Reset-during-frame: no RX push and no TX_DONE.

### 11.5 Coverage points

- Modes 0-3 x `DIV` {0, 1, 3, 15, 255, 65535} x loopback {0, 1}.
- TX/RX levels 0..16; full/empty boundaries; simultaneous push/pop.
- Thresholds {0, 1, 15, 16, 17, 31} for TX and RX.
- W1C set/clear in the same cycle for each flag.
- Burst lengths 1, 2, 16; TX empty at a boundary; RX full at completion.
- Reset in IDLE, ACTIVE (several `half_edge` values), and CS_HOLD.
- APB accesses at frame boundaries for `CTRL`, `CLK_DIV`, `TX_DATA`,
  `RX_DATA`, `INT_STATUS`, and the thresholds.
- Unaligned, reserved, RO-write, WO-read accesses.
- Loopback on/off and mid-frame loopback changes.
- CS setup/hold at `DIV=0` and `DIV=65535`.

---

## 12. Requirement-to-structure trace

No orphan requirements. Every `F-001`..`F-048` maps to at least one module and
at least one verification hook.

| F | Module(s) | Structure / behavior | Hook(s) |
|---|---|---|---|
| F-001 | M1, M2 | APB3 port list and decode; 32-bit data, 12-bit address. | VH-01 |
| F-002 | M2 | `PREADY=1`; combinational `PRDATA` valid in access. | VH-01 |
| F-003 | M2 | `PSLVERR=0` continuous. | VH-01 |
| F-004 | M2 | `word_addr` decode, alignment check, invalid access ignored. | VH-01, VH-02 |
| F-005 | M2 | RO write ignored; WO read returns 0. | VH-02 |
| F-006 | M2 | Side-effect strobes qualified by `apb_access`; one access-phase edge. | VH-01, VH-02 |
| F-007 | M2 | Reserved words/bits read 0; no aliasing. | VH-02 |
| F-008 | M5, M1 | Two-flop reset synchronizer, async assert / sync deassert. | VH-06, VH-13 |
| F-009 | M2, M3, M4, M5 | Reset values for registers, FIFOs, engine, outputs. | VH-06, VH-02 |
| F-010 | M4, M5 | Async reset clears state; no `frame_complete`; no RX push/TX_DONE. | VH-06 |
| F-011 | M4 | IDLE start requires `cfg_enable`; post-reset idle. | VH-06, VH-10 |
| F-012 | M4, M1 | Single `PCLK`; `spi_sclk` generated by flops. | VH-13, VH-07 |
| F-013 | M4 | 16-bit `div_cnt`, load `DIV`, tick at 0 -> half-period `DIV+1`. | VH-07 |
| F-014 | M4 | IDLE SCLK mux to live CPOL; CS_HOLD at latched CPOL. | VH-08 |
| F-015 | M4 | `mode_q`/`div_q`/`loopback_q` latch at frame start. | VH-08 |
| F-016 | M4 | IDLE start when enabled/non-empty; 16 SCLK edges. | VH-09 |
| F-017 | M4 | 8-bit MSB-first `tx_shift`/`rx_shift`. | VH-09 |
| F-018 | M4 | `is_sample = (half_edge[0] == CPHA)`; mode edge table. | VH-08, VH-04 |
| F-019 | M4 | `mosi_q` first-bit drive and shift-edge updates. | VH-04, VH-09 |
| F-020 | M4 | `rx_shift` sample on sample edges; MSB-first assembly. | VH-04, VH-05 |
| F-021 | M4 | `miso_sel = loopback_q ? mosi_q : spi_miso`. | VH-05 |
| F-022 | M4 | Boundary continue keeps CS low; CS hold one half-period. | VH-09, VH-14 |
| F-023 | M4, M2 | `busy = (state != IDLE)`; STATUS.BUSY. | VH-03 |
| F-024 | M4, M2 | `enable_eff` at boundary; orderly stop; re-enable. | VH-10 |
| F-025 | M4 | `!tx_empty` at boundary; CS_HOLD; no error. | VH-10, VH-09 |
| F-026 | M4 | Latched config stable during ACTIVE. | VH-08 |
| F-027 | M3 | 16x8 circular flop FIFO, 4-bit pointers, 5-bit level. | VH-03, VH-14 |
| F-028 | M3, M2 | `tx_push_ok`; rejected write sets `TX_OVF`. | VH-11 |
| F-029 | M3, M2 | `rx_pop_ok`; empty read returns 0, no flag. | VH-11 |
| F-030 | M3, M4, M2 | RX push at completion; full -> discard, `RX_OVF`, `TX_DONE`. | VH-11, VH-12 |
| F-031 | M2, M3 | STATUS exact levels and flags. | VH-03 |
| F-032 | M3 | No flush; only reset clears. | VH-10, VH-06 |
| F-033 | M3, M2, M4 | TX push while disabled; start only when enabled/non-empty. | VH-10 |
| F-034 | M2 | Sticky `INT_STATUS` bits. | VH-12 |
| F-035 | M2 | Threshold comparators + history bits. | VH-12 |
| F-036 | M4, M2 | `frame_complete` -> RX push/`TX_DONE` at last edge. | VH-12, VH-09 |
| F-037 | M2 | `TX_OVF`/`RX_OVF` event equations. | VH-12, VH-11 |
| F-038 | M2 | W1C with set priority. | VH-12 |
| F-039 | M2 | `INT_EN` masks only IRQ; flags visible. | VH-12 |
| F-040 | M2 | `spi_irq = |(int_status_q & int_en_q)`. | VH-12 |
| F-041 | M2 | History bit rebase; clear-while-true behavior. | VH-12 |
| F-042 | M4 | Start condition gated by enable; one CS. | VH-10, VH-14 |
| F-043 | M4 | `DIV=0` -> half-period 1; 8-bit frame. | VH-07, VH-09 |
| F-044 | M3 | `push_ok`/`pop_ok` qualification; no overwrite/underflow. | VH-11, VH-14 |
| F-045 | M2 | IRQ equation; read does not clear. | VH-12 |
| F-046 | M2 | Invalid access has no strobe. | VH-02 |
| F-047 | M2 | Only `RX_DATA` read has a side effect. | VH-02, VH-11 |
| F-048 | M1, M5 | Single clock, no CDC, reset synchronizer only. | VH-13 |

---

## 13. G2 review items and assumptions

### 13.1 G2 review items

These are same-cycle or interpretation decisions that G1 does not specify. They
are listed here so G2 can approve or reject them explicitly.

| ID | Item | S3 decision | Why G2 |
|---|---|---|---|
| G2-R1 | APB write priority at a frame boundary (S2-A7) | `CTRL`/`CLK_DIV` writes use the new value for the frame starting in that cycle; `ENABLE` 1->0 prevents the frame; 0->1 can start it; `TX_DATA` at a boundary uses pre-cycle availability; `RX_DATA` at completion uses the pre-cycle head and full flag. | G1 does not define same-cycle ordering. |
| G2-R2 | CPOL change at an ACTIVE boundary | Continue the burst with the new CPOL; SCLK changes level at the boundary. Software should change MODE only while `BUSY=0` (Q11). | A CPOL change while CS is low is a protocol hazard; forcing CS high would conflict with F-022. |
| G2-R3 | Reset deassert latency | Two-flop synchronizer; `rst_sync_n` releases two `PCLK` edges after the pin is sampled high. S1's "1 PCLK" line is read as post-synchronizer recovery. | G1 F-008 requires sync deassert but does not fix the number of stages. |
| G2-R4 | FIFO data array reset | Reset the 16x8 arrays to 0. | S2-A5 left this to S3; it changes simulation/formal determinism, not function. |
| G2-R5 | `TX_DATA` push at an ACTIVE boundary with an empty FIFO | Push accepted, but does not start a frame in that cycle; burst ends and restarts after CS_HOLD. | Extends S2-A1's pre-cycle occupancy to the frame-boundary decision. |
| G2-R6 | IRQ latency | Flags are registered; `spi_irq` is combinational from the registered flags/enables, so it reflects a set/clear one cycle after the edge. | G1 says the flag is set in the same cycle as the event; the register output is visible in the next cycle. |
| G2-R7 | CPHA=1 first-bit drive | `tx_shift` is preloaded at frame start; `mosi_q` is driven at edge 0. This is the observable "first bit driven on the first leading edge". | S2's wording says "loaded at the first leading edge"; S3 avoids an extra holding register while preserving the observable behavior. |
| G2-R8 | S1 model `busy`/`cs_n`/`sclk_idle_level` during CS_HOLD | RTL keeps `BUSY=1`, CS low, and the latched CPOL on `spi_sclk` through the CS hold per F-023; the model's coarse `busy`/`cs_n` deassert and `sclk_idle_level` updates at completion. S6 must use the F-023 definition and the waveform checker. | Model limitation, not a spec conflict; TB must not compare the coarse fields during CS_HOLD. |

### 13.2 S3 assumptions

| ID | Assumption | Status |
|---|---|---|
| S3-A1 | `PRESETn` is asserted at time 0 by the TB; the RTL has no `initial` values. | Required by simulation; S6 implements. |
| S3-A2 | A compliant APB3 master drives `PENABLE` for exactly one access cycle per transfer (S1 A1). | Carried from G1. |
| S3-A3 | The external SPI slave meets the half-period window; no MISO synchronizer is inserted. | Carried from S1 A2 / S2-A3. |
| S3-A4 | `spi_sclk` is never used as a clock by the block or the TB. | F-012/F-048. |
| S3-A5 | The FIFO arrays are reset to 0 for deterministic simulation/formal. | S3 decision; S2-A5 allowed it. |
| S3-A6 | The 5-bit level counter and 16-bit divider are the only wide arithmetic; no other datapath arithmetic is needed. | Architecture. |
| S3-A7 | The 50 MHz timing numbers are estimates, not STA; S5/S8 report actual results. | S2-A4. |

### 13.3 No blockers

There is no spec ambiguity that changes the interface or the register map. The
G2 review items above are implementation policy decisions within the frozen
G1 contract. S3 is `ready_for_review`; no blocker is open.

---

## 14. What S4/S6 must preserve

1. The G1 port list and register map; no new ports.
2. The internal signal names in section 11.2 for hierarchical probes.
3. The APB zero-wait behavior and the exact side-effect cycle.
4. The FIFO pre-cycle occupancy policy; the TB must not expect a same-cycle
   push/pop bypass.
5. The CS_HOLD behavior: `BUSY=1` while CS is low, even after the last SCLK
   edge, until CS deasserts one half-period later.
6. The distinction between the S1 model's coarse `busy`/`cs_n`/`sclk_idle_level`
   and the F-023 RTL behavior during CS_HOLD.
7. The G2 review items, especially the boundary APB priority and the CPOL
   hazard, so the vplan covers them explicitly.
