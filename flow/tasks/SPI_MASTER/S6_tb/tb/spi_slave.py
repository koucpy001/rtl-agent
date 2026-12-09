"""Pin-level external SPI slave model.

The slave observes only ``spi_cs_n`` and ``spi_sclk`` and drives only
``spi_miso``.  It never reads RTL internals.  It supports SPI modes 0-3,
MSB-first data, a queued response byte per frame, and a clean idle level.

MISO timing
-----------
``spi_sclk`` is PCLK-synchronous, so the slave samples the pins on every PCLK
edge.  It prepares each bit on the mode's shift edge, which is at least one
half-period before the master's next sample edge:

* CPHA=0: first bit at CS assert, then b6..b0 on SCLK edges 1,3,...,13.
* CPHA=1: b7..b0 on SCLK edges 0,2,...,14.

While CS is high, MISO is driven low but no data bit is presented.  The DUT
ignores MISO outside an active frame, and this keeps the input from floating.
"""

from __future__ import annotations

from collections import deque
from typing import Iterable, List, Optional

import cocotb
from cocotb.triggers import NextTimeStep, ReadOnly, RisingEdge


class SpiSlave:
    def __init__(self, dut) -> None:
        self.dut = dut
        self.mode = 0
        self.div = 0
        self.responses: deque[int] = deque()
        self.default_byte = 0
        self.frames_started = 0
        self.frames_completed = 0
        self.driven_bytes: List[int] = []
        self._task = None
        self._active = False
        self._edge_index = 0
        self._current_byte = 0
        self._pending_frame = False
        self.dut.spi_miso.value = 0

    # ------------------------------------------------------------------
    # Control
    # ------------------------------------------------------------------
    def start(self) -> None:
        if self._task is None:
            self._task = cocotb.start_soon(self._run())

    def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            self._task = None

    def configure(self, mode: int, div: int) -> None:
        self.mode = mode & 0x3
        self.div = div & 0xFFFF

    def queue_bytes(self, values: Iterable[int]) -> None:
        for value in values:
            self.responses.append(value & 0xFF)

    def clear(self) -> None:
        self.responses.clear()
        self.frames_started = 0
        self.frames_completed = 0
        self.driven_bytes.clear()
        self._active = False
        self._edge_index = 0
        self._current_byte = 0
        self._pending_frame = False
        self.dut.spi_miso.value = 0

    @property
    def cpol(self) -> int:
        return (self.mode >> 1) & 0x1

    @property
    def cpha(self) -> int:
        return self.mode & 0x1

    # ------------------------------------------------------------------
    # Sampling loop
    # ------------------------------------------------------------------
    async def _run(self) -> None:
        await RisingEdge(self.dut.PCLK)
        await ReadOnly()
        prev_cs = int(self.dut.spi_cs_n.value)
        prev_sclk = int(self.dut.spi_sclk.value)

        while True:
            await RisingEdge(self.dut.PCLK)
            await ReadOnly()
            cs = int(self.dut.spi_cs_n.value)
            sclk = int(self.dut.spi_sclk.value)
            next_bit = None

            if prev_cs == 1 and cs == 0:
                next_bit = self._start_frame()
            elif prev_cs == 0 and cs == 1:
                next_bit = self._end_frame()
            elif cs == 0 and self._active and sclk != prev_sclk:
                next_bit = self._on_sclk_edge(sclk)

            prev_cs = cs
            prev_sclk = sclk

            if next_bit is not None:
                # Writes are illegal in the read-only phase.  Move one time
                # step forward; the value is still stable long before the next
                # SCLK sample edge.
                await NextTimeStep()
                self._drive_bit(next_bit)

    # ------------------------------------------------------------------
    # Frame/edge handling
    # ------------------------------------------------------------------
    def _start_frame(self) -> int:
        if self.responses:
            self._current_byte = self.responses.popleft()
        else:
            self._current_byte = self.default_byte & 0xFF
        self.frames_started += 1
        self.driven_bytes.append(self._current_byte)
        self._active = True
        self._edge_index = 0
        self._pending_frame = False
        # First bit is valid at CS assert for CPHA=0 and remains valid through
        # the CPHA=1 first leading edge.
        return (self._current_byte >> 7) & 0x1

    def _end_frame(self) -> int:
        self._active = False
        self._edge_index = 0
        self._pending_frame = False
        return 0

    def _on_sclk_edge(self, sclk: int) -> int | None:
        idx = self._edge_index
        self._edge_index = (idx + 1) & 0xF
        if idx == 0 and self._pending_frame:
            self.frames_started += 1
            self._pending_frame = False
        is_shift = (idx & 0x1) != self.cpha
        drive: int | None = None
        if is_shift:
            if self.cpha == 0:
                # CPHA=0: trailing shift edges 1,3,...,13 carry b6..b0.
                bit_index = 7 - ((idx + 1) // 2)
            else:
                # CPHA=1: leading shift edges 0,2,...,14 carry b7..b0.
                bit_index = 7 - (idx // 2)
            if 0 <= bit_index <= 7:
                drive = (self._current_byte >> bit_index) & 0x1

        if idx == 15:
            # CS may remain low for the next back-to-back frame.  Prepare the
            # next response byte and the first bit immediately; the frame-start
            # counter is incremented only when the next frame's first edge
            # actually arrives.
            self.frames_completed += 1
            if self.responses:
                self._current_byte = self.responses.popleft()
            else:
                self._current_byte = self.default_byte & 0xFF
            self._edge_index = 0
            self._pending_frame = True
            drive = (self._current_byte >> 7) & 0x1
        return drive

    def _drive_bit(self, value: int) -> None:
        self.dut.spi_miso.value = value & 0x1
