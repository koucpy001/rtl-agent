"""Pin-level SPI monitor for modes 0-3.

The monitor samples the four SPI pins on every PCLK edge.  ``spi_sclk`` is a
PCLK-synchronous output, so every real edge is visible in this sampling loop.
It groups 16 SCLK edges into one frame, records CS setup/hold and intra-frame
half-periods in PCLK cycles, and decodes TX/RX bytes MSB first from the sample
edges defined by the configured SPI mode.

The monitor is deliberately independent of RTL internals.  It checks the
S3 ``fsm.md`` edge table from the pin waveform and reports structural protocol
violations; the S1 model remains the transaction oracle for FIFO/flags.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

import cocotb
from cocotb.triggers import ReadOnly, RisingEdge


def bits_to_byte(bits: List[int]) -> int:
    """Pack an MSB-first bit list (b7..b0) into an integer."""
    value = 0
    for bit in bits:
        value = (value << 1) | (bit & 1)
    return value & 0xFF


def msb_first_bits(value: int) -> List[int]:
    return [(value >> shift) & 1 for shift in range(7, -1, -1)]


@dataclass
class SpiFrame:
    index: int
    mode: int
    div: int
    cs_assert_cycle: Optional[int] = None
    prev_last_edge_cycle: Optional[int] = None
    first_edge_cycle: Optional[int] = None
    edge_cycles: List[int] = field(default_factory=list)
    edge_levels: List[int] = field(default_factory=list)
    mosi_at_edges: List[int] = field(default_factory=list)
    miso_at_edges: List[int] = field(default_factory=list)
    sample_mosi_bits: List[int] = field(default_factory=list)
    sample_miso_bits: List[int] = field(default_factory=list)
    cs_assert_sclk: Optional[int] = None
    done: bool = False

    @property
    def cpol(self) -> int:
        return (self.mode >> 1) & 0x1

    @property
    def cpha(self) -> int:
        return self.mode & 0x1

    @property
    def edge_count(self) -> int:
        return len(self.edge_cycles)

    @property
    def setup_cycles(self) -> Optional[int]:
        if self.cs_assert_cycle is None or self.first_edge_cycle is None:
            return None
        return self.first_edge_cycle - self.cs_assert_cycle

    @property
    def gap_from_prev(self) -> Optional[int]:
        if self.prev_last_edge_cycle is None or self.first_edge_cycle is None:
            return None
        return self.first_edge_cycle - self.prev_last_edge_cycle

    @property
    def edge_intervals(self) -> List[int]:
        return [
            self.edge_cycles[i] - self.edge_cycles[i - 1]
            for i in range(1, len(self.edge_cycles))
        ]

    @property
    def tx_byte(self) -> int:
        return bits_to_byte(self.sample_mosi_bits)

    @property
    def rx_byte_miso(self) -> int:
        return bits_to_byte(self.sample_miso_bits)


@dataclass
class SpiBurst:
    index: int
    mode: int
    div: int
    cs_assert_cycle: int
    cs_deassert_cycle: Optional[int] = None
    last_edge_cycle: Optional[int] = None
    hold_cycles: Optional[int] = None
    cs_low_cycles: Optional[int] = None
    cs_assert_sclk: Optional[int] = None
    cs_deassert_sclk: Optional[int] = None
    frames: List[SpiFrame] = field(default_factory=list)
    done: bool = False


class SpiMonitor:
    """Continuously monitor spi_cs_n/spi_sclk/spi_mosi/spi_miso."""

    def __init__(self, dut) -> None:
        self.dut = dut
        self.mode = 0
        self.div = 0
        self.bursts: List[SpiBurst] = []
        self.violations: List[str] = []
        self._task = None
        self._cycle = 0
        self.last_cycle = 0
        self._burst: Optional[SpiBurst] = None
        self._frame: Optional[SpiFrame] = None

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
        """Configure the expected mode/divider for subsequent frames."""
        self.mode = mode & 0x3
        self.div = div & 0xFFFF

    @property
    def current_frame(self) -> Optional[SpiFrame]:
        return self._frame

    @property
    def current_burst(self) -> Optional[SpiBurst]:
        return self._burst

    def clear(self) -> None:
        """Discard captured history.  Call only while CS is high / after reset."""
        self.bursts.clear()
        self.violations.clear()
        self._burst = None
        self._frame = None

    # ------------------------------------------------------------------
    # Main sampling loop
    # ------------------------------------------------------------------
    async def _run(self) -> None:
        await RisingEdge(self.dut.PCLK)
        await ReadOnly()
        prev_cs = int(self.dut.spi_cs_n.value)
        prev_sclk = int(self.dut.spi_sclk.value)

        while True:
            await RisingEdge(self.dut.PCLK)
            await ReadOnly()
            self._cycle += 1
            cycle = self._cycle
            self.last_cycle = cycle

            cs = int(self.dut.spi_cs_n.value)
            sclk = int(self.dut.spi_sclk.value)
            mosi = int(self.dut.spi_mosi.value)
            miso = int(self.dut.spi_miso.value)

            if prev_cs == 1 and cs == 0:
                self._on_cs_assert(cycle, sclk)
                prev_cs = cs
                prev_sclk = sclk
                continue

            if cs == 0 and self._burst is not None and sclk != prev_sclk:
                self._on_sclk_edge(cycle, sclk, mosi, miso)

            if prev_cs == 0 and cs == 1:
                self._on_cs_deassert(cycle, sclk)

            prev_cs = cs
            prev_sclk = sclk

    # ------------------------------------------------------------------
    # Event handlers
    # ------------------------------------------------------------------
    def _on_cs_assert(self, cycle: int, sclk: int) -> None:
        if self._burst is not None:
            self.violations.append(f"cycle {cycle}: CS asserted while a burst was open")
        burst = SpiBurst(
            index=len(self.bursts),
            mode=self.mode,
            div=self.div,
            cs_assert_cycle=cycle,
            cs_assert_sclk=sclk,
        )
        self._burst = burst
        self._frame = SpiFrame(
            index=0,
            mode=self.mode,
            div=self.div,
            cs_assert_cycle=cycle,
            cs_assert_sclk=sclk,
        )
        expected_idle = (self.mode >> 1) & 0x1
        if sclk != expected_idle:
            self.violations.append(
                f"cycle {cycle}: SCLK={sclk} at CS assert, expected CPOL={expected_idle}"
            )

    def _on_sclk_edge(self, cycle: int, sclk: int, mosi: int, miso: int) -> None:
        frame = self._frame
        if frame is None:
            self.violations.append(f"cycle {cycle}: SCLK edge with no open frame")
            return

        idx = len(frame.edge_cycles)
        frame.edge_cycles.append(cycle)
        frame.edge_levels.append(sclk)
        frame.mosi_at_edges.append(mosi)
        frame.miso_at_edges.append(miso)

        if idx == 0:
            frame.first_edge_cycle = cycle

        # Edge 0 is the leading edge.  Sample edges are even for CPHA=0 and odd
        # for CPHA=1 (fsm.md Table 4.1).
        is_sample = (idx & 0x1) == frame.cpha
        if is_sample:
            frame.sample_mosi_bits.append(mosi)
            frame.sample_miso_bits.append(miso)

        if idx == 15:
            frame.done = True
            self._burst.frames.append(frame)
            self._burst.last_edge_cycle = cycle
            # Prepare for a possible back-to-back frame while CS stays low.
            self._frame = SpiFrame(
                index=len(self._burst.frames),
                mode=self.mode,
                div=self.div,
                prev_last_edge_cycle=cycle,
            )

    def _on_cs_deassert(self, cycle: int, sclk: int) -> None:
        burst = self._burst
        if burst is None:
            self.violations.append(f"cycle {cycle}: CS deasserted with no open burst")
            return

        frame = self._frame
        if frame is not None and frame.edge_cycles:
            self.violations.append(
                f"cycle {cycle}: CS deasserted after {frame.edge_count} "
                f"edge(s) of frame {frame.index}"
            )

        burst.cs_deassert_cycle = cycle
        burst.cs_deassert_sclk = sclk
        burst.cs_low_cycles = cycle - burst.cs_assert_cycle
        if burst.last_edge_cycle is None:
            self.violations.append(f"cycle {cycle}: CS deasserted before any SCLK edge")
        else:
            burst.hold_cycles = cycle - burst.last_edge_cycle
            last_mode = burst.frames[-1].mode if burst.frames else burst.mode
            expected_idle = (last_mode >> 1) & 0x1
            if sclk != expected_idle:
                self.violations.append(
                    f"cycle {cycle}: SCLK={sclk} at CS deassert, expected CPOL={expected_idle}"
                )

        burst.done = True
        self.bursts.append(burst)
        self._burst = None
        self._frame = None

    # ------------------------------------------------------------------
    # Checks
    # ------------------------------------------------------------------
    def assert_clean(self) -> None:
        assert not self.violations, "SPI monitor violations: " + "; ".join(self.violations)
        for burst in self.bursts:
            assert burst.done, f"burst {burst.index} is not closed"
            assert burst.frames, f"burst {burst.index} has no completed frame"
            assert burst.hold_cycles is not None
            last_div = burst.frames[-1].div
            assert burst.hold_cycles == last_div + 1, (
                f"burst {burst.index}: CS hold {burst.hold_cycles} != {last_div + 1}"
            )
            expected_cs_low = sum(16 * (f.div + 1) for f in burst.frames) + (last_div + 1)
            assert burst.cs_low_cycles == expected_cs_low, (
                f"burst {burst.index}: CS low {burst.cs_low_cycles} != {expected_cs_low}"
            )

            for i, frame in enumerate(burst.frames):
                assert frame.done, f"burst {burst.index} frame {i} is incomplete"
                assert frame.edge_count == 16, (
                    f"burst {burst.index} frame {i}: {frame.edge_count} edges, expected 16"
                )
                assert len(frame.sample_mosi_bits) == 8, (
                    f"burst {burst.index} frame {i}: {len(frame.sample_mosi_bits)} sample bits"
                )
                if i == 0:
                    assert frame.setup_cycles == frame.div + 1, (
                        f"burst {burst.index} frame 0: setup {frame.setup_cycles} "
                        f"!= {frame.div + 1}"
                    )
                else:
                    assert frame.gap_from_prev == frame.div + 1, (
                        f"burst {burst.index} frame {i}: gap {frame.gap_from_prev} "
                        f"!= {frame.div + 1}"
                    )
                for interval in frame.edge_intervals:
                    assert interval == frame.div + 1, (
                        f"burst {burst.index} frame {i}: edge interval {interval} "
                        f"!= {frame.div + 1}"
                    )

    def summary(self) -> str:
        lines = []
        for burst in self.bursts:
            lines.append(
                f"burst {burst.index}: mode={burst.mode} div={burst.div} "
                f"frames={len(burst.frames)} cs_low={burst.cs_low_cycles} "
                f"hold={burst.hold_cycles}"
            )
            for frame in burst.frames:
                lines.append(
                    f"  frame {frame.index}: edges={frame.edge_count} "
                    f"setup={frame.setup_cycles} gap={frame.gap_from_prev} "
                    f"tx=0x{frame.tx_byte:02x} rx_miso=0x{frame.rx_byte_miso:02x}"
                )
        return "\n".join(lines)
