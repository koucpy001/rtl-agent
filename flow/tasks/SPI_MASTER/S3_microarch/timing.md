# Timing budget: SPI_MASTER

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S3_microarch` |
| Owner | `microarchitect` |
| Gate | `G2` |
| Inputs | `microarch.md`, `fsm.md`, `../S2_arch/decision.md`, `../S2_arch/architecture.md` |
| Target clock | `PCLK` = 50 MHz, 20.0 ns period, single domain |
| Status | Estimate, not timing closure |

> **This is an estimate, not a timing closure claim.** No synthesis or STA is
> run in S3. The numbers below are LUT4-level and nanosecond estimates with
> explicit assumptions, used to decide whether the S2 Option A structure can
> close at 50 MHz and where a pipeline cut would be allowed. S5 and S8 must
> report actual Yosys cell counts and any available nextpnr/STA timing. A
> number in this document is not evidence of silicon timing.

---

## 1. Target and assumptions

### 1.1 Clock

| Parameter | Value | Source |
|---|---:|---|
| `PCLK` frequency | 50 MHz | task.yaml |
| `PCLK` period | 20.0 ns | derived |
| Clock uncertainty / jitter allowance | 0.5 ns | estimate |
| Clock domains | 1 | F-012, F-048 |
| Generated clocks | none (`spi_sclk` is a data output) | F-012 |
| SCLK max | `PCLK / 2` = 25 MHz at `DIV = 0` | F-013, F-043 |

### 1.2 Technology assumption

S3 has no target library. The estimates use a generic LUT4/FPGA-like model:

| Item | Nominal | Pessimistic | Note |
|---|---:|---:|---|
| LUT4 delay | 0.6 ns | 0.8 ns | Combinational logic level. |
| Flop clock-to-Q | 0.4 ns | 0.6 ns | Same-clock flop. |
| Flop setup | 0.4 ns | 0.5 ns | Before the active edge. |
| Routing allowance | 30% of logic, min 0.5 ns | 50% of logic | No placed-and-routed design yet. |
| 16-bit carry chain | 1.6 ns | 3.2 ns | ~0.1-0.2 ns per bit. |

If the actual library is faster, the margin grows. If it is slower, the
fallbacks in section 6 apply. The exact numbers do not change the conclusion at
50 MHz because every path has more than 10 ns of estimated margin.

### 1.3 What is included and excluded

Included:

- Register-to-register paths inside `spi_apb_regs`, `spi_fifo`, `spi_engine`,
  and between them.
- The APB input-to-`PRDATA` combinational read path.
- The APB input-to-FIFO side-effect path.
- The `spi_miso` input-to-RX FIFO path (internal, after the pad).
- The `int_status`/event-to-IRQ path.

Excluded:

- I/O pad delays and board delays. These are system-level constraints; the
  external SPI slave must meet the SCLK half-period window (S1 A2, S2-A3).
- Clock-tree insertion delay and skew (covered by the 0.5 ns uncertainty).
- Reset-tree buffering. The reset is not a data path; the fanout is handled by
  the synthesis/implementation tool.
- Any test/scan logic (out of scope).

---

## 2. Summary: P1-P6

All paths are single-cycle at 20 ns. The S2 budgets are from
`../S2_arch/decision.md` section 6.3. "Levels" means LUT4 logic levels; a carry
chain is called out separately.

| Path | Start | End | S2 budget | S3 estimate | Estimated delay | Margin at 20 ns | Verdict |
|---|---|---|---:|---|---:|---:|---|
| P1 | TX FIFO `mem[rd_ptr]` / 16:1 read mux | `tx_shift[*]` D (and `mosi_q` D for CPHA=0) | <= 5 levels | 5 levels | 4.7 ns | 15.3 ns | Met |
| P2 | `spi_miso` pad / `mosi_q` Q | `rx_shift` D, RX FIFO write data, `rx_level` D | <= 4 levels | 4 levels | 3.9 ns | 16.1 ns | Met |
| P3 | `PADDR` / `rx_rdata` Q | `PRDATA` | <= 5 levels | 5 levels | 4.7 ns | 15.3 ns | Met |
| P4 | APB decode (`PSEL`/`PENABLE`/`PWRITE`/`PADDR`) | TX FIFO write enable, `tx_level` D, `tx_ovf` flag D | <= 4 levels | 4 levels + 5-bit carry | 4.9 ns | 15.1 ns | Met |
| P5 | `div_cnt` Q | `div_cnt` D, `sclk_q` D, `half_edge` D | <= 4 levels + carry | 4 levels + 16-bit carry | 4.9 ns | 15.1 ns | Met |
| P6a | `int_status_q` Q | `spi_irq` | <= 3 levels | 2 levels | 2.5 ns | 17.5 ns | Met |
| P6b | Threshold/W1C event | `int_status_q` D | <= 3 levels (S2 wording) | 4-5 levels | 4.5 ns | 15.5 ns | Refined; see section 3.6 |

The worst estimated path is P5 at ~4.9 ns, followed by P1/P3 at ~4.7 ns. The
margin is more than 15 ns on every path. The S2 estimate of "P1 is the worst
architectural path" is consistent with P1 being the deepest pure-LUT path; P5
is comparable because of the 16-bit carry chain, but it is still far from the
20 ns limit.

---

## 3. Path details

### 3.1 P1: frame-boundary TX load

**Start:** `tx_mem[rd_ptr]` flop Q (the 16:1 FIFO read mux input).
**End:** `tx_shift[7:0]` D; for CPHA=0 also `mosi_q` D with bit 7.
**When:** IDLE start or ACTIVE last-edge continue.

```text
tx_mem[0..15] (8 bits each)
        |
        v
  16:1 read mux (rd_ptr)          4 LUT4 levels
        |
        v
  tx_rdata[7:0]
        |
        +--> tx_shift D            1 level for load enable/qualification
        |
        +--> mosi_q D (bit 7, CPHA=0)
```

Estimate:

```text
t_cq (FIFO mem)          0.4 ns
16:1 mux                 4 * 0.6 = 2.4 ns
load enable / qualify    1 * 0.6 = 0.6 ns
routing                  0.9 ns (30%)
setup                    0.4 ns
total                    4.7 ns
```

Pessimistic 2x logic/routing: ~9.4 ns, still < 20 ns.

Assumptions:

- The FIFO is a flop array with a combinational 16:1 read mux. No RAM macro and
  no registered read.
- The load enable is a single-cycle signal; it does not add a second mux level.
- The `tx_rdata` fanout is 8 bits to the shift register plus 1 bit to `mosi_q`;
  no long routing.

Why it is the architectural worst path: it must complete in one cycle at
`DIV = 0` to keep the frame boundary bubble-free. The 16:1 mux is the deepest
pure-LUT element in the block.

Fallback: Option C prefetch register (section 6.1).

### 3.2 P2: frame-boundary RX push

**Start:** `spi_miso` pad (or `mosi_q` for loopback).
**End:** `rx_shift` D, RX FIFO `mem[wr_ptr]` D, `rx_level` D.
**When:** every sample edge; the last edge also pushes the byte.

```text
spi_miso ----+
             |  loopback mux (1 level)
mosi_q ------+
             |
             v
        miso_sel
             |
             v
   RX shift mux / {rx_shift[6:0], miso_sel}   1 level
             |
             +--> rx_shift D
             +--> rx_mem[wr_ptr] D (direct write data, no logic)
             +--> level adder (5-bit)           2 levels
             +--> tx_done/rx_ovf flags          (P6)
```

Estimate:

```text
t_cq (mosi_q or pad)     0.4 ns
loopback mux             1 * 0.6 = 0.6 ns
RX shift mux             1 * 0.6 = 0.6 ns
5-bit level adder        2 * 0.6 = 1.2 ns
routing                  0.7 ns
setup                    0.4 ns
total                    3.9 ns
```

Assumptions:

- The RX FIFO write data is `rx_byte_next` directly; no write-data mux.
- The 5-bit level adder is a small carry chain; 2 LUT4 levels is conservative.
- The pad delay is an external input constraint, not part of this internal
  number. At `DIV = 0` the half-period is 20 ns; the external slave plus board
  must fit inside it (S2-A3).

### 3.3 P3: APB RX read

**Start:** `PADDR` (address decode) and `rx_rdata` (FIFO head).
**End:** `PRDATA[31:0]`.
**When:** APB access phase read of `RX_DATA` (or any register).

The `PRDATA` mux is deliberately split so the 16:1 FIFO mux is not in series
with a 9:1 register mux:

```text
rx_rdata[7:0] --> 16:1 mux (4 levels) --> rx_word[31:0]
                                              |
regfile_rdata[31:0] (8:1/9:1 mux, 2 levels) --+
                                              |
                     final 2:1 select (1 level)
                                              |
                                              v
                                          PRDATA[31:0]

PADDR --> word_addr/empty/select decode (parallel, ~3 levels)
```

The RX data path is 4 + 1 = 5 levels. The register path is 2 + 1 = 3 levels.
The address/empty select is parallel to the data path and does not add to it.

Estimate:

```text
t_cq (rx_rdata)          0.4 ns
16:1 mux                 4 * 0.6 = 2.4 ns
final 2:1 select         1 * 0.6 = 0.6 ns
routing                  0.9 ns
setup                    0.4 ns
total                    4.7 ns
```

Assumptions:

- `sel_rx = apb_read && (word_addr == 6) && !rx_empty` and
  `sel_reg = apb_read && ((word_addr != 6) || rx_empty)` are computed in
  parallel with the data mux.
- The empty mask is folded into the select, not placed in series after the
  16:1 mux.
- `PRDATA` is combinational; there is no registered read and no wait state.
  Registering it would violate F-002/F-006.

### 3.4 P4: APB TX push

**Start:** `PSEL`, `PENABLE`, `PWRITE`, `PADDR`, `PWDATA`.
**End:** TX FIFO `mem[wr_ptr]` write enable, `tx_level` D, `tx_ovf` flag D.
**When:** APB write to `TX_DATA`.

```text
PADDR --> word_addr == 5 (1 level)
PSEL/PENABLE/PWRITE --> apb_write (1-2 levels)
                              |
                              v
                    tx_push (decode)
                              |
                              v
             push_ok = tx_push && (level != 16)   1-2 levels
                              |
                 +------------+------------+
                 v                         v
        mem[wr_ptr] write enable    5-bit level adder (carry)
                 |                         |
                 v                         v
           tx_mem D                  tx_level D
```

Estimate:

```text
t_cq (APB input)         0.4 ns
address/access decode    2 * 0.6 = 1.2 ns
full compare             1 * 0.6 = 0.6 ns
5-bit level carry        1.6 ns
routing                  0.7 ns
setup                    0.4 ns
total                    4.9 ns (round to 4.5-5.0 ns)
```

Assumptions:

- The write data path `PWDATA[7:0] -> mem[wr_ptr]` is direct; no arithmetic.
- The level adder is a 5-bit increment/decrement, not a general adder.
- The S2 "<= 4 LUT4 levels" budget is met as 4 LUT levels plus a 5-bit carry
  chain; the carry chain is counted separately, as for P5.

### 3.5 P5: divider counter to SCLK

**Start:** `div_cnt[15:0]` flop Q.
**End:** `div_cnt[15:0]` D, `sclk_q` D, `half_edge[3:0]` D.
**When:** every `PCLK` in ACTIVE and CS_HOLD.

```text
div_cnt Q --> 16-bit decrement / reload mux --> div_cnt D
          |
          +--> 16-input ==0 compare (tree, 2 levels)
          |
          +--> half_tick
                  |
                  +--> sclk_q toggle mux --> sclk_q D
                  +--> half_edge increment --> half_edge D
                  +--> shift/sample enables
```

Estimate:

```text
t_cq (div_cnt)           0.4 ns
16-bit decrement carry   1.6 ns (0.1 ns/bit nominal; 3.2 ns pessimistic)
==0 compare (tree)       2 * 0.6 = 1.2 ns
sclk toggle mux          1 * 0.6 = 0.6 ns
routing                  0.7 ns
setup                    0.4 ns
total                    4.9 ns
```

Assumptions:

- `div_cnt == 0` is implemented as a balanced OR tree (2 LUT4 levels). A
  linear chain would be 4 levels but still < 20 ns.
- The counter is 16 bits, not 17; the terminal count is 0 and the reload value
  is `DIV`, so `DIV = 65535` still gives a 65536-cycle half-period.
- `half_tick` fanout is small (counter, edge counter, SCLK, shift/sample
  enables); it is not a high-fanout global.

### 3.6 P6: interrupt flag and IRQ

P6 splits into two paths because the flags are registered:

**P6a: flag to IRQ** (the S2 P6 budget's main intent):

```text
int_status_q[4:0] --> AND with int_en_q[4:0] --> 5-input OR --> spi_irq
```

Estimate: 2 LUT4 levels, ~2.5 ns including routing and the output pad. S2
budget <= 3 levels. Met.

**P6b: event to flag next state:**

```text
tx_level_next / rx_level_next --> 5-bit threshold compare   2 levels
                             --> history/event             1 level
                             --> set_mask                  (direct)
                             --> (current & ~w1c) | set    2 levels
                             --> int_status_q D
```

Estimate: 4-5 LUT4 levels, ~4.5 ns including the level-adder input, routing,
and setup. This path is not the S2 "flag-to-IRQ" path; it is bounded by the same
20 ns cycle and has > 15 ns margin. The S2 table's "~2-3 LUT levels" is a
refinement target for the flag-to-IRQ path, not a hard limit on the threshold
comparator. If a future target makes this path tight, the fix is to register
the threshold event one cycle later (it changes flag latency, not the FIFO or
APB protocol) or to narrow the comparator; neither is needed at 50 MHz.

Assumptions:

- `spi_irq` is combinational from the registered flags and enables, as required
  by F-040. A set/clear at a `PCLK` edge is visible on `spi_irq` in the next
  cycle.
- The W1C next-state is a 2-level AND/OR; the set mask is an OR of one-cycle
  event pulses.
- The threshold compare is 5 bits; no 32-bit compare is in this path.

### 3.7 Additional control path: same-cycle APB priority

S2's P1-P6 list covers the datapath. The S2-A7 same-cycle arbitration adds one
control path that is not in that list and is recorded here for completeness:

**Start/end:** `PWDATA[3:0]` / `PADDR` / `PSEL` / `PENABLE` at the APB access
phase -> `enable_eff`/`mode_eff`/`div_eff` -> `start`/`continue` ->
`state_next` -> `cs_n_q` D, `div_cnt` D, `mode_q`/`div_q`/`loopback_q` D.

Estimate:

```text
APB decode (apb_ctrl_wr / apb_div_wr)   2 levels
effective-value 2:1 mux                 1 level
start/continue (state, tx_empty)        2 levels
state_next / latch enable               1 level
routing + setup                         1.3 ns
total                                   ~6 levels / ~4.5 ns
```

This path is only active at a frame boundary and is bounded by the same 20 ns
cycle; it has > 15 ns margin. It does not change the P1-P6 conclusions and does
not need a pipeline cut. If a future target makes it tight, the fix is to
precompute `start`/`continue` one cycle earlier from the registered `cfg_*`
values and accept the S2-A7 boundary ordering only for `ENABLE` (a G2 change).
At 50 MHz no action is needed.

---

## 4. Interface timing

### 4.1 APB3

| Parameter | Value | Note |
|---|---|---|
| Transfer | 2 `PCLK` cycles: setup + access | `PREADY = 1`. |
| Wait states | 0 | `PREADY` tied high. |
| `PRDATA` valid | Access phase | Combinational mux; no registered read. |
| Side effect | At the rising edge ending the access phase | F-006. |
| Setup-to-access | 1 `PCLK` = 20 ns | APB3. |
| Read path delay | P3 ~4.7 ns | Well inside the access phase. |

### 4.2 SPI

| Parameter | Value at `DIV = D` | Note |
|---|---|---|
| SCLK half-period | `(D + 1) * 20 ns` | 20 ns at `D = 0`. |
| SCLK period | `2 * (D + 1) * 20 ns` | 40 ns at `D = 0`. |
| CS setup | `(D + 1) * 20 ns` | CS assert to first edge. |
| CS hold | `(D + 1) * 20 ns` | Last edge to CS deassert. |
| MOSI setup to sample edge | `(D + 1) * 20 ns` | Data changes on the opposite edge. |
| MISO setup/hold at sample edge | `(D + 1) * 20 ns` minus slave/board delays | External constraint. |
| Back-to-back gap | `(D_new + 1) * 20 ns` | No extra gap. |

At `D = 0`, the external slave has one 20 ns half-period to respond. This is a
board/system constraint (S2-A3); software increases `DIV` for slower slaves.
The internal sampler path P2 is short; it does not consume the external window.

### 4.3 Reset

| Parameter | Value | Note |
|---|---|---|
| Assertion | Asynchronous | `PRESETn` directly clears the synchronizer flops. |
| Deassertion | Synchronous | Two `PCLK` edges after the pin is sampled high. |
| Recovery | Outputs valid within 1 `PCLK` after `rst_sync_n` releases | State is already at reset values. |
| Reset tree fanout | ~390 flops | Buffering/constraint item, not a data path. |

---

## 5. Budget compliance vs S2

| S2 budget | S3 result | Status |
|---|---|---|
| P1 <= 5 LUT4 levels | 5 levels | Met |
| P2 <= 4 LUT4 levels | 4 levels | Met |
| P3 <= 5 LUT4 levels | 5 levels | Met |
| P4 <= 4 LUT4 levels | 4 levels + 5-bit carry | Met (carry counted separately) |
| P5 <= 4 levels + carry | 4 levels + 16-bit carry | Met |
| P6 <= 3 LUT4 levels | 2 levels for flag-to-IRQ; 4-5 for event-to-flag | P6a met; P6b refined |
| Idle TX push -> completion <= 17 cycles at DIV=0 | 17 cycles | Met |
| APB 2 cycles, zero wait | 2 cycles | Met |
| No per-frame bubble | Half-period counter continuous | Met |
| Area <= 500 FF / 800 LUT4-eq | ~386 FF estimate | Met (estimate) |

The P6b refinement is a documentation clarification, not a functional change:
the threshold comparator is part of the FIFO/flag logic and was not the
"flag-to-IRQ" path the S2 table described. The path still has > 15 ns margin.

---

## 6. Pipeline cuts and fallbacks

No pipeline cuts are used in the baseline. The following fallbacks are allowed
if S5/S8 finds a real timing miss. Each fallback is a G2 change (module
boundary or state), not a G1 change, because the interface and register map are
unchanged.

### 6.1 P1 fallback: Option C single TX prefetch register

- Add one 8-bit `tx_prefetch_q` and one `tx_prefetch_valid` flag.
- During the current frame, pop the next TX byte into `tx_prefetch_q` when the
  FIFO is non-empty and the prefetch is empty.
- At the frame boundary, load `tx_shift` from `tx_prefetch_q` instead of the
  16:1 FIFO read mux.
- Cost: +8 FF, a small prefetch/cancel control, and one more FIFO read in the
  frame (not at the boundary).
- Latency: unchanged. Throughput: unchanged. The idle TX push latency still
  needs one cycle before the first frame.
- Verification cost: the S1 model does not model a prefetch register. S4/S6
  must add the invariant `tx_level + tx_prefetch_valid` equals the model's TX
  occupancy and must check prefetch cancellation at burst end and at
  `ENABLE = 0`.
- This is exactly S2 Option C, retained as the documented fallback.

### 6.2 P3 fallback: setup-phase address predecode

- APB3 drives `PSEL` and a stable address in the setup phase (`PENABLE = 0`).
- Register `word_addr`, `addr_aligned`, and `addr_hit` at the end of the setup
  phase.
- The access phase uses the predecoded select; only the final read mux remains
  in the `PADDR -> PRDATA` path.
- Cost: +11 FF (address/select), no wait state, no interface change.
- Latency: unchanged; the setup phase already exists in APB3.
- This is only needed if P3 is tight; at 50 MHz it is not.

### 6.3 P5 fallback: split the divider counter

- Split the 16-bit decrement into two 8-bit halves with a carry detect, or use
  an 8-bit prescaler plus an 8-bit counter.
- Cost: a few LUTs and a more complex reload path; no interface change.
- Latency/throughput: unchanged.
- Only needed if the 16-bit carry chain is slow (for example, a very slow
  target library). At 50 MHz it is not.

### 6.4 P6 fallback: register the IRQ or the threshold event

- Registering `spi_irq` adds one cycle of IRQ latency but keeps it a level.
  This would change the "combinational IRQ" assumption in F-040; use only if
  the target clock rises enough that the 2-level IRQ path is tight.
- Registering the threshold event/flag next state adds one cycle of flag
  latency; it does not change the FIFO or APB protocol. This is a G2 change.
- Neither is needed at 50 MHz.

### 6.5 Prohibited cuts

The following are not allowed without a G1/G2 review:

- Adding an APB wait state or registering `PRDATA` (breaks F-002/F-006).
- Adding a pipeline cycle to the frame boundary (breaks F-022 and the
  `16*(DIV+1)` frame cadence).
- Changing the SCLK generation to a clock divider that uses `spi_sclk` as a
  clock (breaks F-012/F-048).
- Adding a synchronizer on `spi_miso` (would change the sampling behavior and
  add latency; S1 A2 explicitly excludes it).
- Adding a FIFO macro with a registered read (breaks the zero-wait APB read
  unless a setup-phase prefetch is added; that is Option B and was rejected).

---

## 7. What S5/S8 must measure

S5 must report:

1. Yosys `stat` FF and LUT4-equivalent counts vs. the S2 ceiling (<= 500 FF,
   <= 800 LUT4-eq). The S3 estimate is ~386 FF.
2. Whether the FIFO arrays inferred flops (expected) or a RAM (unexpected); a
   RAM with a registered read would violate the zero-wait APB read.
3. Verilator lint: no errors, no latches, no multi-driver, no undriven.
4. Yosys synthesis: no latch, no multi-driver, no undriven; check the FSM
   default and the FIFO array reset.

S8 must report:

1. Actual cell counts and any available nextpnr/STA timing for P1-P6.
2. The measured critical path and slack at 50 MHz, or a statement that no STA
   was available and the S3 estimate is the only evidence.
3. Any deviation from the S3 area/timing estimate and the reason.

The S1 model and the S2 performance model remain the functional/performance
oracles; they are not timing evidence.

---

## 8. Assumptions that would invalidate this budget

| Assumption | If violated |
|---|---|
| `PCLK` is 50 MHz (20 ns) | Re-run the budget; P1/P3/P5 may need a fallback. |
| Generic LUT4 ~0.6 ns, carry ~0.1 ns/bit | A slower library may make P5 or P1 tight; use the fallback. |
| Routing is <= 30-50% of logic | A congested placement may add delay; check the actual STA. |
| FIFO is a flop array with a combinational read | A RAM inference with a registered read breaks P3 and the zero-wait APB read. |
| `div_cnt == 0` is a balanced tree | A linear compare adds levels; still likely under 20 ns, but verify. |
| `half_tick`/`tx_pop`/`rst_sync_n` fanout is managed | High fanout without buffering can add delay; the reset tree is the main fanout risk. |
| External SPI slave meets the half-period window | A slow slave/board needs a larger `DIV`; this is a software/system constraint, not an RTL change. |
| No scan/DFT or clock gating is added | Those are out of scope; adding them changes the timing/area and returns to G1/G2. |

---

## 9. Conclusion

Option A closes at 50 MHz with more than 15 ns of estimated margin on every
named path. The frame-boundary TX load (P1) is the deepest pure-LUT path and
the divider (P5) is the widest arithmetic path; both are estimated at ~5 ns,
well below the 20 ns period. No pipeline cut is needed. The documented
fallbacks (Option C prefetch, setup-phase predecode, split counter) are
available without changing the G1 interface or register map, but they are not
part of the baseline.

This is an estimate. S5/S8 must replace it with actual synthesis/timing
evidence before ACCEPT.
