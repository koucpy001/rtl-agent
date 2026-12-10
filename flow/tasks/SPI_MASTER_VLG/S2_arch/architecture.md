# Architecture exploration: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S2_arch` |
| Owner | `arch-explorer` |
| Status | Ready for review |
| Inputs | `../task.yaml`, `../S0_intake/manifest.yaml`, `../S1_spec/spec.md`, `../S1_spec/regmap.yaml`, `../S1_spec/model.py`, `../S1_spec/open_questions.md`, `../gates.yaml` |
| Companion artifacts | `decision.md`, `perf_model.py`, `evidence/perf_model.log` |
| Interface/register-map change | None proposed. The G1 contract is unchanged. |

This document compares credible SPI master architectures on one shared
workload, selects one, and defines the performance/resource budget that S3 must
respect. It contains no RTL. Requirement IDs (`F-xxx`) are the frozen G1 IDs.

---

## 1. Requirements that actually change the structure

The spec has 48 functional requirements, but only a few drive the architecture.
The rest constrain behavior inside whichever structure is chosen.

| Driver | Frozen requirement | Structural consequence |
|---|---|---|
| Serial rate bound | F-013, F-016, F-017, F-043: 8-bit frames, MSB first, `16*(DIV+1)` PCLK cycles per frame, SCLK max PCLK/2 | One MOSI/MISO bit per SCLK edge fixes the sustained byte rate at `f_pclk/(16*(DIV+1))`. No engine structure can exceed it. The engine must not insert inter-frame bubbles. |
| Burst cadence | F-022: CS stays low across frames while enabled and TX non-empty; no extra gap beyond the normal half-period | The SCLK half-period generator must run continuously across frame boundaries. The frame boundary is a bit-counter wrap, not an FSM restart. |
| APB service | F-001/F-002/F-006: APB3, zero wait states, side effects exactly once at the access-phase edge | Side effects must be resolved in one PCLK cycle. APB reads of `RX_DATA`/`STATUS` must be combinational (no registered RAM read latency). |
| FIFO contract | F-027, F-031, F-044: 16 x 8 TX/RX, exact levels 0-16, full/empty flags, no overflow/underflow | A level counter is preferred over pointer-difference arithmetic; simultaneous push/pop must be defined without a long bypass path. |
| Interrupt contract | F-034-F-041: sticky W1C flags, set priority, edge-triggered thresholds, combinational IRQ | A small flag block with per-source set/clear arbitration; threshold history bits, not level-sensitive flags. |
| Clocking/reset | F-008, F-012, F-048: one PCLK domain, SCLK generated, async-assert/sync-deassert reset, no CDC | One reset synchronizer; no data CDC; `spi_miso` is sampled directly on the generated sample edge. |
| Testability | F-021 (loopback), F-031 (STATUS), F-034-F-040 (INT_STATUS/INT_EN), frozen pin list | Loopback + STATUS + INT_STATUS are the hooks. No new test ports; hierarchical probes only in simulation. |

Requirements that do **not** change the structure: reset values, reserved-bit
readback, W1C details, invalid/unaligned APB access policy, CS hold timing
values, and the exact order of same-cycle corner cases. They are S3/S4 details.

### 1.1 The hard number

At `DIV = 0` one frame is 16 PCLK cycles. A single MOSI line carries one bit
per SCLK edge, so the maximum sustained rate is one byte per 16 PCLK cycles =
**3.125 MB/s at 50 MHz**. This is a property of the frozen protocol, not of the
engine. Every credible architecture below reaches this rate if it avoids a
per-frame bubble; none can beat it.

---

## 2. Workload used for every option

All options are judged on the same workload. No option gets a friendlier trace.

| Workload parameter | Value |
|---|---|
| PCLK | 50 MHz, single domain |
| Frame | 8-bit, MSB first, modes 0-3, internal loopback for data-path checks |
| Divider | `DIV = 0` for the reference case; sweep 0, 1, 3, 15, 255, 65535 |
| Reference burst | 16 bytes preloaded into TX, `ENABLE = 1`, no APB service during the burst |
| Full-duplex service | One `TX_DATA` write and one `RX_DATA` read per frame, APB3 2-cycle transfer |
| FIFO | 16 entries x 8 bits each, fixed by spec |
| Reset | `PRESETn` async assert, sync deassert |
| Measurement points | TX push -> frame completion (last SCLK edge); APB access slots per frame; FIFO occupancy at frame boundaries; burst duration from CS assert to CS deassert |

The model and its assumptions are in `perf_model.py`; the generated table is in
`evidence/perf_model.log`. All numbers below come from that model unless marked
"estimate".

---

## 3. Design space

### 3.1 Option A — single 8-bit engine + circular flop-based FIFOs

**Structure.** One frame engine, one 8-bit TX shift register, one 8-bit RX shift
register, one 16-bit half-period counter, one 4-bit half-edge counter, and two
16x8 flop-based circular FIFOs. Each FIFO has 4-bit read/write pointers and a
5-bit level counter. The APB register file, interrupt block, and threshold
block sit beside the engine.

```text
                 +------------------------------------------------------+
   APB3 slave -->| register file / decode / side-effect strobes         |
                 |   CTRL CLK_DIV STATUS INT_EN INT_STATUS             |
                 |   TX_DATA RX_DATA TX_THRESH RX_THRESH                |
                 +----+---------------------------+---------------------+
                      | TX push                   | RX pop / STATUS read
                 +----v----+   +-----------+  +---v-----+
                 | TX FIFO |-->| SPI engine|<--| RX FIFO |
                 | 16 x 8  |   | 8-bit     |   | 16 x 8  |
                 | circular|   | shift/FSM |   | circular|
                 +---------+   +-----+-----+   +---------+
                                     |
                         spi_sclk / spi_cs_n / spi_mosi
                                     |
                                  spi_miso (or loopback mux from spi_mosi)
```

**Frame engine.** The half-period counter runs continuously during a CS-low
burst. At each terminal count the SCLK output toggles and the 4-bit half-edge
counter advances. Even half-edges are sample edges when `CPHA = 0`; odd
half-edges are sample edges when `CPHA = 1`. The bit index is `half_edge >> 1`.
The first bit is loaded at frame start; shift edges advance the TX byte. The RX
shift register inserts the sampled bit at the LSB on each sample edge. At the
last edge of the frame (edge 15), the completed RX byte is pushed and `TX_DONE`
is set; if `ENABLE = 1` and a TX byte is available, the next byte is popped and
the engine continues with the same half-period cadence. If not, the engine
enters a one-half-period CS-hold state and then deasserts CS.

**Throughput.** 1 byte per `16*(DIV+1)` cycles; 3.125 MB/s at `DIV = 0`;
100% of the protocol limit when the half-period counter is continuous.

**Latency.** TX push at cycle 0, frame start at cycle 1, completion at
`1 + 16*(DIV+1)` cycles: **17 cycles / 340 ns at DIV=0**. The one-cycle offset
is deliberate: the APB push and the engine pop are not bypassed in the same
cycle (see section 5.3).

**Buffer/FIFO sizing.** 16 x 8 each. A 16-byte burst without service shows TX
15 -> 0 and RX 1 -> 16 at frame boundaries; the 17th completed frame would set
`RX_OVF`. The 16-entry depth exactly covers the spec's 16-frame burst, and
gives 5.12 us of service slack at DIV=0.

**Relative area estimate.** 1.00. Roughly 400 FF and 600 LUT4-equivalents for
the core: two 128-FF FIFOs, ~50 FF engine, ~40 FF register file, read/write
muxes and control. See section 5.9 for the estimate basis.

**Critical paths.** (1) TX FIFO read mux (16:1) -> TX shift load at the frame
boundary, ~5 LUT levels; (2) RX last sample -> RX FIFO write data/level/flag,
~3-4 LUT levels; (3) APB `RX_DATA` read mux (16:1) -> `PRDATA`, ~5 LUT levels;
(4) 16-bit divider compare/increment -> SCLK toggle, ~4 LUT levels. At 20 ns
all have margin.

**Verification complexity.** Low. One engine FSM, two identical FIFOs, a small
APB register file, and a flag block. The S1 transaction model is directly usable
as the scoreboard oracle. The main corner cases are well-bounded (empty TX at a
frame boundary, full RX at completion, enable/disable, reset mid-frame,
mode/divider/loopback latching, W1C set priority, threshold edge behavior).

**Risk.** Low. The only architectural care points are the continuous half-period
counter (to avoid a bubble) and the same-cycle FIFO ordering policy (section
5.3), both of which are explicit below.

### 3.2 Option B — prefetch/pipelined engine + holding registers + RAM FIFOs

**Structure.** Two 8-bit holding registers isolate the FIFOs from the frame
boundary: a TX prefetch register is loaded from the TX FIFO ahead of the
boundary, and an RX capture register holds the completed byte before the FIFO
write. The FIFOs are 16x8 RAM-based (one write port and one read port each),
with prefetch/bypass control so the zero-wait APB read still returns valid data
in the access phase.

**Throughput.** Same as A: 3.125 MB/s at DIV=0. A prefetch register cannot make
SCLK faster than PCLK/2 and cannot put two bits on one MOSI line. There is no
throughput gain to recover the extra area.

**Latency.** Same as A for the first byte: a push into an empty FIFO still needs
a cycle before the engine can start, so 17 cycles at DIV=0. In steady state the
prefetch register shortens the boundary path but does not change the cadence
because A already has no bubble.

**Buffer/FIFO sizing.** 16 x 8 each, RAM-based. In a generic OSS flow a 16-word
RAM is below the usual macro threshold; Yosys may map it to flops or LUTRAM, so
the expected area saving is not guaranteed. A synchronous RAM read also needs a
registered output, which conflicts with the zero-wait `RX_DATA` read unless the
read is prefetched in the APB setup phase.

**Relative area estimate.** 1.25 (range 1.20-1.30): +16 FF holding registers,
prefetch/cancel control, RAM read/write control, and same-cycle bypass muxes.

**Critical paths.** Boundary path is shorter (~3 LUT levels from holding
register to shift register), but new paths appear: RAM read -> APB `PRDATA`
prefetch/bypass control, and RAM read-during-write resolution. The APB read
path is estimated at ~6 LUT levels plus control.

**Verification complexity.** High. Must verify prefetch cancellation at burst
end, stale holding-register data, RAM read-during-write, APB read prefetch vs.
a same-cycle RX push, and the same-cycle FIFO ordering cases. Every one of
these is an additional failure mode without a throughput payoff.

**Risk.** Medium-high. The zero-wait APB read versus a synchronous RAM FIFO is
the main integration risk. A 16x8 RAM may not be area-efficient in the target
flow, and the bypass logic can reintroduce the very mux delay it was meant to
remove. Rejected.

### 3.3 Option C — single engine + one prefetch register + circular flop FIFOs

**Structure.** Option A plus one 8-bit TX prefetch register. The next TX byte is
popped from the circular FIFO during the current frame and held; at the frame
boundary the shift register loads from the holding register instead of the
16:1 FIFO read mux.

**Throughput.** Same as A (3.125 MB/s at DIV=0). No bubble either way.

**Latency.** Same as A for the single-frame case (17 cycles at DIV=0). The
prefetch register only helps the boundary path.

**Buffer/FIFO sizing.** 16 x 8 each, plus one 8-bit holding register. The
holding register must be flushed/cancelled when the burst stops or when
`ENABLE` drops, adding a small amount of control.

**Relative area estimate.** 1.08 (range 1.05-1.10): +8 FF and ~40 LUT of
prefetch/cancel control.

**Critical paths.** Boundary path ~3 LUT levels instead of ~5; APB read path
unchanged at ~5 LUT levels.

**Verification complexity.** Medium: all of A's cases plus holding-register
occupancy, cancellation at burst end, and a second place where TX data can
reside. The S1 model does not model a holding register, so the TB scoreboard
would need a small extension or an explicit invariant that the holding register
plus FIFO occupancy equals the model's TX occupancy.

**Risk.** Low-medium. It is a credible answer only if the 50 MHz boundary path
is tight. It is not needed at 50 MHz. Rejected for this spec; it is the
fallback if S3 timing analysis shows the Option A boundary path cannot close.

### 3.4 FIFO structure sub-variants (not full options)

- **Shift-register FIFO.** 16 stages that shift on every push/pop. Exact level
  is still a 5-bit counter, and the oldest byte is a fixed tap, so the APB read
  is short. But all 128 flops can toggle on a push/pop, and simultaneous
  push/pop needs a 3:1 mux per stage; dynamic power and area are worse than a
  circular buffer. Rejected as the FIFO structure.
- **Pointer-difference FIFO.** Full/empty from pointer equality and level from a
  modulo-16 subtract. Saves the 5-bit level counter but adds wrap/ambiguity
  logic and makes exact levels harder to prove. Rejected; the explicit 5-bit
  level counter is simpler and gives low-depth comparators.
- **Asynchronous FIFO / dual-clock RAM.** Out of scope: one clock domain and no
  CDC (F-048). Rejected by the spec, not by preference.

---

## 4. Quantitative comparison (same workload)

Reference workload: `DIV = 0`, 50 MHz PCLK, 16-byte burst, 8-bit frames, APB3
2-cycle transfers. Source: `perf_model.py` / `evidence/perf_model.log`.

### 4.1 Option scorecard

| Metric | A: single engine + flop FIFO | B: prefetch + RAM FIFO | C: single engine + prefetch reg |
|---|---:|---:|---:|
| Sustained byte rate at DIV=0 | 3.125 MB/s | 3.125 MB/s | 3.125 MB/s |
| Fraction of SCLK protocol limit | 100% | 100% | 100% |
| Idle TX-push-to-completion latency | 17 cyc / 340 ns | 17 cyc / 340 ns | 17 cyc / 340 ns |
| 16-byte burst CS-low duration | 257 cyc / 5.14 us | 257 cyc / 5.14 us | 257 cyc / 5.14 us |
| Effective 16-byte burst rate | 3.1128 MB/s (99.61%) | same | same |
| APB accesses per frame (full duplex) | 2 | 2 | 2 |
| Average APB access interval | 8 cyc | 8 cyc | 8 cyc |
| APB utilization at DIV=0 | 25% | 25% | 25% |
| FIFO service slack at DIV=0 | 5.12 us | 5.12 us | 5.12 us |
| Relative area estimate | 1.00 | 1.25 (1.20-1.30) | 1.08 (1.05-1.10) |
| Boundary critical path (est.) | ~5 LUT levels | ~3 LUT levels | ~3 LUT levels |
| APB read path (est.) | ~5 LUT levels | ~6 LUT levels + control | ~5 LUT levels |
| Verification complexity | Low | High | Medium |
| Risk | Low | Medium-high | Low-medium |
| Verdict | **Selected** | Rejected | Rejected |

A one-cycle boundary bubble would reduce the DIV=0 rate to 2.941 MB/s
(94.12% of the protocol limit). The selected architecture avoids the bubble by
keeping the half-period counter free-running across frame boundaries; the frame
boundary only reloads the TX shift register and pushes the RX byte.

### 4.2 Divider sweep

The SCLK rate is `PCLK/(2*(DIV+1))`; the byte rate is `PCLK/(16*(DIV+1))`.
The minimum divider gives the maximum SCLK (25 MHz at 50 MHz PCLK), which is
exactly the spec limit.

| DIV | Half-period (PCLK cyc) | f_sclk | Frame (cyc) | Byte rate | Frame time | TX push -> done | APB util (2 acc/frame) | 16-byte FIFO buffer |
|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 1 | 25.000 MHz | 16 | 3.125 MB/s | 320 ns | 17 cyc / 340 ns | 25.0000% | 5.12 us |
| 1 | 2 | 12.500 MHz | 32 | 1.5625 MB/s | 640 ns | 33 cyc / 660 ns | 12.5000% | 10.24 us |
| 3 | 4 | 6.250 MHz | 64 | 781.25 kB/s | 1.28 us | 65 cyc / 1.30 us | 6.2500% | 20.48 us |
| 15 | 16 | 1.5625 MHz | 256 | 195.312 kB/s | 5.12 us | 257 cyc / 5.14 us | 1.5625% | 81.92 us |
| 255 | 256 | 97.656 kHz | 4,096 | 12.207 kB/s | 81.92 us | 4,097 cyc / 81.94 us | 0.0977% | 1.31072 ms |
| 65535 | 65,536 | 381.470 Hz | 1,048,576 | 47.684 B/s | 20.97152 ms | 1,048,577 cyc / 20.97154 ms | 0.0004% | 335.54432 ms |

Key knees:
- `DIV = 0` is the only rate-critical case; it is 8x slower than the APB's
  per-access capability and leaves 5.12 us of FIFO slack.
- `DIV = 15` already gives 81.92 us of slack; `DIV = 65535` gives 335.5 ms.
- The divider counter must be 16 bits to cover the spec's minimum SCLK
  (381.47 Hz). The compare/increment is the only wide arithmetic in the block.

### 4.3 FIFO occupancy over a 16-byte burst (DIV=0, no APB service)

| Frame | Start cyc | Done cyc | TX level | RX level |
|---:|---:|---:|---:|---:|
| 1 | 1 | 17 | 15 | 1 |
| 2 | 17 | 33 | 14 | 2 |
| 3 | 33 | 49 | 13 | 3 |
| 4 | 49 | 65 | 12 | 4 |
| 5 | 65 | 81 | 11 | 5 |
| 6 | 81 | 97 | 10 | 6 |
| 7 | 97 | 113 | 9 | 7 |
| 8 | 113 | 129 | 8 | 8 |
| 9 | 129 | 145 | 7 | 9 |
| 10 | 145 | 161 | 6 | 10 |
| 11 | 161 | 177 | 5 | 11 |
| 12 | 177 | 193 | 4 | 12 |
| 13 | 193 | 209 | 3 | 13 |
| 14 | 209 | 225 | 2 | 14 |
| 15 | 225 | 241 | 1 | 15 |
| 16 | 241 | 257 | 0 | 16 |

The 16-entry FIFOs exactly cover the 16-frame burst: TX drains to 0 and RX
fills to 16 at the same boundary. A 17th completed frame with no RX read
discards its byte and sets `RX_OVF`; with one late TX push after the first pop,
the 17th frame starts at cycle 257 and completes at 273 with `RX_OVF = 1`.
This is the buffer-sizing knee: depth 16 tolerates exactly 16 frames of CPU
service latency, not 17. The spec fixes the depth at 16, so the architecture's
job is to make the 16-frame margin usable, not to resize the FIFO.

### 4.4 APB and FIFO margin at DIV=0

- One APB3 transfer = 2 PCLK cycles (setup + access). A full-duplex stream
  needs two transfers per 16-cycle frame, one every 8 cycles on average, i.e.
  25% APB utilization. The APB can issue a transfer every 2 cycles, so it has
  **4x headroom** against the SPI byte rate (8x if counting the two directions
  against the raw 2-cycle capability).
- The 16-entry FIFO gives **256 PCLK cycles = 5.12 us** of slack at DIV=0. A
  CPU interrupt service routine can be late by almost 5 us before the first TX
  underflow or RX overflow. This is the margin that makes the 16-cycle frame
  comfortable: the APB and FIFO updates do not need to complete inside a frame;
  they only need to keep up on average and the FIFO absorbs the jitter.
- The only same-cycle collision is at the frame boundary (RX push, `TX_DONE`,
  next TX pop) with an APB access. Section 5.3 defines the ordering policy;
  no bypass is required.

---

## 5. Selected architecture: Option A in detail

### 5.1 Block diagram

```text
 PCLK/PRESETn
     |
     v
 +-----------------------------+       +------------------------------+
 | Reset synchronizer          |       | APB3 slave                   |
 |  async assert, sync deassert|       |  decode, wait-state 0        |
 +-------------+---------------+       |  PRDATA mux, PSLVERR=0       |
               | rst_sync_n            +---+----------+---------------+
               |                           |          |
               |                    side-effect    status/read
               |                    strobes        mux
               |                           |          |
               |              +------------v----------v-------------+
               |              | Register file + interrupt/threshold  |
               |              | CTRL CLK_DIV STATUS INT_EN           |
               |              | INT_STATUS TX_DATA RX_DATA ...       |
               |              +----+----------------------+----------+
               |                   | TX push              | RX pop
               |            +------v------+        +------v------+
               |            | TX FIFO     |        | RX FIFO     |
               |            | 16 x 8      |        | 16 x 8      |
               |            | circular    |        | circular    |
               |            | ptr + level |        | ptr + level |
               |            +------+------+        +------+------+
               |                   | TX read              | RX write
               |            +------v----------------------v------+
               +----------->| Frame engine                       |
                            |  half-period counter (16 bit)      |
                            |  half-edge counter (4 bit)         |
                            |  TX shift reg, RX shift reg        |
                            |  latched MODE/DIV/LOOPBACK         |
                            |  CS hold / bus state               |
                            +---+------------+-----------+-------+
                                |            |           |
                           spi_sclk      spi_cs_n     spi_mosi
                                |                        |
                                |    +-------------------+
                                |    | loopback mux (latched)
                                v    v
                              spi_miso / spi_mosi -> RX sampler
```

### 5.2 APB register file and side effects

- `PREADY = 1`, `PSLVERR = 0` continuously. `PRDATA` is a combinational mux of
  the implemented registers, `STATUS`, and the RX FIFO read data. The APB read
  has the full access phase to settle; the FIFO read mux is the deepest path.
- `apb_access = PSEL & PENABLE & PREADY`; `apb_write = apb_access & PWRITE`.
  Only aligned accesses (`PADDR[1:0] == 00`) reach the decode. All side effects
  occur at the same PCLK edge, exactly once per access phase (F-006).
- `TX_DATA` writes push `PWDATA[7:0]` when the TX FIFO is not full; otherwise
  the write is ignored and `TX_OVF` sets. Writes are accepted while
  `ENABLE = 0` (F-033).
- `RX_DATA` reads pop the oldest byte when the RX FIFO is not empty; an empty
  read returns `0x00` and has no side effect (F-029).
- `STATUS` is combinational: `BUSY`, `TX_FULL`, `TX_EMPTY`, `RX_FULL`,
  `RX_EMPTY`, `TX_LEVEL[4:0]`, `RX_LEVEL[4:0]`. Reading it has no side effect.
- `INT_STATUS` is W1C with set priority: `next = (current & ~w1c) | set`.
  `spi_irq = |(INT_STATUS & INT_EN)` is combinational (F-040).
- `CTRL.MODE`, `CTRL.LOOPBACK`, and `CLK_DIV.DIV` update the register
  immediately but the engine uses latched copies taken at frame start
  (F-015/F-026). `ENABLE` is sampled at each frame boundary, which implements
  the orderly stop and the "re-enable before the frame completes" behavior of
  F-024 without a separate stop-pending state.
- APB writes take priority over the engine's frame-boundary decision in the
  same cycle (S2-A7). A 1-to-0 `ENABLE` write at a boundary prevents the next
  frame; a 0-to-1 write can allow an immediate start; a `MODE`/`LOOPBACK`/`DIV`
  write at a boundary applies to the frame starting in that cycle. This
  matches the S1 model's API ordering and removes a same-cycle ambiguity.
- While idle, `spi_sclk` follows the current `CPOL` even if `MODE` changes; the
  frame-in-progress uses the latched `CPOL` (F-014/F-026).

### 5.3 FIFO structure and same-cycle policy

Each FIFO is a 16-entry register array with independent read and write ports:

- 4-bit `wr_ptr`, 4-bit `rd_ptr`, 5-bit `level` register (0..16).
- `push_ok = push && (level != 16)`, `pop_ok = pop && (level != 0)`.
- `level_next = level + push_ok - pop_ok`. The qualified push/pop make the
  arithmetic safe at the boundaries; no saturating comparator is needed beyond
  the two equality checks.
- `full = (level == 16)`, `empty = (level == 0)`. These are 5-input equality
  compares, ~2 LUT levels. `STATUS` reads the level and flags directly, so
  exact levels 0-16 are visible with no arithmetic in the read path.
- The read data mux is indexed by `rd_ptr` and is the only 16:1 path. The write
  decode is indexed by `wr_ptr`; both pointers wrap naturally at 16.
- Simultaneous push/pop when `1 <= level <= 15` is supported: the pointers move
  independently and the level is unchanged. When `level == 16`, a push is
  rejected even if a pop occurs in the same cycle; when `level == 0`, a pop is
  ignored even if a push occurs. This is the pre-cycle occupancy policy. It
  matches the S1 model's documented same-cycle limitation and avoids a
  push/pop bypass mux. Software uses the threshold interrupts to stay away
  from the boundary, so the conservative policy costs no throughput.
- FIFO data flops do not need a reset: pointers and levels reset to 0, and the
  read path is masked when empty, so the array contents are never observed.
  This saves 256 reset connections; S3 can decide whether to reset the array
  for simulation X-avoidance.

### 5.4 Frame engine and SCLK generation

- The 16-bit half-period counter is loaded with the latched `DIV` at every
  frame start and counts PCLK cycles. On terminal count it emits one
  `half_tick`, toggles `spi_sclk`, and advances the 4-bit half-edge counter.
  Because the counter is reloaded at the frame boundary (not restarted with an
  extra idle cycle), back-to-back frames have exactly one half-period between
  the last edge of one frame and the first edge of the next. A mid-burst `DIV`
  change takes effect on the next frame's first half-period, consistent with
  F-015.
- The half-edge counter runs 0..15. `is_sample = (half_edge[0] == CPHA)`;
  `is_shift = ~is_sample`; `bit_index = half_edge >> 1`. The first TX bit is
  loaded at frame start (CPHA=0) or on the first leading edge (CPHA=1); the
  shift register advances on shift edges. The RX shift register inserts the
  sampled bit at the LSB on sample edges. This is mode-independent except for
  the sample/shift selection and the SCLK idle polarity.
- `spi_sclk = busy ? sclk_reg : cpol_current`. A frame ends at the last edge
  (edge 15); the completed RX byte is pushed and `TX_DONE` sets in that cycle.
  If the burst continues, the next TX byte is popped and the half-edge counter
  wraps to 0 in the same cycle. If not, the engine waits one half-period in
  CS-hold, then deasserts `spi_cs_n` and drops `BUSY`.
- `spi_cs_n` asserts at frame start, stays low across a burst, and deasserts one
  half-period after the last edge of the final frame. The CS-hold half-period
  uses the current frame's latched `DIV`; the next frame reloads the new `DIV`.
  A TX push during CS-hold does not cancel the pending deassert; the next burst
  starts with a fresh CS setup. This is deterministic and matches F-022/F-025.
- `spi_mosi` is the TX shift-register MSB; `spi_miso` (or `spi_mosi` when
  loopback is latched) is sampled on the sample edge. The sampler is a PCLK
  flop; no synchronizer is inserted (A2 in the spec).

### 5.5 Interrupt and threshold block

- Sticky flags `TX_THRESH`, `RX_THRESH`, `TX_DONE`, `TX_OVF`, `RX_OVF`.
- `TX_THRESH` sets on a TX pop whose net level change makes
  `level <= TX_THRESH` true after being false. `RX_THRESH` sets on an RX push
  whose net level change makes `level >= RX_THRESH` true after being false.
  One history bit per direction stores the previous condition; a threshold
  write rebases the history bit without setting the flag. The history bits
  reset to `tx_low_prev = 1` and `rx_high_prev = 0`, matching the reset levels
  and thresholds (`0 <= 0` true, `0 >= 1` false).
- Set events are computed from the *next* level at the clock edge, not from
  pointer differences. A same-cycle push/pop that leaves the level unchanged
  produces no threshold event. This is the same net-level view used by the
  FIFO level counter and avoids a separate event queue.
- W1C set priority: `next = (current & ~w1c) | set`. `INT_EN` masks only
  `spi_irq`, never the flags. Reading `INT_STATUS` has no side effect.
- `spi_irq` is the combinational OR of enabled flags, as required by F-040.

### 5.6 Reset and clocking

- **Clocks:** one clock, `PCLK` (50 MHz target). `spi_sclk` is a generated
  output toggled by PCLK logic; it is not a clock and creates no new domain.
- **Reset:** `PRESETn` active-low, asynchronous assertion, synchronous
  deassertion. A 2-flop reset synchronizer clocked by `PCLK` produces
  `rst_sync_n`; the synchronizer flops assert asynchronously from `PRESETn`, so
  every domain flop sees an asynchronous assert and a synchronous release.
  This is the only reset-crossing structure in the block.
- **CDC/RDC:** none. No data crosses a clock boundary. `spi_miso` is sampled
  directly at the generated sample edge; because SCLK is derived from PCLK, the
  sampler is synchronous. The external slave must meet the setup/hold window
  implied by the SCLK half-period (A2). At DIV=0 that window is 20 ns, which is
  the system-level constraint that may force a larger DIV on a slow board.
- **Reset behavior:** reset clears the register file, FIFO pointers/levels,
  flags, and engine state; drives `spi_cs_n = 1`, `spi_sclk = 0`, `spi_mosi =
  0`, `spi_irq = 0`. A frame in progress aborts immediately with no RX push and
  no `TX_DONE` (F-009/F-010). The FIFO data arrays are don't-care when empty.

### 5.7 Testability hooks for S4/S6

The G1 pin list is frozen, so testability uses the existing interface:

1. **Internal loopback** (`CTRL.LOOPBACK`, latched at frame start): the receive
   sampler sees `spi_mosi` instead of `spi_miso`. This exercises the full
   TX shift -> RX sample -> RX FIFO datapath without an external SPI device.
2. **`STATUS`**: exact `TX_LEVEL`/`RX_LEVEL`, `BUSY`, and full/empty flags let
   directed tests and the scoreboard check occupancy at every frame boundary
   without guessing. It is the primary observation point for FIFO tests.
3. **`INT_STATUS`/`INT_EN`/`spi_irq`**: sticky flags are readable and W1C, so
   the TB can check event timing, masking, and IRQ polarity. The flags are
   visible even when masked, which separates event detection from IRQ routing.
4. **`RX_DATA` read side effect**: the TB can pop and compare against the S1
   model; an empty read returns 0 with no flag, which is easy to assert.
5. **Hierarchical probes (simulation only):** the engine state, `half_edge`,
   `div_cnt`, `tx_level`, and `rx_level` are useful for debug. S5 should keep
   these signal names stable and avoid aggressive flattening; S6 can use
   Verilator public signals or hierarchical paths. No new ports are added.
6. **No scan/DFT, no clock gating, no test mode:** out of scope (task.yaml).
   Any request for a test port is an interface change and must return to G1.

S4 can map the frozen F-xxx set to these hooks: F-021 to loopback, F-031 to
`STATUS`, F-034-F-041 to `INT_STATUS`/`INT_EN`/`spi_irq`, F-028/F-029/F-030 to
FIFO side effects, and F-013/F-016/F-022 to SCLK/CS waveform checks.

### 5.8 Critical paths (named, with the 20 ns budget)

| Path | Start -> end | Estimated depth | Margin at 50 MHz |
|---|---|---|---:|
| P1 frame-boundary TX load | TX FIFO read mux (16:1) -> TX shift register D | ~5 LUT levels | ~10+ ns |
| P2 frame-boundary RX push | `spi_miso`/loopback mux -> RX shift LSB -> RX FIFO write data/level/flag | ~4 LUT levels | ~12+ ns |
| P3 APB RX read | `PADDR` decode -> RX FIFO read mux (16:1) -> `PRDATA` | ~5 LUT levels | ~10+ ns |
| P4 APB TX push | `PSEL/PENABLE/PWRITE/PADDR` decode -> TX FIFO write enable/level/full compare | ~4 LUT levels | ~12+ ns |
| P5 divider | 16-bit `div_cnt` increment/compare -> `half_tick` -> SCLK toggle | ~4 LUT levels + carry chain | ~10+ ns |
| P6 interrupt | Set/W1C -> `INT_STATUS` -> AND/OR -> `spi_irq` | ~2-3 LUT levels | ~15+ ns |

P1 is the worst architectural path because it must complete in one PCLK cycle
at DIV=0. It is a 16:1 mux plus a flop setup. At 50 MHz this is comfortable.
If a future target increases PCLK or a synthesis report shows P1 is tight, the
fallback is Option C's single prefetch register (shortens P1 to ~3 LUT levels)
without changing the interface or the FIFO contract.

### 5.9 Relative area estimate

No synthesis is run in S2. The estimate below is a relative LUT4-equivalent
budget, enough to compare options and to give S3 an area ceiling.

| Block | FF (est.) | LUT4-eq (est.) | Basis |
|---|---:|---:|---|
| TX FIFO (16x8) | 128 + 13 | ~90 | array, 4+4 ptr, 5-bit level, 16:1 read mux, write decode |
| RX FIFO (16x8) | 128 + 13 | ~90 | same |
| Frame engine | ~50 | ~120 | 16-bit divider counter, 4-bit edge counter, 16 shift bits, control, latched config |
| APB register file / decode / PRDATA mux | ~40 | ~120 | implemented fields only; reserved bits read 0 |
| Interrupt/threshold block | ~10 | ~40 | 5 flags, 5 enables, 2 history bits, compares |
| Reset synchronizer | 2 | ~2 | 2 flops |
| **Total (estimated)** | **~400** | **~460-600** | rounded; excludes pad ring and test logic |
| **S3 ceiling** | **<= 500** | **<= 800** | ~20-30% margin for implementation choices |

Option B adds ~16 FF and ~150 LUT of prefetch/RAM/bypass control (~1.25x).
Option C adds ~8 FF and ~40 LUT (~1.08x). S5/S8 should report the actual Yosys
cell counts; this table is not a synthesis claim.

---

## 6. FIFO sizing rationale

The depth is fixed at 16 by F-027, so the architecture question is whether 16
is usable and how to report it. The answer is yes:

- At the maximum SCLK (DIV=0), one byte is consumed/produced every 16 PCLK
  cycles. A 16-entry FIFO therefore covers 16 * 16 = 256 PCLK cycles = 5.12 us
  of CPU service latency. At DIV=15 the margin is 81.92 us; at DIV=65535 it is
  335.5 ms.
- The APB needs only 2 transfers per frame (one write, one read) at a 2-cycle
  transfer time, so it uses 25% of the bus at DIV=0. It can service a full
  16-byte preload in 32 cycles (2 frames) while the engine takes 16 frames to
  drain it.
- The 16-frame no-service trace shows the exact knee: TX 16 -> 0 and RX 0 -> 16
  at the same frame boundary. A 17th unread completion sets `RX_OVF`; a 17th
  push at the start sets `TX_OVF`. There is no reason to ask for a larger FIFO:
  the spec fixes 16, the APB has 4x headroom, and the service slack is already
  5 us at the fastest SCLK.
- The exact 5-bit level counter is what makes the depth visible and testable.
  A pointer-difference FIFO would need a modulo-16 subtract and a full/empty
  ambiguity rule; the level counter costs 5 flops per FIFO and gives 2-level
  comparators for `full`/`empty` and a direct `STATUS` read.

Threshold policy is software's job, not the architecture's. The reset values
(`TX_THRESH = 0`, `RX_THRESH = 1`) are conservative: the TX flag fires when the
FIFO empties on a pop (one frame of warning), and the RX flag fires on the
first byte. A user who wants fewer interrupts can raise `TX_THRESH` (e.g., 4)
and `RX_THRESH` (e.g., 8), trading interrupt rate for service slack. The
architecture supports every value 0-31 with the same 5-bit comparator.

---

## 7. Clock/reset/CDC summary

| Item | Decision | Evidence |
|---|---|---|
| Clock domains | One: `PCLK` 50 MHz. `spi_sclk` is a generated output, not a clock. | F-012, F-048; task.yaml |
| Reset | `PRESETn` async assert, 2-flop sync deassert to `PCLK`; `rst_sync_n` fans out to all domain flops. | F-008; task.yaml |
| Data CDC | None. `spi_miso` is sampled directly at the generated sample edge; SCLK is derived from PCLK. | A2; F-048 |
| Reset CDC/RDC | Only the reset synchronizer; no async reset crosses into another domain. | F-008 |
| Constraints | No `set_false_path` needed for data; the reset synchronizer is a standard async-reset/sync-release structure. | single domain |
| SCLK/MISO timing | External slave must meet the half-period setup/hold window; at DIV=0 that is 20 ns. Software increases DIV for slower slaves. | A2 |

There is no CDC structure to verify beyond the reset synchronizer. The S4
formal/structural checks should still assert that no signal other than
`PRESETn`/`PCLK` creates a second clock and that `spi_sclk` never feeds a clock
pin.

---

## 8. Risks and mitigations

| Risk | Impact | Mitigation | Owner |
|---|---|---|---|
| Frame-boundary path (TX FIFO 16:1 mux -> shift load) too slow at 50 MHz | Throughput bubble or timing failure | Keep the circular FIFO read mux shallow; if S3 timing shows P1 tight, add Option C's single prefetch register (still no interface change) | rtl-designer / microarchitect |
| Same-cycle FIFO push/pop ambiguity | TB expectation mismatch, potential RX_OVF at the full boundary | Pre-cycle occupancy policy (section 5.3); document in S3 and S4; TB avoids same-cycle push/pop races; S1 model already warns about same-cycle ordering | microarchitect / verif-planner |
| Divider change during a burst | First half-period of the next frame ambiguous | Reload the half-period counter at every frame start with the latched DIV; the next frame's first gap uses the new DIV; S3 documents and S4 covers DIV changes at a frame boundary | microarchitect |
| Reset during a frame | Partial RX byte pushed or TX_DONE set | Reset is the highest-priority async clear on all state; the frame engine has no path to push RX or set TX_DONE while `rst_sync_n` is low | rtl-designer |
| `spi_miso` board round-trip at DIV=0 | Slave data not stable at the sample edge | A2 assumption: external slave meets the half-period window; loopback verifies the internal path; software uses a larger DIV for slow slaves | system integrator |
| W1C race (set and clear same cycle) | Flag lost or incorrectly cleared | Implement `next = (current & ~w1c) | set`; add an SVA for set priority; directed test in S6 | rtl-designer / tb-engineer |
| APB write at the exact frame boundary | Next frame starts/stops with an ambiguous config value | APB write priority in the boundary decision (S2-A7); S4 covers a boundary write; the TB avoids relying on same-cycle ordering where the spec is silent | microarchitect / verif-planner |
| FIFO array uninitialized in simulation | X propagation on `RX_DATA` or `STATUS` | Mask reads when empty; either reset the array or use a simulation-only initialization in S6; never read an empty FIFO in the TB | rtl-designer / tb-engineer |
| 16x8 RAM not available as a macro (Option B only) | Area/power worse than expected, APB read latency | Not selected; if a future variant is considered, check the target memory compiler first | arch-explorer |

Open same-cycle corner cases are not spec ambiguities: the spec's S1 model
already documents that the TB must not rely on same-cycle ordering. S2 fixes a
deterministic RTL policy (pre-cycle occupancy) and S3/S4 carry it forward.

---

## 9. Budget S3 must respect

S3 (microarchitecture) must stay inside this budget. A violation is a G2 item.

### 9.1 Functional/structural budget

- One `PCLK` domain, one `PRESETn` async-assert/sync-deassert reset synchronizer,
  no CDC, no generated clock used as a clock.
- One frame engine, one 8-bit TX shift register, one 8-bit RX shift register.
- 16 x 8 TX FIFO and 16 x 8 RX FIFO, circular flop-based, with 4-bit pointers
  and a 5-bit level counter each. Exact levels 0-16 and full/empty flags.
- No per-frame start bubble: the half-period counter runs across frame
  boundaries. The frame boundary is a counter wrap plus a TX load/RX push.
- No interface or register-map change. All F-001..F-048 stay as frozen at G1.

### 9.2 Timing budget

| Parameter | Budget |
|---|---|
| PCLK | 50 MHz (20 ns), single domain |
| SCLK | `PCLK/(2*(DIV+1))`, max 25 MHz at DIV=0 |
| Frame | `16*(DIV+1)` PCLK cycles; no extra inter-frame gap in a burst |
| Idle TX push -> frame completion | <= 17 cycles at DIV=0 (<= 1 + frame cycles for all DIV) |
| APB transfer | 2 cycles, zero wait states, `PREADY` high, `PSLVERR` low |
| APB read data | Combinational in the access phase; no registered FIFO read |
| Interrupt flag latency | Same PCLK cycle as the event; IRQ combinational from flags/enables |
| Critical path ceiling | <= 5 LUT4 levels for the frame-boundary and APB read paths at 20 ns; report actual synthesis timing in S5/S8 |

### 9.3 Buffer/threshold budget

- TX/RX depth 16 x 8; no additional frame buffer, no DMA.
- TX FIFO service slack at DIV=0: 256 cycles / 5.12 us; RX FIFO same.
- Threshold comparators 5 bits; `TX_LEVEL <= TX_THRESH` and
  `RX_LEVEL >= RX_THRESH`; values 0-31 legal, degenerate values handled
  naturally by the comparator (17-31 for TX always true, 17-31 for RX never
  true).
- Threshold writes rebase the history bit and never set the flag themselves.

### 9.4 Area budget

- Target <= 500 FF and <= 800 LUT4-equivalents for the core, excluding pads and
  test logic. The estimate for Option A is ~400 FF / ~460-600 LUT4-eq.
- If S5 synthesis exceeds the ceiling, first check the FIFO read mux and APB
  `PRDATA` mux for redundant width; do not change the interface.

### 9.5 Verification hooks S3 must preserve

- `CTRL.LOOPBACK` mux at the receive sampler, latched at frame start.
- `STATUS` exact levels/flags and `INT_STATUS` sticky flags.
- Named internal signals for hierarchical debug: `state`, `half_edge`,
  `div_cnt`, `tx_level`, `rx_level`, `tx_done`, `rx_ovf`, `tx_ovf`.
- No new ports; no scan/DFT/test mode.

---

## 10. Traceability seed for G2

| Requirement group | Architecture element |
|---|---|
| F-001-F-007 (APB3) | APB slave decode, register file, read mux, side-effect strobes |
| F-008-F-011 (reset) | Reset synchronizer, reset state in register file/FIFOs/engine |
| F-012-F-015 (clock/divider) | 16-bit half-period counter, latched DIV at frame start |
| F-016-F-026 (SPI transfer) | Frame engine, half-edge counter, TX/RX shift registers, CS-hold state, latched MODE/LOOPBACK |
| F-027-F-033 (FIFOs) | Circular flop FIFOs with pointers + 5-bit level; TX/RX push/pop logic; STATUS |
| F-034-F-041 (interrupts) | Sticky flag block, threshold history bits, W1C set-priority, IRQ OR |
| F-042-F-048 (prohibited) | Enable/reset gating, SCLK max, FIFO qualification, single clock |

S3 must complete the F-xxx -> module/FSM/assertion mapping at G2.

---

## 11. Handoff to S3

Start from Option A. Produce `microarch.md`, `fsm.md`, `timing.md`, and
`coding_plan.md` with:

1. A block diagram at the module level (APB/regfile, FIFO wrapper x2, engine,
   interrupt block, reset synchronizer) and the exact F-xxx mapping.
2. The frame FSM (IDLE, ACTIVE, CS_HOLD) with legal/illegal state recovery and
   the half-edge/sample/shift rules for all four modes.
3. The FIFO control equations: pointer/level updates, full/empty, same-cycle
   push/pop policy, and the APB side-effect equations.
4. The threshold/flag equations including W1C set priority and the history-bit
   rebase on threshold writes.
5. A timing budget confirming the P1-P6 paths above, with the Option C
   prefetch register as the documented fallback if P1 does not close.
6. The S5 coding constraints: Verilator/Yosys-friendly SystemVerilog subset,
   no latches, no multi-driver nets, no undriven outputs, reset coverage.

The S1 model (`S1_spec/model.py`) remains the oracle. The S2 performance model
(`perf_model.py`) is the numeric budget. Neither is RTL.
