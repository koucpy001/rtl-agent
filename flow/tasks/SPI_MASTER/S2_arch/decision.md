# Decision record: SPI_MASTER S2 architecture

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S2_arch` |
| Owner | `arch-explorer` |
| Status | Ready for review |
| Decision | Select Option A: single 8-bit frame engine + circular flop-based 16x8 FIFOs |
| Supersedes | None (first architecture decision) |
| Companion documents | `architecture.md`, `perf_model.py`, `evidence/perf_model.log` |
| G1 contract | Unchanged; no interface or register-map modification |

---

## 1. Decision

Select **Option A**: one 8-bit frame engine, one 8-bit TX shift register, one
8-bit RX shift register, a 16-bit integer half-period counter, and two 16x8
**circular flop-based FIFOs** with 4-bit read/write pointers and a 5-bit level
counter each. The half-period counter runs continuously across frame boundaries
so a CS-low burst has no per-frame bubble.

The two rejected alternatives are:

- **Option B**: prefetch/pipelined engine with TX/RX holding registers and
  RAM-based FIFOs. Rejected because it delivers no throughput or single-frame
  latency gain over A, while adding area, RAM/APB zero-wait risk, and
  verification complexity.
- **Option C**: single engine plus one TX prefetch register and circular flop
  FIFOs. Rejected because its shorter boundary path is not needed at 50 MHz;
  it is retained as the documented fallback if S3 timing analysis shows the
  Option A frame-boundary path cannot close.

No option required an interface or register-map change. Option B's RAM FIFO
would have required extra APB read prefetch/bypass logic but still fits the
frozen pin/register contract; it was rejected on cost, not on interface
grounds.

---

## 2. Context and drivers

The G1 spec fixes the protocol and the pin/register contract. The architecture
is therefore constrained by:

1. **SCLK-limited throughput.** F-013/F-016 fix one bit per SCLK edge, 8-bit
   frames, and `16*(DIV+1)` PCLK cycles per frame. At DIV=0, 50 MHz PCLK gives
   25 MHz SCLK, 16 cycles per frame, and 3.125 MB/s. No engine can exceed it.
2. **No inter-frame bubble.** F-022 requires CS to stay low across a burst with
   no extra gap beyond the normal SCLK half-period. The selected engine must
   start the next frame at the same edge that completes the current one.
3. **Zero-wait APB.** F-002/F-006 require `PREADY` high and side effects in the
   access-phase cycle. A registered FIFO read (typical of synchronous RAM) would
   need a setup-phase prefetch or a bypass; a flop FIFO with a combinational
   read mux avoids that.
4. **Exact FIFO levels.** F-031 requires exact `TX_LEVEL`/`RX_LEVEL` 0-16 and
   full/empty flags. A 5-bit level counter gives low-depth comparators and a
   direct `STATUS` read; pointer-difference arithmetic is more error-prone.
5. **One clock, one reset.** F-008/F-048 allow one `PCLK` domain and one
   async-assert/sync-deassert reset. No CDC structure is needed beyond the reset
   synchronizer.
6. **Frozen testability.** The G1 pin list cannot grow. Loopback, `STATUS`, and
   `INT_STATUS` are the verification hooks; internal signals are simulation-only
   probes.

The detailed requirement-to-structure analysis is in `architecture.md` section
1. The shared workload used for the comparison is `DIV=0`, 50 MHz, 16-byte
burst, 8-bit frames, 2-cycle APB transfers, with a divider sweep of 0, 1, 3,
15, 255, and 65535.

---

## 3. Alternatives considered

### 3.1 Option A — selected

**Structure.** APB register file + two circular flop FIFOs + one frame engine.
The engine has a 16-bit half-period counter, a 4-bit half-edge counter, 8-bit
TX/RX shift registers, latched MODE/DIV/LOOPBACK, and a small IDLE/ACTIVE/
CS_HOLD control. The FIFOs use 4-bit pointers and a 5-bit level counter.

**Measured/estimated metrics (DIV=0, 50 MHz).**

| Metric | Value | Source |
|---|---:|---|
| Sustained byte rate | 3.125 MB/s (100% of protocol limit) | `perf_model.py` |
| Idle TX push -> frame completion | 17 cycles / 340 ns | `perf_model.py` |
| 16-byte burst CS-low duration | 257 cycles / 5.14 us | `perf_model.py` |
| Effective 16-byte burst rate | 3.1128 MB/s (99.61%) | `perf_model.py` |
| APB accesses per frame (full duplex) | 2 | workload definition |
| Average APB access interval | 8 cycles | `perf_model.py` |
| APB utilization at DIV=0 | 25% | `perf_model.py` |
| FIFO service slack at DIV=0 | 5.12 us | `perf_model.py` |
| Relative area estimate | 1.00 (~400 FF, ~460-600 LUT4-eq) | estimate |
| Verification complexity | Low | engineering estimate |
| Risk | Low | engineering estimate |

**Why it wins.**

- It meets the 3.125 MB/s protocol limit exactly; no alternative can beat it.
- It has the shortest single-frame latency the interface allows (17 cycles at
  DIV=0) and adds no per-frame bubble.
- A flop FIFO with a 16:1 read mux gives combinational APB reads and exact
  levels; the deepest path is ~5 LUT levels at 20 ns.
- It has the smallest area and the lowest verification burden; the S1 model can
  be used directly as the scoreboard oracle.
- It stays entirely inside the frozen interface and the Verilator/Yosys subset.

### 3.2 Option B — rejected

**Structure.** Prefetch/pipelined engine with separate TX/RX holding registers
and RAM-based 16x8 FIFOs.

**Why it was considered.** It is the obvious "more pipelined, higher
throughput/area" alternative. The task explicitly asks to compare it.

**Why it loses.**

- **No throughput gain.** The protocol is SCLK-limited. A prefetch register
  cannot put two bits on one MOSI line or make SCLK faster than PCLK/2.
- **No first-byte latency gain.** A push into an empty FIFO still needs a cycle
  before the engine can start; the measured idle latency is the same 17 cycles
  at DIV=0.
- **RAM read latency vs zero-wait APB.** A synchronous 16x8 RAM needs a
  registered read; `RX_DATA` must be valid in the access phase. The fix is a
  setup-phase prefetch or a bypass, which adds control and same-cycle corner
  cases (read-during-write, prefetch staleness, push/read race).
- **Area is not guaranteed to improve.** In a generic OSS synthesis flow, a
  16-word RAM is below the usual macro threshold and may map to flops/LUTRAM.
  The extra holding registers and control make B ~1.25x the area of A.
- **Verification complexity is high.** Every prefetch cancellation, holding
  register stale state, and RAM bypass path is an additional failure mode.
- **Risk is medium-high** for no measurable benefit.

**Disposition.** Rejected. It would only win if the target had a cheap 16x8
dual-port RAM macro and the FIFO were much deeper, which is not this task.

### 3.3 Option C — rejected (fallback)

**Structure.** Option A plus one 8-bit TX prefetch register; the FIFO read mux
path is moved off the frame-boundary cycle.

**Why it was considered.** It isolates the prefetch idea from the RAM/APB risk
of Option B and gives a shorter boundary path (~3 LUT levels instead of ~5).

**Why it loses.**

- **The timing margin is not needed.** The Option A boundary path is ~5 LUT
  levels at 20 ns; a 50 MHz PCLK leaves ample margin for a small block.
- **It adds state and verification.** The holding register must be
  flushed/cancelled at burst end and tracked by the scoreboard; the S1 model
  does not model a holding register.
- **No throughput or latency gain** over A in the measured cases.

**Disposition.** Rejected for the current spec, but documented as the first
fallback if S3 timing analysis shows the frame-boundary path (P1) is tight.
Adding it later is a microarchitecture change within the same interface; it
would go through G2, not G1.

### 3.4 FIFO structure variants — rejected

- **Shift-register FIFO:** exact level is still a counter, but the 128 flops
  can toggle on every push/pop and simultaneous push/pop needs a 3:1 mux per
  stage. Higher dynamic power, no exact-level advantage. Rejected.
- **Pointer-difference FIFO:** saves 5 flops per FIFO but needs modulo-16
  subtract and full/empty ambiguity logic; exact levels are harder to prove.
  Rejected.
- **Asynchronous/dual-clock FIFO:** out of scope by F-048. Rejected by spec.

---

## 4. Rationale

The decision follows from the hard numbers, not from a preference for
simplicity:

1. **The protocol, not the engine, sets the ceiling.** `perf_model.py` shows
   3.125 MB/s at DIV=0 for every credible option. A pipelined engine cannot
   change that. The only structural way to lose throughput is a per-frame
   bubble; the selected engine avoids it by keeping the half-period counter
   free-running and treating the frame boundary as a counter wrap.
2. **The APB has 4x headroom and the FIFO has 5.12 us of slack.** At DIV=0 the
   APB needs one access every 8 cycles (25% utilization) while a 2-cycle
   transfer is available every 2 cycles; the 16-entry FIFO covers 256 cycles of
   CPU latency. The 16-cycle frame does not squeeze the APB or the FIFO updates.
3. **A flop FIFO is the right structure at this size.** 16x8 is small enough
   that a register array with a 16:1 read mux is cheap and gives a
   combinational zero-wait APB read. A RAM FIFO at this depth is not guaranteed
   to be smaller in the OSS flow and makes the zero-wait read harder.
4. **The 5-bit level counter is the simplest correct way to meet F-031.** It
   gives exact 0-16 levels, 2-level full/empty compares, and a direct `STATUS`
   read. Pointer-difference logic would add wrap handling for no area benefit
   worth the risk.
5. **Verification cost is part of the decision.** Option A has one engine FSM,
   two identical FIFOs, and a small flag block. Option B's prefetch/RAM paths
   would require a larger vplan and more formal properties, with no performance
   return.

---

## 5. Consequences

### 5.1 What becomes easier

- The S1 `model.py` is directly usable as the scoreboard oracle; the RTL FIFO
  and frame semantics can be checked at frame boundaries.
- The APB read path is combinational, so `RX_DATA`/`STATUS` meet zero wait
  states without a prefetch protocol.
- The FIFO level counters make `STATUS` exact and easy to assert.
- The engine fits the Verilator/Yosys subset with no memory macros or
  multi-clock structures.

### 5.2 What becomes harder / must be watched

- The frame-boundary path (P1: TX FIFO 16:1 read mux -> TX shift load) is the
  worst path. It must close in one 20 ns cycle at DIV=0; if not, add the Option
  C prefetch register at G2.
- Same-cycle FIFO push/pop ordering is defined conservatively (pre-cycle
  occupancy). The TB must not expect a push and pop in the same cycle to
  bypass each other. This is documented in `architecture.md` section 5.3 and is
  consistent with the S1 model's same-cycle limitation.
- A divider change during a burst takes effect on the next frame's first
  half-period. S3 must define the reload and S4 must cover it.
- The RX FIFO is exactly 16 deep; a 17th unread completion sets `RX_OVF`. This
  is the spec's intended pressure point, not a bug.

### 5.3 What is explicitly not done

- No RTL, TB, assertions, or synthesis in S2.
- No interface or register-map change. No new test ports.
- No scan/DFT, clock gating, or power management (out of scope).
- No DMA, multi-CS, 16/32-bit frames, quad/dual SPI, or CDC.

---

## 6. Budget S3 must respect

This is the contract handed to the microarchitect. A violation is a G2 item.

### 6.1 Throughput and latency

| Parameter | Budget | Basis |
|---|---|---|
| PCLK | 50 MHz (20 ns), one domain | task.yaml |
| SCLK | `PCLK/(2*(DIV+1))`; max 25 MHz at DIV=0 | F-013 |
| Frame cadence | `16*(DIV+1)` PCLK cycles; no extra inter-frame gap in a CS-low burst | F-016/F-022 |
| Sustained byte rate | 3.125 MB/s at DIV=0; `f_pclk/(16*(DIV+1))` in general | `perf_model.py` |
| Idle TX push -> frame completion | <= 17 cycles at DIV=0; `<= 1 + 16*(DIV+1)` generally | `perf_model.py` |
| 16-byte burst CS-low | 257 cycles at DIV=0 (including final half-period hold) | `perf_model.py` |
| APB transfer | 2 cycles, zero wait states, `PREADY=1`, `PSLVERR=0` | F-002/F-003 |
| APB read data | Combinational in the access phase; no registered FIFO read | F-002/F-006 |
| Interrupt flag latency | Same PCLK cycle as the event; IRQ combinational | F-036/F-040 |

### 6.2 FIFO and buffering

- TX and RX FIFOs: 16 entries x 8 bits, circular flop-based, 4-bit read/write
  pointers, 5-bit exact level counter per FIFO.
- `full = (level == 16)`, `empty = (level == 0)`. Exact levels 0-16 visible in
  `STATUS`.
- Simultaneous push/pop supported for `1 <= level <= 15`. A push into a FIFO
  full at the start of the cycle is rejected even if a pop occurs; a pop from a
  FIFO empty at the start of the cycle returns 0 even if a push occurs.
- No additional frame buffer, no DMA, no FIFO flush on `ENABLE=0` (F-032).
- Service slack at DIV=0: 256 cycles / 5.12 us per FIFO.

### 6.3 Timing paths

| Path | Budget |
|---|---|
| P1 frame-boundary TX load | <= 5 LUT4 levels at 20 ns |
| P2 frame-boundary RX push | <= 4 LUT4 levels at 20 ns |
| P3 APB `RX_DATA`/`STATUS` read | <= 5 LUT4 levels at 20 ns |
| P4 APB `TX_DATA` push | <= 4 LUT4 levels at 20 ns |
| P5 divider compare/increment -> SCLK | <= 4 LUT4 levels + carry chain at 20 ns |
| P6 interrupt set/W1C -> `spi_irq` | <= 3 LUT4 levels at 20 ns |

S3 must produce `timing.md` with these paths and the assumptions. S5/S8 report
actual Yosys timing/cell counts; this budget is an estimate, not a closure
claim.

### 6.4 Area

- Target <= 500 FF and <= 800 LUT4-equivalents for the core, excluding pads and
  test logic. The Option A estimate is ~400 FF / ~460-600 LUT4-eq.
- If the estimate is exceeded, first inspect the FIFO read mux and the APB
  `PRDATA` mux for redundant width; do not change the interface to save area.

### 6.5 Testability

- Preserve `CTRL.LOOPBACK` as a receive-sampler mux latched at frame start.
- Preserve exact `STATUS` levels/flags and sticky `INT_STATUS` flags.
- Keep `state`, `half_edge`, `div_cnt`, `tx_level`, `rx_level`, `tx_done`,
  `rx_ovf`, `tx_ovf` visible for hierarchical simulation probes.
- No new ports, no scan/DFT/test mode. Any request for a new port returns to
  G1.

---

## 7. Revisit triggers

The decision must be revisited if any of the following becomes true:

1. **PCLK target increases** enough that the P1 boundary path (~5 LUT levels)
   cannot close in one cycle. The first response is Option C's single prefetch
   register (same interface, G2 change); the second is a deeper pipeline, which
   would need a new performance analysis.
2. **The protocol changes** to require more than one byte per
   `16*(DIV+1)` cycles (e.g., dual/quad SPI, 16-bit frames, or a second data
   line). That is an out-of-scope interface change and returns to G1.
3. **FIFO depth changes** to 64 or more, where a RAM macro may become
   area-efficient. The current 16x8 depth is fixed by spec and favors flops.
4. **The target technology** provides a cheap 16x8 dual-port RAM and the
   synthesis flow maps the flop FIFO to a disproportionately large area. Even
   then, the zero-wait APB read must be solved without adding a wait state.
5. **A requirement appears for registered `PRDATA` or APB wait states.** That
   is an interface change and returns to G1.
6. **S3 finds a spec conflict** between the pre-cycle FIFO policy and a
   must-pass verification case. The policy can be changed at G2 if it stays
   within the frozen spec; otherwise it returns to G1.

Non-triggers: a need for more interrupts, threshold policy changes, or software
service policy changes. Those are register/software usage, not architecture
changes.

---

## 8. Assumptions and open questions

All G1 questions (`Q1`-`Q11`) are resolved and the spec is frozen. S2 adds the
following implementation assumptions; none changes the interface or register
map:

| ID | Assumption | Status |
|---|---|---|
| S2-A1 | Same-cycle FIFO push/pop uses pre-cycle occupancy: no push/pop bypass. A push into a full FIFO is rejected even if a pop occurs; a pop from an empty FIFO returns 0 even if a push occurs. | Resolved in S2; S3 implements, S4/S6 do not rely on the opposite ordering. |
| S2-A2 | A `DIV` change during a burst takes effect on the next frame's first half-period; the half-period counter is reloaded at every frame start. | Resolved in S2; S3 documents, S4 covers a mid-burst DIV change. |
| S2-A3 | The external SPI slave meets the setup/hold window implied by the SCLK half-period (A2 from S1). At DIV=0 this is a 20 ns window. | Carried from G1; system-level constraint. |
| S2-A4 | Area and LUT-depth numbers are relative engineering estimates; no synthesis is run in S2. S5/S8 report actual Yosys results. | Accepted; not a G2 gate item by itself. |
| S2-A5 | The 16x8 FIFO data arrays may be left unreset because reads are masked when empty; pointers/levels/flags reset. | Resolved in S2; S3 decides the final reset treatment for simulation X-avoidance. |
| S2-A6 | `spi_sclk` while idle follows the current `CPOL`; the frame in progress uses the latched `CPOL`. | Resolved in S2 from F-014/F-026. |
| S2-A7 | APB writes take priority over the engine's frame-boundary decision in the same cycle: a 1-to-0 `ENABLE` write at a boundary prevents the next frame; a configuration write at a boundary applies to the frame starting in that cycle. | Resolved in S2 to match the S1 model's API ordering; S3 implements, S4/S6 cover the boundary write. |

No open questions remain for S2. `Q1`-`Q11` are resolved at G1. If S3 finds a
conflict with S2-A1 or S2-A2, it must raise it at G2 rather than silently
changing the behavior.

---

## 9. Evidence

| Evidence | Path | What it proves |
|---|---|---|
| Performance model source | `perf_model.py` | Divider sweep, idle latency, APB service, FIFO burst trace, option comparison; deterministic self-test. |
| Performance model output | `evidence/perf_model.log` | `Self-test: PASS`; table values quoted in this decision. |
| Architecture comparison | `architecture.md` | Structure, throughput, latency, area, critical paths, verification/risk for A/B/C. |
| Frozen spec | `../S1_spec/spec.md` | F-001..F-048 and the timing/buffer requirements used here. |
| Frozen register map | `../S1_spec/regmap.yaml` | No interface/register change in this decision. |
| Reference model | `../S1_spec/model.py` | Oracle for the FIFO/frame/interrupt behavior; S1 self-test passed at G1. |
| G1 approval | `../gates.yaml` | G1 approved before S2 started. |

Reproduce the model:

```bash
python flow/tasks/SPI_MASTER/S2_arch/perf_model.py
```

or, in an environment that only allows unittest:

```bash
python -m unittest discover -s flow/tasks/SPI_MASTER/S2_arch -p 'perf_model.py' -v
```

---

## 10. Approval

S2 has no gate. The orchestrator reviews `architecture.md` and `decision.md`
and hands the budget to S3. G2 remains the human approval point for the
microarchitecture derived from this decision.
