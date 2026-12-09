# G2 disposition: SPI_MASTER S3 microarchitecture

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S3_microarch` |
| Gate | `G2` |
| Owner | `microarchitect` |
| Disposition source | G2 reviewer decision |
| Status | Dispositions recorded; gate approval remains a human action |
| Design impact | None. No RTL, timing-estimate, register-map, or G1 interface change. |

This file records the G2 reviewer's dispositions for the S3 review items
`G2-R1` through `G2-R8` and the timing-budget clarification `P6b`. The
dispositions are accepted as written below. They do not modify the RTL design,
the timing estimates, `regmap.yaml`, or the G1 interface contract.

---

## 1. Accepted dispositions

| ID | Accepted disposition |
|---|---|
| `G2-R1` | Accepted. APB writes have priority at a frame boundary; `CTRL`/`CLK_DIV` apply to the frame starting in that cycle; `TX_DATA` uses pre-cycle availability; `RX_DATA` uses pre-cycle head/full. S4 must cover boundary writes and S5 implements this policy. |
| `G2-R2` | Accepted with a software constraint. The burst continues with the new CPOL at an ACTIVE boundary. MODE/CPOL/LOOPBACK must only be changed while `STATUS.BUSY=0`; a mid-burst change is defined by the RTL but is not a supported use case. S4 must test mode changes at idle, not require mid-burst CPOL changes, and record the residual protocol risk. |
| `G2-R3` | Accepted. Two-flop reset synchronizer; `PRESETn` deasserts to `rst_sync_n` after two `PCLK` edges. S1's "1 PCLK" reset-recovery line means one `PCLK` after `rst_sync_n` releases. S4/S6 reset tests must wait for `rst_sync_n` (or two `PCLK` edges after `PRESETn`) before checking outputs. No interface change. |
| `G2-R4` | Accepted. The 16x8 FIFO data arrays reset to 0 for deterministic simulation/formal; pointers, levels, and flags reset as specified. |
| `G2-R5` | Accepted. A `TX_DATA` push at an ACTIVE boundary with a pre-cycle empty FIFO is accepted into the FIFO but does not start a frame in that cycle; the burst ends and restarts after `CS_HOLD`. S4 must cover this exact boundary case. |
| `G2-R6` | Accepted. Interrupt flags are registered; `spi_irq` is combinational from the registered flags/enables. An event at a `PCLK` edge is visible in the next cycle. S4/S6 must sample IRQ after the edge, not combinationally in the same cycle as the event. |
| `G2-R7` | Accepted. CPHA=1 preloads `tx_shift` at frame start and drives the first bit at edge 0; this preserves the observable behavior without an extra holding register. |
| `G2-R8` | Accepted. During `CS_HOLD` the RTL keeps `BUSY=1`, CS low, and the latched CPOL, per F-023. S4/S6 must not compare the S1 model's coarse `busy`/`cs_n`/`sclk_idle_level` fields during `CS_HOLD`; use the waveform checker and the F-023 definition instead. |
| `P6b` | Accepted as a budget clarification. P6a flag-to-IRQ is 2 levels (~2.5 ns); P6b event-to-flag is 4-5 levels (~4.5 ns). The S2 "P6 <= 3 levels" wording is interpreted as the flag-to-IRQ path; the combined event-to-IRQ path is still well under 20 ns. No RTL change. |

---

## 2. Consequences for S4/S5/S6

- **S4** must add coverage for APB boundary writes (`G2-R1`), the empty-FIFO
  `TX_DATA` boundary case (`G2-R5`), idle-time mode changes (`G2-R2`), and
  reset-release timing that waits for `rst_sync_n` (`G2-R3`). It must sample
  IRQ after the flag edge (`G2-R6`) and must not compare the S1 model's coarse
  `busy`/`cs_n`/`sclk_idle_level` fields during `CS_HOLD` (`G2-R8`). It must
  record the residual protocol risk for a mid-burst CPOL change (`G2-R2`).
- **S5** implements the accepted S3 policy without changing the RTL
  architecture: APB priority at the boundary, pre-cycle FIFO availability,
  registered interrupt flags, the reset synchronizer, and the `CS_HOLD`
  behavior.
- **S6** must follow the same reset and IRQ sampling rules and use the
  waveform checker for the `CS_HOLD` window.

---

## 3. No design change

This disposition record is a review artifact. It does not change:

- the G1 pin list, register map, or `F-001..F-048`;
- the S3 module partition, RTL structure, FIFO/engine behavior, or reset
  strategy;
- the P1-P6 timing estimates or the S2 area/timing budget.

The human G2 approval is still required via `rtlctl gate SPI_MASTER G2 --by
<reviewer>`. This file does not mark the gate approved.
