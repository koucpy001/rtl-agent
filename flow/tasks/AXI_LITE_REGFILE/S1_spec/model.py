#!/usr/bin/env python3
"""Reference model for AXI_LITE_REGFILE.

Register reads and writes are transaction-level. The IRQ input path is modeled
cycle-by-cycle: each call to sample_irq_src() represents exactly one aclk sample
of the asynchronous irq_src_i input, including the 2FF synchronizer, the
second-stage edge detect, and the post-reset arming behavior.

Cycle accuracy
--------------
This model is **transaction-level for registers and cycle-aware for the IRQ
synchronizer**.

Modeled exactly:
  * register read/write access rules, reset values, and byte strobes;
  * address decode, OKAY / SLVERR / DECERR responses;
  * W1C clearing and sticky IRQ_STATUS bits;
  * irq_src_i -> ff1 -> ff2 2FF synchronization;
  * edge detect on ff2 vs ff2_q;
  * per-bit reset arming: arming evaluates the current ff2 at the aclk edge
    (not a next-state value); a bit held high through reset stays unarmed until
    its synchronized input is observed low and then high; other bits with a
    synchronized low arm normally;
  * IRQ_ENABLE masking and the combinational irq_o equation.

Not modeled:
  * AXI handshake timing, READY/VALID cycles, response latency, or backpressure.
    The fixed 2-cycle response is documented by WRITE_LATENCY=2 and
    READ_LATENCY=2 and modeled by the TB, not by this transaction model;
  * metastability and the analog timing of the asynchronous input relative to
    aclk; the model uses ideal discrete samples;
  * the internal 2FF reset synchronizer's analog release window; reset()
    represents the post-release architectural state;
  * same-edge ordering is transaction-level and caller-ordered:
      - write() then read() models read-after-write at the AR edge (a T write
        is visible to a T read whose data is sampled at T+1);
      - read() then write() models a T read followed by a T+1 write (the read
        returns the pre-edge old value);
      - write() then sample_irq_src() models synchronized set-wins;
      - sample_irq_src() then read() models a T set visible to the read;
        read() then sample_irq_src() models a T+1 set not visible to the read;
  * X propagation and asynchronous reset timing.

Public API
----------
    reset()
    read(addr) -> (data, resp)
    write(addr, data, strb=0xF) -> resp
    sample_irq_src(raw) -> rising_mask
    irq_o() -> int
    status() -> int
    read_reg(name) / write_reg(name, data, strb=0xF)

sample_irq_src() must be called at most once per aclk cycle. Response encoding:
OKAY=0, SLVERR=2, DECERR=3. Timing constants: WRITE_LATENCY=2, READ_LATENCY=2;
the TB models the T/T+1/T+2 response pipeline.

Run the self-test:
    python3 flow/tasks/AXI_LITE_REGFILE/S1_spec/model.py
"""

from __future__ import annotations

import sys
import traceback
from pathlib import Path
from typing import Dict, Tuple

# ---------------------------------------------------------------------------
# Response encoding and address map (must match regmap.yaml)
# ---------------------------------------------------------------------------

OKAY = 0
SLVERR = 2
DECERR = 3

ADDR_MASK = 0xFFF
DATA_MASK = 0xFFFF_FFFF
STRB_MASK = 0xF
IRQ_MASK = 0xF

# Fixed AXI response timing contract. The TB models the T/T+1/T+2 pipeline;
# the transaction-level model does not model cycles or handshake timing.
WRITE_LATENCY = 2
READ_LATENCY = 2

REG_ID = 0x000
REG_SCRATCH = 0x004
REG_CTRL = 0x008
REG_STATUS = 0x00C
REG_IRQ_STATUS = 0x010
REG_IRQ_ENABLE = 0x014
REG_SCRATCH2 = 0x018
REG_VERSION = 0x01C

REG_OFFSETS: Dict[str, int] = {
    "ID": REG_ID,
    "SCRATCH": REG_SCRATCH,
    "CTRL": REG_CTRL,
    "STATUS": REG_STATUS,
    "IRQ_STATUS": REG_IRQ_STATUS,
    "IRQ_ENABLE": REG_IRQ_ENABLE,
    "SCRATCH2": REG_SCRATCH2,
    "VERSION": REG_VERSION,
}

REG_ACCESS: Dict[int, str] = {
    REG_ID: "RO",
    REG_SCRATCH: "RW",
    REG_CTRL: "RW",
    REG_STATUS: "RO",
    REG_IRQ_STATUS: "W1C",
    REG_IRQ_ENABLE: "RW",
    REG_SCRATCH2: "RW",
    REG_VERSION: "RO",
}

_MAPPED = frozenset(REG_OFFSETS.values())

ID_VALUE = 0x4158_494C
VERSION_VALUE = 0x0001_0000


def _is_mapped(addr: int) -> bool:
    """Return True when addr is word-aligned and in the implemented map."""
    return (addr & 0x3) == 0 and addr in _MAPPED


def _merge_bytes(old: int, data: int, strb: int) -> int:
    """Apply byte strobes: selected bytes come from data, others from old."""
    result = 0
    for lane in range(4):
        mask = 0xFF << (8 * lane)
        if strb & (1 << lane):
            result |= data & mask
        else:
            result |= old & mask
    return result & DATA_MASK


class RegFileModel:
    """Transaction-level registers with a cycle-aware IRQ synchronizer."""

    def __init__(self) -> None:
        self.reset()

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def reset(self) -> None:
        """Reset registers and the IRQ synchronizer/arming state."""
        self.scratch = 0
        self.scratch2 = 0
        self.ctrl_enable = 0
        self.irq_status = 0
        self.irq_enable = 0

        # IRQ synchronizer and arming state.
        self.sync_ff1 = 0
        self.sync_ff2 = 0
        self.sync_q = 0
        self.arm_count = 0
        self.armed = [False, False, False, False]

    # ------------------------------------------------------------------
    # Register transactions
    # ------------------------------------------------------------------

    def read(self, addr: int) -> Tuple[int, int]:
        """Return (data, resp) for a read transaction at byte address addr.

        Call order models same-edge visibility: write() then read() is
        read-after-write at the AR edge (T write visible to T read); read()
        then write() is a T read followed by a T+1 write (pre-edge old value).
        """
        addr &= ADDR_MASK
        if not _is_mapped(addr):
            return 0, DECERR

        if addr == REG_ID:
            return ID_VALUE, OKAY
        if addr == REG_SCRATCH:
            return self.scratch, OKAY
        if addr == REG_CTRL:
            return self.ctrl_enable & 0x1, OKAY
        if addr == REG_STATUS:
            return self.status(), OKAY
        if addr == REG_IRQ_STATUS:
            return self.irq_status & IRQ_MASK, OKAY
        if addr == REG_IRQ_ENABLE:
            return self.irq_enable & IRQ_MASK, OKAY
        if addr == REG_SCRATCH2:
            return self.scratch2, OKAY
        if addr == REG_VERSION:
            return VERSION_VALUE, OKAY

        # Unreachable while REG_OFFSETS and _MAPPED stay in sync.
        return 0, DECERR

    def write(self, addr: int, data: int, strb: int = 0xF) -> int:
        """Apply a write transaction immediately and return the response code.

        Same-edge ordering is caller-ordered: write() then read() models
        read-after-write at the AR edge; read() then write() models a T read
        followed by a T+1 write (pre-edge old value). For a same-edge W1C
        clear and synchronized IRQ set, call write() first and sample_irq_src()
        second; the synchronized set then wins.
        """
        addr &= ADDR_MASK
        data &= DATA_MASK
        strb &= STRB_MASK

        if not _is_mapped(addr):
            return DECERR

        access = REG_ACCESS[addr]
        if access == "RO":
            return SLVERR

        if addr == REG_SCRATCH:
            self.scratch = _merge_bytes(self.scratch, data, strb)
        elif addr == REG_SCRATCH2:
            self.scratch2 = _merge_bytes(self.scratch2, data, strb)
        elif addr == REG_CTRL:
            if strb & 0x1:
                self.ctrl_enable = data & 0x1
        elif addr == REG_IRQ_ENABLE:
            if strb & 0x1:
                self.irq_enable = data & IRQ_MASK
        elif addr == REG_IRQ_STATUS:
            if strb & 0x1:
                self.irq_status &= ~(data & IRQ_MASK)

        return OKAY

    # ------------------------------------------------------------------
    # IRQ synchronizer and arming
    # ------------------------------------------------------------------

    def sample_irq_src(self, raw: int) -> int:
        """Model exactly one aclk sample of the asynchronous irq_src_i input.

        The chain is irq_src_i -> ff1 -> ff2. The edge is detected on the
        current ff2 versus the previous ff2_q. Each bit must be armed before
        its synchronized 0-to-1 can set IRQ_STATUS. Arming evaluates the
        current ff2 at this aclk edge, not a next-state value. Returns the
        per-bit rising-edge mask.
        """
        raw &= IRQ_MASK

        rising = 0
        for bit in range(4):
            mask = 1 << bit
            if self.armed[bit] and (self.sync_ff2 & mask) and not (self.sync_q & mask):
                rising |= mask
        self.irq_status = (self.irq_status | rising) & IRQ_MASK

        next_ff1 = raw
        next_ff2 = self.sync_ff1
        next_sync_q = self.sync_ff2

        if self.arm_count < 2:
            self.arm_count += 1
        else:
            for bit in range(4):
                if not (self.sync_ff2 & (1 << bit)):
                    self.armed[bit] = True

        self.sync_ff1 = next_ff1
        self.sync_ff2 = next_ff2
        self.sync_q = next_sync_q
        return rising

    def irq_o(self) -> int:
        """Return the combinational interrupt output, 0 or 1."""
        return 1 if (self.irq_status & self.irq_enable & IRQ_MASK) else 0

    def status(self) -> int:
        """Return the 32-bit STATUS register value."""
        return (self.ctrl_enable & 0x1) | (self.irq_o() << 1)

    # ------------------------------------------------------------------
    # Name-based convenience helpers for the TB
    # ------------------------------------------------------------------

    def read_reg(self, name: str) -> Tuple[int, int]:
        """Read a register by its regmap name."""
        return self.read(REG_OFFSETS[name])

    def write_reg(self, name: str, data: int, strb: int = 0xF) -> int:
        """Write a register by its regmap name."""
        return self.write(REG_OFFSETS[name], data, strb)


def _check(condition: bool, message: str) -> None:
    if not condition:
        raise AssertionError(message)


def _expect_read(model: RegFileModel, addr: int, data: int, resp: int, label: str) -> None:
    got = model.read(addr)
    expected = (data, resp)
    _check(got == expected, f"{label}: expected {expected}, got {got}")


def _arm(model: RegFileModel, max_samples: int = 8) -> None:
    """Drive synchronized low until all four IRQ bits are armed."""
    for _ in range(max_samples):
        if all(model.armed):
            return
        model.sample_irq_src(0)
    raise AssertionError("IRQ path did not arm after reset")


def _sample_until_rising(
    model: RegFileModel, raw: int, max_samples: int = 8
) -> int:
    """Sample raw until a synchronized rising edge is reported."""
    rising = 0
    for _ in range(max_samples):
        rising = model.sample_irq_src(raw)
        if rising:
            return rising
    raise AssertionError(f"no synchronized rising edge for raw=0x{raw:X}")


def _drop(model: RegFileModel, samples: int = 3) -> None:
    """Drive low long enough to flush the 2FF pipeline and ff2_q."""
    for _ in range(samples):
        model.sample_irq_src(0)


def selftest() -> None:
    """Deterministic self-test of registers, strobes, errors, and IRQ rules."""
    _check((OKAY, SLVERR, DECERR) == (0, 2, 3), "response encoding")

    model = RegFileModel()

    # Reset values.
    _expect_read(model, REG_ID, 0x4158_494C, OKAY, "ID reset")
    _expect_read(model, REG_SCRATCH, 0, OKAY, "SCRATCH reset")
    _expect_read(model, REG_CTRL, 0, OKAY, "CTRL reset")
    _expect_read(model, REG_STATUS, 0, OKAY, "STATUS reset")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "IRQ_STATUS reset")
    _expect_read(model, REG_IRQ_ENABLE, 0, OKAY, "IRQ_ENABLE reset")
    _expect_read(model, REG_SCRATCH2, 0, OKAY, "SCRATCH2 reset")
    _expect_read(model, REG_VERSION, 0x0001_0000, OKAY, "VERSION reset")
    _check(model.irq_o() == 0, "irq_o reset")
    _check(model.status() == 0, "status reset")
    _check(model.sync_ff1 == 0, "sync_ff1 reset")
    _check(model.sync_ff2 == 0, "sync_ff2 reset")
    _check(model.sync_q == 0, "sync_q reset")
    _check(model.arm_count == 0, "arm_count reset")
    _check(model.armed == [False, False, False, False], "armed reset")

    # Read-only registers reject writes and keep their values.
    _check(model.write(REG_ID, 0xDEAD_BEEF) == SLVERR, "ID write response")
    _expect_read(model, REG_ID, 0x4158_494C, OKAY, "ID after write")
    _check(model.write(REG_STATUS, 0xFFFF_FFFF) == SLVERR, "STATUS write response")
    _expect_read(model, REG_STATUS, 0, OKAY, "STATUS after write")
    _check(model.write(REG_VERSION, 0) == SLVERR, "VERSION write response")
    _expect_read(model, REG_VERSION, 0x0001_0000, OKAY, "VERSION after write")
    _check(model.write(REG_ID, 0, 0x0) == SLVERR, "ID zero-strobe write response")

    # SCRATCH byte strobes.
    _check(model.write(REG_SCRATCH, 0xAABB_CCDD) == OKAY, "SCRATCH full write")
    _expect_read(model, REG_SCRATCH, 0xAABB_CCDD, OKAY, "SCRATCH full read")
    _check(model.write(REG_SCRATCH, 0x1122_3344, 0x2) == OKAY, "SCRATCH lane 1 write")
    _expect_read(model, REG_SCRATCH, 0xAABB_33DD, OKAY, "SCRATCH lane 1 result")
    _check(model.write(REG_SCRATCH, 0xFFFF_FFFF, 0x0) == OKAY, "SCRATCH zero strobe")
    _expect_read(model, REG_SCRATCH, 0xAABB_33DD, OKAY, "SCRATCH zero strobe result")
    _check(model.write(REG_SCRATCH, 0x0000_0000, 0x5) == OKAY, "SCRATCH lanes 0 and 2")
    _expect_read(model, REG_SCRATCH, 0xAA00_3300, OKAY, "SCRATCH lanes 0 and 2 result")

    # SCRATCH2 byte strobes.
    _check(model.write(REG_SCRATCH2, 0x1234_5678) == OKAY, "SCRATCH2 full write")
    _expect_read(model, REG_SCRATCH2, 0x1234_5678, OKAY, "SCRATCH2 full read")
    _check(model.write(REG_SCRATCH2, 0xFEDC_BA98, 0x8) == OKAY, "SCRATCH2 lane 3 write")
    _expect_read(model, REG_SCRATCH2, 0xFE34_5678, OKAY, "SCRATCH2 lane 3 result")

    # CTRL and STATUS.
    model.reset()
    _check(model.write(REG_CTRL, 0xFFFF_FFFF) == OKAY, "CTRL write")
    _expect_read(model, REG_CTRL, 1, OKAY, "CTRL enable set")
    _expect_read(model, REG_STATUS, 1, OKAY, "STATUS follows CTRL")
    _check(model.write(REG_CTRL, 0xFFFF_FFFE, 0x1) == OKAY, "CTRL clear enable")
    _expect_read(model, REG_CTRL, 0, OKAY, "CTRL enable clear")
    _expect_read(model, REG_STATUS, 0, OKAY, "STATUS follows CTRL clear")
    _check(model.write(REG_CTRL, 0xFFFF_FFFF, 0xE) == OKAY, "CTRL upper lanes")
    _expect_read(model, REG_CTRL, 0, OKAY, "CTRL upper lanes no effect")
    _check(model.write(REG_CTRL, 1, 0x1) == OKAY, "CTRL set again")
    _expect_read(model, REG_CTRL, 1, OKAY, "CTRL set again read")

    # IRQ_ENABLE.
    model.reset()
    _check(model.write(REG_IRQ_ENABLE, 0xFFFF_FFFF) == OKAY, "IRQ_ENABLE write")
    _expect_read(model, REG_IRQ_ENABLE, 0xF, OKAY, "IRQ_ENABLE low nibble")
    _check(model.write(REG_IRQ_ENABLE, 0, 0xE) == OKAY, "IRQ_ENABLE upper lanes")
    _expect_read(model, REG_IRQ_ENABLE, 0xF, OKAY, "IRQ_ENABLE upper lanes no effect")
    _check(model.write(REG_IRQ_ENABLE, 0x5, 0x1) == OKAY, "IRQ_ENABLE update")
    _expect_read(model, REG_IRQ_ENABLE, 0x5, OKAY, "IRQ_ENABLE update read")

    # Address decode errors.
    model.reset()
    _expect_read(model, 0x001, 0, DECERR, "misaligned read 0x001")
    _check(model.write(0x001, 0xFFFF_FFFF) == DECERR, "misaligned write 0x001")
    _expect_read(model, REG_SCRATCH, 0, OKAY, "misaligned write no effect")
    _expect_read(model, 0x020, 0, DECERR, "unmapped read 0x020")
    _check(model.write(0x020, 0xFFFF_FFFF) == DECERR, "unmapped write 0x020")
    _expect_read(model, 0x100, 0, DECERR, "unmapped read 0x100")
    _check(model.write(0x100, 0xFFFF_FFFF) == DECERR, "unmapped write 0x100")
    _expect_read(model, 0xFFC, 0, DECERR, "unmapped read 0xFFC")
    _check(model.write(0xFFF, 0xFFFF_FFFF) == DECERR, "misaligned write 0xFFF")
    _expect_read(model, 0x002, 0, DECERR, "misaligned read 0x002")
    _check(model.write(0x002, 0xFFFF_FFFF) == DECERR, "misaligned write 0x002")
    _check(model.write(REG_ID, 0, 0x0) == SLVERR, "RO zero-strobe write")
    _expect_read(model, REG_ID, 0x4158_494C, OKAY, "RO zero-strobe no effect")

    # Name-based helpers.
    _check(model.write_reg("SCRATCH", 0x1234_5678) == OKAY, "write_reg")
    _check(model.read_reg("SCRATCH") == (0x1234_5678, OKAY), "read_reg")
    _check(model.write_reg("IRQ_ENABLE", 0x3) == OKAY, "write_reg IRQ")
    _check(model.read_reg("IRQ_ENABLE") == (0x3, OKAY), "read_reg IRQ")

    # Same-edge ordering: read-after-write at the AR edge (T); T+1 write is pre-edge.
    model.reset()
    _check(model.write(REG_SCRATCH, 0x1111_1111) == OKAY, "same-edge setup")
    # At T, write then read: the read sees the T write (read-after-write).
    _check(model.write(REG_SCRATCH, 0x2222_2222) == OKAY, "same-edge T write")
    _check(model.read(REG_SCRATCH) == (0x2222_2222, OKAY), "same-edge read-after-write")
    # A T read followed by a T+1 write returns the pre-edge old value.
    _check(model.read(REG_SCRATCH) == (0x2222_2222, OKAY), "T read before T+1 write")
    _check(model.write(REG_SCRATCH, 0x3333_3333) == OKAY, "T+1 write")
    _check(model.read(REG_SCRATCH) == (0x3333_3333, OKAY), "after T+1 write")
    # STATUS/CTRL: T write visible to STATUS read; T+1 write is pre-edge.
    model.reset()
    _check(model.write(REG_CTRL, 1, 0x1) == OKAY, "same-edge CTRL T write")
    _check(model.read(REG_STATUS) == (1, OKAY), "same-edge STATUS read-after-write")
    _check(model.read(REG_STATUS) == (1, OKAY), "STATUS T read before T+1 write")
    _check(model.write(REG_CTRL, 0, 0x1) == OKAY, "T+1 CTRL write")
    _check(model.read(REG_STATUS) == (0, OKAY), "STATUS after T+1 write")
    # IRQ_STATUS: a set at T is visible to the read; W1C at T+1 is pre-edge.
    model.reset()
    _arm(model)
    _sample_until_rising(model, 0b0001)
    _check(model.read(REG_IRQ_STATUS) == (0b0001, OKAY), "IRQ set at T visible")
    _check(model.read(REG_IRQ_STATUS) == (0b0001, OKAY), "IRQ T read before T+1 clear")
    _check(model.write(REG_IRQ_STATUS, 0x1, 0x1) == OKAY, "IRQ T+1 clear")
    _check(model.read(REG_IRQ_STATUS) == (0, OKAY), "IRQ after T+1 clear")

    # IRQ: low at reset, then high sets after 2FF latency + edge detect.
    model.reset()
    _arm(model)
    _check(all(model.armed), "IRQ armed after low samples")
    _check(model.irq_status == 0, "IRQ status clear after arming")
    _check(model.sample_irq_src(0xF) == 0, "IRQ first high sample")
    _check(model.irq_status == 0, "IRQ status after first high sample")
    _check(model.sample_irq_src(0xF) == 0, "IRQ second high sample")
    _check(model.irq_status == 0, "IRQ status after second high sample")
    rising = model.sample_irq_src(0xF)
    _check(rising == 0xF, "IRQ third high sample rising")
    _check(model.irq_status == 0xF, "IRQ status after third high sample")
    _check(model.irq_o() == 0, "IRQ masked after set")
    _check(model.status() == 0, "STATUS irq bit masked")

    # High held does not retrigger after clear; low then high does.
    _check(model.write(REG_IRQ_STATUS, 0xF, 0x1) == OKAY, "IRQ clear all")
    _check(model.irq_status == 0, "IRQ clear all result")
    for _ in range(6):
        _check(model.sample_irq_src(0xF) == 0, "IRQ high held no retrigger")
    _check(model.irq_status == 0, "IRQ high held status")
    _drop(model)
    _check(model.sample_irq_src(0xF) == 0, "IRQ low-high sample 1")
    _check(model.sample_irq_src(0xF) == 0, "IRQ low-high sample 2")
    _check(model.sample_irq_src(0xF) == 0xF, "IRQ low-high sample 3")
    _check(model.irq_status == 0xF, "IRQ low-high result")

    # W1C same-edge set-wins: clear with write(), then sample the edge.
    model.reset()
    _arm(model)
    _check(model.sample_irq_src(0x1) == 0, "W1C race sample 1")
    _check(model.sample_irq_src(0x1) == 0, "W1C race sample 2")
    _check(model.irq_status == 0, "W1C race pre-clear")
    _check(model.write(REG_IRQ_STATUS, 0x1, 0x1) == OKAY, "W1C race clear")
    rising = model.sample_irq_src(0x1)
    _check(rising == 0x1, "W1C race synchronized set")
    _check(model.irq_status == 0x1, "W1C race set wins")

    # Masked status still sets; only irq_o is masked.
    model.reset()
    _arm(model)
    _check(model.write(REG_IRQ_ENABLE, 0x0, 0x1) == OKAY, "masked enable clear")
    rising = _sample_until_rising(model, 0b0010)
    _check(rising == 0b0010, "masked status rising")
    _check(model.irq_status == 0b0010, "masked status set")
    _check(model.irq_o() == 0, "masked irq_o low")
    _check(model.write(REG_IRQ_ENABLE, 0b0010, 0x1) == OKAY, "masked enable bit 1")
    _check(model.irq_o() == 1, "masked irq_o after enable")
    _check(model.status() == 0b10, "masked STATUS irq bit")
    _check(model.write(REG_IRQ_ENABLE, 0x0, 0x1) == OKAY, "masked enable clear again")
    _check(model.irq_o() == 0, "masked irq_o after disable")
    _expect_read(model, REG_IRQ_STATUS, 0b0010, OKAY, "masked status retained")

    # High held through reset is ignored until low then high.
    model.reset()
    for _ in range(6):
        _check(model.sample_irq_src(0xF) == 0, "reset-high ignored")
    _check(not any(model.armed), "reset-high stays unarmed")
    _check(model.irq_status == 0, "reset-high no status")
    _check(model.irq_o() == 0, "reset-high no irq")
    _arm(model)
    _check(all(model.armed), "reset-high arms after low")
    _check(model.irq_status == 0, "reset-high status after arm")
    rising = _sample_until_rising(model, 0xF)
    _check(rising == 0xF, "reset-high low-high rising")
    _check(model.irq_status == 0xF, "reset-high low-high status")

    # Partial W1C clear, upper lane does not clear, and read does not clear.
    _check(model.write(REG_IRQ_STATUS, 0x1, 0x1) == OKAY, "W1C partial clear")
    _check(model.irq_status == 0xE, "W1C partial clear result")
    _check(model.write(REG_IRQ_STATUS, 0xF, 0x2) == OKAY, "W1C upper lane")
    _check(model.irq_status == 0xE, "W1C upper lane result")
    _check(model.write(REG_IRQ_STATUS, 0xF, 0x1) == OKAY, "W1C clear all again")
    _check(model.irq_status == 0, "W1C clear all again result")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "IRQ read no clear")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "IRQ read no clear twice")

    # Per-bit arming: bit 3 high through reset must not block bits 0-2.
    model.reset()
    for _ in range(6):
        _check(model.sample_irq_src(0b1000) == 0, "per-bit reset-high no rise")
    _check(model.armed == [True, True, True, False], "per-bit arming state")
    _check(model.irq_status == 0, "per-bit reset-high no status")
    rising = _sample_until_rising(model, 0b1111)
    _check(rising == 0b0111, "per-bit low bits respond")
    _check(model.irq_status == 0b0111, "per-bit low bits status")
    _check(model.armed[3] is False, "per-bit bit3 still blocked")

    # Clear, keep bit 3 high and bits 0-2 high: no retrigger.
    _check(model.write(REG_IRQ_STATUS, 0xF, 0x1) == OKAY, "per-bit clear")
    for _ in range(6):
        _check(model.sample_irq_src(0b1111) == 0, "per-bit held no retrigger")
    _check(model.irq_status == 0, "per-bit held clear")

    # Drop bit 3 low while bits 0-2 stay high: bit 3 arms, then sets on high.
    for _ in range(3):
        model.sample_irq_src(0b0111)
    _check(model.armed[3] is True, "per-bit bit3 arms after low")
    rising = _sample_until_rising(model, 0b1111)
    _check(rising == 0b1000, "per-bit bit3 responds")
    _check(model.irq_status == 0b1000, "per-bit bit3 status")

    # STATUS combines CTRL.ENABLE and irq_o.
    model.reset()
    _arm(model)
    _check(model.write(REG_CTRL, 1, 0x1) == OKAY, "STATUS test CTRL")
    rising = _sample_until_rising(model, 0b0010)
    _check(rising == 0b0010, "STATUS test IRQ")
    _check(model.write(REG_IRQ_ENABLE, 0b0010, 0x1) == OKAY, "STATUS test enable")
    _check(model.status() == 0b11, "STATUS combined value")
    _expect_read(model, REG_STATUS, 0b11, OKAY, "STATUS combined read")
    _expect_read(model, REG_CTRL, 1, OKAY, "STATUS test CTRL read")
    _expect_read(model, REG_IRQ_STATUS, 0b0010, OKAY, "STATUS test IRQ read")

    # Reset clears registers and the IRQ pipeline/arming state.
    model.reset()
    _expect_read(model, REG_ID, 0x4158_494C, OKAY, "reset ID")
    _expect_read(model, REG_SCRATCH, 0, OKAY, "reset SCRATCH")
    _expect_read(model, REG_CTRL, 0, OKAY, "reset CTRL")
    _expect_read(model, REG_STATUS, 0, OKAY, "reset STATUS")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "reset IRQ_STATUS")
    _expect_read(model, REG_IRQ_ENABLE, 0, OKAY, "reset IRQ_ENABLE")
    _expect_read(model, REG_SCRATCH2, 0, OKAY, "reset SCRATCH2")
    _expect_read(model, REG_VERSION, 0x0001_0000, OKAY, "reset VERSION")
    _check(model.irq_o() == 0, "reset irq_o")
    _check(model.sync_ff1 == 0 and model.sync_ff2 == 0 and model.sync_q == 0,
           "reset synchronizer state")
    _check(model.arm_count == 0, "reset arm_count")
    _check(model.armed == [False, False, False, False], "reset armed")


class _Tee:
    """Write text to several streams, used to mirror stdout/stderr to a log."""

    def __init__(self, *streams) -> None:
        self.streams = streams

    def write(self, text: str) -> int:
        for stream in self.streams:
            stream.write(text)
        return len(text)

    def flush(self) -> None:
        for stream in self.streams:
            stream.flush()


def main() -> int:
    """Run the self-test and mirror stdout/stderr to the evidence log."""
    log_path = Path(__file__).resolve().parent / "evidence" / "model_selftest.log"
    log_path.parent.mkdir(parents=True, exist_ok=True)

    with log_path.open("w", encoding="utf-8") as log:
        tee = _Tee(sys.stdout, log)
        old_stdout, old_stderr = sys.stdout, sys.stderr
        sys.stdout, sys.stderr = tee, tee
        try:
            print("AXI_LITE_REGFILE S1 reference model self-test")
            selftest()
            print("AXI_LITE_REGFILE S1 model self-test: PASS")
            return 0
        except Exception:  # noqa: BLE001 - the log must capture any failure
            traceback.print_exc(file=tee)
            print("AXI_LITE_REGFILE S1 model self-test: FAIL", file=tee)
            return 1
        finally:
            sys.stdout, sys.stderr = old_stdout, old_stderr
            log.flush()


if __name__ == "__main__":
    raise SystemExit(main())
