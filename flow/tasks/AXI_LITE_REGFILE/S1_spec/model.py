#!/usr/bin/env python3
"""Transaction-level reference model for AXI_LITE_REGFILE.

The model is the oracle for the S1 specification and is intended to be imported
by the cocotb testbench. It is independent of RTL signal names: the TB talks to
it through register transactions and interrupt-source samples.

Cycle accuracy
--------------
This model is **transaction-level and cycle-approximate**.

Modeled exactly at the transaction boundary:
  * register read/write access rules and reset values;
  * address decode, OKAY / SLVERR / DECERR responses;
  * byte strobes and byte-wise updates;
  * W1C clearing, sticky interrupt bits, enable mask, and irq_o;
  * read-with-no-side-effect behavior.

Not modeled:
  * AXI handshake timing, READY/VALID cycles, response latency, or backpressure;
  * same-edge arbitration between an irq_src_i rising edge and a W1C write
    (the specification gives the set event priority; call write() first and
    set_irq_sources() second to model that same-edge ordering);
  * same-edge read/write or read/IRQ-event ordering (the specification is
    read-before-write and read-before-event; call read() before write() or
    set_irq_sources() to model that same-edge ordering);
  * X propagation, metastability, or asynchronous reset timing.

Public API
----------
    reset()
    read(addr) -> (data, resp)
    write(addr, data, strb=0xF) -> resp
    set_irq_sources(value) -> rising_edges
    irq_o() -> int
    status() -> int
    read_reg(name) / write_reg(name, data, strb=0xF)

Response encoding: OKAY=0, SLVERR=2, DECERR=3.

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

ID_VALUE = 0x4158_4C52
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
    """Transaction-level model of the AXI_LITE_REGFILE register file."""

    def __init__(self) -> None:
        self.reset()

    # ------------------------------------------------------------------
    # Reset
    # ------------------------------------------------------------------

    def reset(self) -> None:
        """Reset all architectural state to the documented reset values."""
        self.scratch = 0
        self.scratch2 = 0
        self.ctrl_enable = 0
        self.irq_status = 0
        self.irq_enable = 0
        self.prev_irq_src = 0

    # ------------------------------------------------------------------
    # Register transactions
    # ------------------------------------------------------------------

    def read(self, addr: int) -> Tuple[int, int]:
        """Return (data, resp) for a read transaction at byte address addr."""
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
        """Apply a write transaction and return the response code.

        The specification gives a same-edge irq_src_i rising edge priority over
        a W1C clear. The model applies calls in order, so model that same-edge
        race by calling write() first and set_irq_sources() second.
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
    # Interrupt model
    # ------------------------------------------------------------------

    def set_irq_sources(self, value: int) -> int:
        """Model one aclk sample of irq_src_i.

        A 0-to-1 transition relative to the previous sample sets the matching
        sticky IRQ_STATUS bit. Returns the rising-edge mask that was applied.
        """
        value &= IRQ_MASK
        rising = value & ~self.prev_irq_src
        self.irq_status |= rising
        self.prev_irq_src = value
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


def selftest() -> None:
    """Deterministic self-test of reset, access, strobe, W1C, and IRQ rules."""
    _check((OKAY, SLVERR, DECERR) == (0, 2, 3), "response encoding")

    model = RegFileModel()

    # Reset values.
    _expect_read(model, REG_ID, ID_VALUE, OKAY, "ID reset")
    _expect_read(model, REG_SCRATCH, 0, OKAY, "SCRATCH reset")
    _expect_read(model, REG_CTRL, 0, OKAY, "CTRL reset")
    _expect_read(model, REG_STATUS, 0, OKAY, "STATUS reset")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "IRQ_STATUS reset")
    _expect_read(model, REG_IRQ_ENABLE, 0, OKAY, "IRQ_ENABLE reset")
    _expect_read(model, REG_SCRATCH2, 0, OKAY, "SCRATCH2 reset")
    _expect_read(model, REG_VERSION, VERSION_VALUE, OKAY, "VERSION reset")
    _check(model.irq_o() == 0, "irq_o reset")
    _check(model.status() == 0, "status reset")

    # Read-only registers reject writes and keep their values.
    _check(model.write(REG_ID, 0xDEAD_BEEF) == SLVERR, "ID write response")
    _expect_read(model, REG_ID, ID_VALUE, OKAY, "ID after write")
    _check(model.write(REG_STATUS, 0xFFFF_FFFF) == SLVERR, "STATUS write response")
    _expect_read(model, REG_STATUS, 0, OKAY, "STATUS after write")
    _check(model.write(REG_VERSION, 0) == SLVERR, "VERSION write response")
    _expect_read(model, REG_VERSION, VERSION_VALUE, OKAY, "VERSION after write")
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

    # Rising-edge sticky status, masking, and W1C.
    model.reset()
    _check(model.set_irq_sources(0b0101) == 0b0101, "IRQ rising edges")
    _expect_read(model, REG_IRQ_STATUS, 0b0101, OKAY, "IRQ_STATUS set")
    _check(model.irq_o() == 0, "irq_o masked")
    _check(model.set_irq_sources(0b0101) == 0, "IRQ no new edge")
    _expect_read(model, REG_IRQ_STATUS, 0b0101, OKAY, "IRQ_STATUS held")
    _check(model.write(REG_IRQ_ENABLE, 0b0100, 0x1) == OKAY, "IRQ enable bit 2")
    _check(model.irq_o() == 1, "irq_o asserted")
    _check(model.status() == 0b10, "STATUS irq bit")
    _check(model.write(REG_IRQ_STATUS, 0b0001, 0x1) == OKAY, "W1C clear bit 0")
    _expect_read(model, REG_IRQ_STATUS, 0b0100, OKAY, "W1C bit 0 result")
    _check(model.irq_o() == 1, "irq_o after partial clear")
    _check(model.set_irq_sources(0b0101) == 0, "clear while source high")
    _expect_read(model, REG_IRQ_STATUS, 0b0100, OKAY, "clear while source high result")
    _check(model.set_irq_sources(0b0100) == 0, "source low")
    _check(model.set_irq_sources(0b0101) == 0b0001, "source rises again")
    _expect_read(model, REG_IRQ_STATUS, 0b0101, OKAY, "source rises again result")
    _check(model.write(REG_IRQ_STATUS, 0xF, 0x2) == OKAY, "W1C upper lane")
    _expect_read(model, REG_IRQ_STATUS, 0b0101, OKAY, "W1C upper lane result")
    _check(model.write(REG_IRQ_STATUS, 0xF, 0x1) == OKAY, "W1C clear all")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "W1C clear all result")
    _check(model.irq_o() == 0, "irq_o after clear all")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "IRQ_STATUS read twice")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "IRQ_STATUS read does not clear")

    # Masked status bits still set; irq_o follows the mask.
    model.reset()
    _check(model.set_irq_sources(0xF) == 0xF, "masked sources set")
    _check(model.irq_o() == 0, "masked irq_o low")
    _check(model.write(REG_IRQ_ENABLE, 0x1, 0x1) == OKAY, "enable bit 0")
    _check(model.irq_o() == 1, "irq_o after enable")
    _check(model.write(REG_IRQ_ENABLE, 0x0, 0x1) == OKAY, "disable bit 0")
    _check(model.irq_o() == 0, "irq_o after disable")
    _expect_read(model, REG_IRQ_STATUS, 0xF, OKAY, "masked status retained")

    # STATUS combines CTRL.ENABLE and irq_o.
    model.reset()
    _check(model.write(REG_CTRL, 1, 0x1) == OKAY, "STATUS test CTRL")
    _check(model.set_irq_sources(0b0010) == 0b0010, "STATUS test IRQ")
    _check(model.write(REG_IRQ_ENABLE, 0b0010, 0x1) == OKAY, "STATUS test enable")
    _check(model.status() == 0b11, "STATUS combined value")
    _expect_read(model, REG_STATUS, 0b11, OKAY, "STATUS combined read")
    _expect_read(model, REG_CTRL, 1, OKAY, "STATUS test CTRL read")
    _expect_read(model, REG_IRQ_STATUS, 0b0010, OKAY, "STATUS test IRQ read")

    # Reset returns every register and the interrupt state to defaults.
    model.reset()
    _expect_read(model, REG_SCRATCH, 0, OKAY, "reset SCRATCH")
    _expect_read(model, REG_CTRL, 0, OKAY, "reset CTRL")
    _expect_read(model, REG_STATUS, 0, OKAY, "reset STATUS")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "reset IRQ_STATUS")
    _expect_read(model, REG_IRQ_ENABLE, 0, OKAY, "reset IRQ_ENABLE")
    _expect_read(model, REG_SCRATCH2, 0, OKAY, "reset SCRATCH2")
    _check(model.irq_o() == 0, "reset irq_o")
    _check(model.set_irq_sources(0) == 0, "reset first sample low")
    _check(model.set_irq_sources(0xF) == 0xF, "reset first high sample sets")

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
    _expect_read(model, REG_ID, ID_VALUE, OKAY, "RO zero-strobe no effect")

    # Name-based helpers.
    _check(model.write_reg("SCRATCH", 0x1234_5678) == OKAY, "write_reg")
    _check(model.read_reg("SCRATCH") == (0x1234_5678, OKAY), "read_reg")
    _check(model.write_reg("IRQ_ENABLE", 0x3) == OKAY, "write_reg IRQ")
    _check(model.read_reg("IRQ_ENABLE") == (0x3, OKAY), "read_reg IRQ")

    # Same-edge ordering convention: clear first, then set means set wins.
    model.reset()
    _check(model.set_irq_sources(0) == 0, "race setup")
    _check(model.write(REG_IRQ_STATUS, 0x1, 0x1) == OKAY, "race clear")
    _check(model.set_irq_sources(0x1) == 0x1, "race set")
    _expect_read(model, REG_IRQ_STATUS, 0x1, OKAY, "race set wins")
    _check(model.write(REG_IRQ_STATUS, 0x1, 0x1) == OKAY, "race clear again")
    _check(model.set_irq_sources(0x1) == 0, "race no new edge")
    _expect_read(model, REG_IRQ_STATUS, 0, OKAY, "race clear while high")
    _check(model.set_irq_sources(0x0) == 0, "race source low")
    _check(model.set_irq_sources(0x1) == 0x1, "race new edge")
    _expect_read(model, REG_IRQ_STATUS, 0x1, OKAY, "race new edge result")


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
