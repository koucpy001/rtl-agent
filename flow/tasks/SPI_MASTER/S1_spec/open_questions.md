# Open Questions: SPI_MASTER S1

| Field | Value |
|---|---|
| Task | `SPI_MASTER` |
| Stage | `S1_spec` |
| Gate | `G1` |
| Owner | `spec-modeler` |
| Status | Resolved at G1 |
| Mirrored in | `flow/tasks/SPI_MASTER/S1_spec/manifest.yaml` |

This file records the questions that could not be resolved from `task.yaml` and
the S0 intake, together with their G1 resolutions. The human reviewer accepted
every proposed default; the baseline in `spec.md`, `regmap.yaml`, and `model.py`
is unchanged. A future change to an interface signal or a register field
requires a new G1 review.

**G1 resolution:** The human reviewer accepted the proposed default for `Q1`
through `Q11`. The Resolution log at the end of this file is the authoritative
record.

## Summary

| ID | Topic | Proposed default | Affects regmap | Status |
|---|---|---|---|---|
| `Q1` | SCLK divider width and encoding | 16-bit `DIV`; half-period `(DIV + 1)` `PCLK` cycles | Yes (`CLK_DIV`) | resolved |
| `Q2` | CS behavior between back-to-back frames | CS stays low while TX FIFO is non-empty at frame boundaries | No | resolved |
| `Q3` | Transfer-done interrupt meaning | `TX_DONE` sets after every completed 8-bit frame, same `PCLK` cycle as RX push/discard, after the final SCLK edge | No | resolved |
| `Q4` | Error interrupt sources | `TX_OVF` and `RX_OVF`; RX empty read returns 0 with no flag | Yes (`INT_STATUS`, `INT_EN`) | resolved |
| `Q5` | `ENABLE = 0` behavior and FIFO retention | Orderly stop after current frame; FIFOs retained; preload allowed | No | resolved |
| `Q6` | Interrupt flag semantics, thresholds, and race | Event on false-to-true; W1C; set wins; `TX_THRESH = 0`, `RX_THRESH = 1` | Yes (threshold resets) | resolved |
| `Q7` | `PSLVERR` and invalid-access policy | `PSLVERR` tied low; invalid accesses ignored | No | resolved |
| `Q8` | Loopback control and latching | `CTRL.LOOPBACK` bit; internal mux; latched at frame start | Yes (`CTRL`) | resolved |
| `Q9` | Bit order | Fixed MSB first; no LSB-first bit | Yes if configurable | resolved |
| `Q10` | IRQ polarity and type | Active-high level | Interface only | resolved |
| `Q11` | Configuration latching while busy | Mode, divider, and loopback latched at frame start | No | resolved |

---

## Q1: SCLK divider width and encoding

**Question:** What width and encoding should `CLK_DIV.DIV` use?

**Context:** The task requires a programmable SCLK divider and a maximum SCLK of
`PCLK / 2`. The required minimum SCLK and the divider field width are not
specified.

**Proposed default:**

- `CLK_DIV.DIV` is 16 bits at `CLK_DIV[15:0]`, reset `0x0000`.
- The SCLK half-period is `(DIV + 1)` `PCLK` cycles.
- `f_sclk = f_pclk / (2 * (DIV + 1))`.
- `DIV = 0` gives `f_pclk / 2` (25 MHz at 50 MHz).
- `DIV = 65535` gives `f_pclk / 131072` (381.47 Hz at 50 MHz).

**Alternatives:**

- 8-bit `DIV`, minimum SCLK about 97.66 kHz at 50 MHz.
- A logarithmic divider encoding.
- A fixed divide-by-2N encoding with no `+ 1` offset.

**Impact if changed:** `CLK_DIV` field width and reset value, `F-013`,
divider coverage bins, and minimum-SCLK tests. No interface signal changes.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q2: CS behavior between back-to-back frames

**Question:** Should `spi_cs_n` remain low across consecutive frames in a burst,
or should it pulse high between every frame?

**Context:** The block has a single active-low CS and a 16-deep TX FIFO. The
task does not state whether a FIFO burst is one CS assertion or one CS pulse per
byte.

**Proposed default:**

- `spi_cs_n` remains low across consecutive frames while the TX FIFO is
  non-empty at each frame boundary.
- When the TX FIFO is empty at a frame boundary, `spi_cs_n` deasserts no earlier
  than one SCLK half-period after the last SCLK edge of the final frame.
- There is no per-frame CS pulse and no programmable inter-frame gap.

**Alternatives:**

- Deassert CS for at least one SCLK half-period between every frame.
- Add a control bit to select burst-CS or per-frame-CS behavior. This would
  change the register map.

**Impact if changed:** `F-016`, `F-022`, CS waveform assertions, throughput
calculations, and slave compatibility. No interface signal changes; a
configurable gap would add a register field.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q3: Transfer-done interrupt meaning

**Question:** Does `TX_DONE` mean "one 8-bit frame completed" or "the burst
finished and CS deasserted"?

**Context:** The task requires an interrupt for transfer done. With FIFO
streaming, both interpretations are useful.

**Proposed default:**

- `INT_STATUS.TX_DONE` sets after every completed 8-bit frame, when the eighth
  bit has been sampled.
- The flag is sticky and W1C. A 16-frame burst can produce up to 16 set events;
  if software does not clear between frames, the flag remains set as one bit.

**Alternatives:**

- Set `TX_DONE` once when the TX FIFO is empty and `spi_cs_n` deasserts at the
  end of a burst.
- Provide both a per-frame flag and a burst-done flag. This would add an
  `INT_STATUS`/`INT_EN` bit.

**Impact if changed:** `F-036`, interrupt tests, ISR rate, and software
batching. The register map changes only if a second done flag is added.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

**Resolution (G1):** Accepted proposed default at G1. `TX_DONE` sets at frame
completion, in the same `PCLK` cycle as the RX push or discard, after the final
SCLK edge. This is the timing used by F-036.

---

## Q4: Error interrupt sources

**Question:** Which error events should set the error interrupt, and should the
error be one aggregated bit or separate source bits?

**Context:** The task requires an interrupt for "error" but does not define the
error sources. The block has FIFO overflow and underflow possibilities and APB
access errors.

**Proposed default:**

- `INT_STATUS.TX_OVF` sets when a `TX_DATA` write is ignored because the TX
  FIFO is full.
- `INT_STATUS.RX_OVF` sets when a received byte is discarded because the RX
  FIFO is full.
- `TX_OVF` and `RX_OVF` are separate sticky W1C bits with separate `INT_EN`
  bits.
- A read of `RX_DATA` while empty returns `0x00`, does not change FIFO state,
  and sets no flag. There is no RX underflow error.
- A TX FIFO that empties during a frame is not an error.
- Invalid APB accesses are not reported as errors (`Q7`).

**Alternatives:**

- One aggregated `ERROR` bit plus an `ERROR_SRC` register.
- Add an RX underflow flag for empty `RX_DATA` reads.
- Add an APB error flag driven by `PSLVERR`.

**Impact if changed:** `INT_STATUS` and `INT_EN` field definitions, error
injection tests, and ISR software. This is a register-map change.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q5: `ENABLE = 0` behavior and FIFO retention

**Question:** Does clearing `CTRL.ENABLE` abort the current frame, complete it,
or freeze it? Are the FIFOs retained or flushed? Can software preload the TX
FIFO while disabled?

**Context:** The task does not define disable or soft-reset behavior. The block
needs a deterministic recovery path.

**Proposed default:**

- A 1-to-0 write to `CTRL.ENABLE` requests an orderly stop.
- The frame in progress, if any, completes normally.
- No new frame starts while `ENABLE` remains 0.
- `spi_cs_n` deasserts at the end of the frame.
- Both FIFOs retain their contents; `ENABLE = 0` does not flush them.
- `TX_DATA` writes are accepted while `ENABLE = 0` so software can preload.
- Only reset clears the FIFOs.
- If `ENABLE` is set again before the frame completes, normal operation resumes
  after that frame.

**Alternatives:**

- Immediate abort: stop SCLK and deassert CS at once, and optionally flush the
  FIFOs.
- Freeze the frame and resume on re-enable.
- Ignore `TX_DATA` writes while disabled.

**Impact if changed:** `F-024`, `F-032`, `F-033`, disable/recovery tests, and
software sequencing. A flush control bit would change the register map.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q6: Interrupt flag semantics, thresholds, and race

**Question:** Are threshold flags level-sensitive or event-sticky? What are the
reset threshold values? What happens when a flag is cleared while its condition
is still true, or when a set event and a W1C write collide?

**Context:** The task requires TX threshold, RX threshold, transfer-done, and
error interrupts, but does not define clear semantics or threshold defaults.

**Proposed default:**

- `TX_THRESH` sets when a TX FIFO pop changes `TX_LEVEL <= TX_THRESH` from
  false to true.
- `RX_THRESH` sets when an RX FIFO push changes `RX_LEVEL >= RX_THRESH` from
  false to true.
- Flags are sticky and W1C. A read does not clear a flag.
- A set event in the same `PCLK` cycle as a W1C write leaves the flag set.
- A threshold write changes the comparison value but does not itself set the
  flag. The event history is re-based to the new condition.
- A condition that is already true and never becomes false produces no event;
  the flag is edge-triggered, not level-sensitive.
- Clearing a threshold flag while the condition remains true does not reassert
  it until the condition goes false and then true again.
- Flags set and remain visible regardless of `INT_EN`; `INT_EN` only masks
  `spi_irq`.
- Reset values: `TX_THRESH = 0`, `RX_THRESH = 1`.

**Alternatives:**

- Level-sensitive status: the flag follows the condition and clears only when
  software services the FIFO.
- Re-set a cleared flag on the next `PCLK` while the condition is true.
- Different reset thresholds, such as `TX_THRESH = 8`, `RX_THRESH = 8`.

**Impact if changed:** `F-035`, `F-038`, `F-041`, threshold reset values, and
ISR tests. Reset-value changes are register-map changes.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q7: `PSLVERR` and invalid-access policy

**Question:** Should `PSLVERR` ever assert? How should unmapped, reserved,
unaligned, read-only-write, and write-only-read accesses behave?

**Context:** APB3 includes `PSLVERR`, but the task does not require APB error
reporting. The block has unused address space and reserved bits.

**Proposed default:**

- `PSLVERR` is tied low for every access.
- Unmapped and reserved addresses are ignored: reads return `0x0000_0000`,
  writes have no side effect.
- Unaligned accesses (`PADDR[1:0] != 00`) are ignored in the same way.
- Writes to read-only fields are ignored.
- Reads of write-only fields return `0x0000_0000` and have no side effect.
- A reset during an access terminates it without a side effect.

**Alternatives:**

- Assert `PSLVERR` for unmapped, reserved, or unaligned accesses.
- Assert `PSLVERR` for writes to read-only registers.
- Add an APB error flag to `INT_STATUS`.

**Impact if changed:** `F-003`, `F-004`, `F-046`, APB error tests, and
`spi_irq` behavior if an APB error flag is added. The latter is a register-map
change.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q8: Loopback control and latching

**Question:** Where should the loopback control live, what exactly does it mux,
and when does a change take effect?

**Context:** The task requires internal loopback with MISO driven from MOSI for
test. The control bit placement and mid-frame behavior are not specified.

**Proposed default:**

- `CTRL.LOOPBACK` is bit 3.
- When `LOOPBACK = 1`, the receive sampler input is `spi_mosi` instead of
  `spi_miso`.
- `spi_mosi` continues to drive the external pin; the mux is internal to the
  receive path.
- `LOOPBACK` is latched at frame start. A mid-frame write affects the next
  frame only.
- In loopback, the received byte equals the transmitted byte unless `RX_OVF`
  discards it.

**Alternatives:**

- Put loopback in a separate register.
- Change the mux immediately, even mid-frame.
- Drive the `spi_miso` pin from `spi_mosi` in loopback (pad-level loopback).

**Impact if changed:** `CTRL` field map, `F-021`, `F-026`, and loopback tests.
A separate register is a register-map change.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q9: Bit order

**Question:** Is the frame order fixed MSB-first, or should LSB-first be
configurable?

**Context:** The task specifies 8-bit frames but not bit order. Most SPI
masters default to MSB-first, but LSB-first is a real device option.

**Proposed default:**

- Frames are fixed MSB-first.
- No LSB-first control bit is implemented.

**Alternatives:**

- Add `CTRL.LSBFIRST` (for example bit 4). Reset 0 selects MSB-first; 1 selects
  LSB-first.
- Fix LSB-first (not recommended for this task).

**Impact if changed:** `F-017`, `F-019`, `F-020`, bit-order tests, and the
`CTRL` register map if a control bit is added.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q10: IRQ polarity and type

**Question:** Is `spi_irq` active-high level, active-low level, or a pulse?

**Context:** The task requires an interrupt output but not its polarity or
electrical type.

**Proposed default:**

- `spi_irq` is active-high level.
- `spi_irq = |(INT_STATUS & INT_EN)`.
- Reset value is 0.
- The output is not open-drain and is not a pulse.

**Alternatives:**

- Active-low level.
- Active-high pulse with a defined width.
- Open-drain output.

**Impact if changed:** signal table, `F-040`, interrupt integration, and
verification. No register-map change unless a polarity control bit is added.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Q11: Configuration latching while busy

**Question:** What happens if software changes `CTRL.MODE`, `CTRL.LOOPBACK`, or
`CLK_DIV.DIV` while a frame is active?

**Context:** The task does not specify whether configuration is live or
latched. A mid-frame mode or divider change can corrupt a frame if applied
immediately.

**Proposed default:**

- `CTRL.MODE`, `CTRL.LOOPBACK`, and `CLK_DIV.DIV` are latched at the start of
  every frame.
- A write while `STATUS.BUSY = 1` affects only frames that start after the
  write.
- The frame in progress is unchanged.
- Software is expected to change these fields while `BUSY = 0`.

**Alternatives:**

- Apply changes immediately; the frame in progress may be corrupted.
- Ignore config writes while `BUSY = 1`.

**Impact if changed:** `F-015`, `F-026`, config-race tests, and software
sequencing. No register-map change.

**Decision owner:** human reviewer at G1.

**Status:** resolved at G1 (accepted proposed default).

---

## Resolution log

The G1 reviewer recorded the following decisions. The stage manifest
`open_questions` entries mirror these decisions with `status: resolved` and a
`resolution` string.

| ID | Decision | Resolved by | Date | Notes |
|---|---|---|---|---|
| `Q1` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | 16-bit `CLK_DIV.DIV`; half-period `(DIV + 1)` `PCLK` cycles. |
| `Q2` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | CS stays low for a burst while `ENABLE = 1` and TX FIFO is non-empty at frame boundaries. |
| `Q3` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | `TX_DONE` sets at frame completion, same `PCLK` cycle as RX push/discard, after the final SCLK edge. |
| `Q4` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | Separate `TX_OVF`/`RX_OVF`; no RX underflow flag; no APB error flag. |
| `Q5` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | Orderly stop; FIFOs retained; preload allowed; only reset clears FIFOs. |
| `Q6` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | Event-sticky false-to-true; W1C; set wins; reset thresholds 0 and 1. |
| `Q7` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | `PSLVERR` tied low; invalid accesses ignored with no side effects. |
| `Q8` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | `CTRL.LOOPBACK` bit 3; internal mux; latched at frame start. |
| `Q9` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | Fixed MSB-first; no LSB-first control bit. |
| `Q10` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | Active-high level IRQ; reset 0; not open-drain and not a pulse. |
| `Q11` | Accepted proposed default at G1 | G1 reviewer | 2026-12-09 | Mode, loopback, and divider latched at frame start. |
