# Approved coverage waivers — SPI_MASTER S6 Phase 2b/3

Status: **approved** by the G3/ACCEPT reviewer on **2026-12-10**.

Approval record: both proposals below were approved as logically impossible
under F-030 and the G2-approved pre-cycle FIFO policy. They are counted as
approved waivers in the S6/S8 coverage disposition; the bins remain registered
in `S4_vplan/coverage.yaml` and are not deleted.

The authoritative inventory is `S4_vplan/coverage.yaml`; this file records two
CX-004 cross bins that the directed/random suite cannot reach under the frozen
specification and G2-approved microarchitecture.

## Current closure state

- Functional: `217/217` bins hit.
- Cross: `102/104` bins hit plus `2` approved waivers (`104/104` accounting).
- Open: none.
- `W-COV-001` remains approved metadata for the unregistered
  `mode_change_during_burst_cpol_flip` special case. It does not cover either
  CX-004 bin below; all 24 registered CX-001 mode/div bins are hit.

## CW-PROP-001 — `CX-004/rx_full0_discard`

**Claim:** unreachable under the frozen specification.

**Why:** `rx_full0` means the RX FIFO occupancy at the start of the completion
cycle is less than 16. F-030 requires a completed frame to push the received
byte when the RX FIFO is not full. `spi_fifo.sv` implements
`push_ok = rst_sync_n && push && (level_q != FULL_LEVEL)`, so with
`level_q < 16` the push is accepted and the byte cannot be discarded. Discard
(`RX_OVF`) is generated only by `frame_complete && !rx_push_ok`, which requires
`level_q == 16`. The pre-cycle occupancy policy (S2-A1 / G2-R1) explicitly
forbids a same-cycle bypass from changing this qualification.

**Evidence:**
- `S1_spec/spec.md` F-030 and section 6.2.
- `S3_microarch/microarch.md` sections 6.3, 6.4, and 5.5.
- `S5_rtl/rtl/core/spi_fifo.sv`: `push_ok` qualification.
- `S5_rtl/rtl/core/spi_apb_regs.sv`: `rx_ovf_set = frame_complete && !rx_push_ok`.
- Directed observation: `CX-004/rx_full0_push` is hit by
  `test_spi_cov_cx004_cx007_rx_full`; no sequence produces a discard at
  occupancy < 16.

**Owner:** `verif-planner`
**Review point:** G3 / ACCEPT
**Approved disposition:** waive this cross bin as logically impossible; the bin
remains in `coverage.yaml`.

## CW-PROP-002 — `CX-004/rx_full1_push`

**Claim:** unreachable under the frozen specification and approved pre-cycle
FIFO policy.

**Why:** `rx_full1` means `level_q == 16` at the start of the completion cycle.
The RX FIFO push is qualified by the pre-cycle occupancy, so `push_ok` is false
even if an `RX_DATA` read performs a pop in the same cycle. G2-R1 states that a
same-cycle read uses the pre-cycle head and that the push is rejected when the
pre-cycle FIFO is full, setting `RX_OVF`. Therefore the completion outcome is
always discard, never push.

**Evidence:**
- `S1_spec/spec.md` F-030, F-038, section 6.2.
- `S3_microarch/microarch.md` sections 5.5 and 6.3.
- `S5_rtl/rtl/core/spi_fifo.sv`: `push_ok` uses `level_q` at the start of the
  cycle.
- Directed observation: `CX-004/rx_full1_discard` is hit by
  `test_spi_cov_cx004_cx007_rx_full`; the same-cycle `RX_DATA` read case is
  covered by VS-010 / `test_spi_full.test_vs010_rx_read_at_completion_full`.

**Owner:** `verif-planner`
**Review point:** G3 / ACCEPT
**Approved disposition:** waive this cross bin as logically impossible; the bin
remains in `coverage.yaml`.

## Approval record

Both `CW-PROP-001` and `CW-PROP-002` were approved by the G3/ACCEPT reviewer on
2026-12-10. No `coverage.yaml` change is required; the two bins remain
registered and S8 records the disposition.
