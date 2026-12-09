#!/usr/bin/env python3
"""SPI_MASTER S2 architecture performance model.

Scope
-----
The model is a small, deterministic, transaction/cycle-approximate model of
the SPI_MASTER frame engine and its two 16-entry FIFOs.  It is used to compare
architecture options on the same workload and to record the performance budget
that S3 must respect.  It is not RTL and it does not model pin-level SCLK
waveforms.

Assumptions
-----------
* One clock domain: PCLK = 50.000 MHz.  SCLK is a generated output, not a
  clock.
* One frame is 8 bits, MSB first, and therefore contains 16 SCLK edges
  (two per bit).  The SCLK half-period is (DIV + 1) PCLK cycles, so a frame
  occupies 16 * (DIV + 1) PCLK cycles when frames are back-to-back.
* A compliant APB3 transfer is 2 PCLK cycles (setup + access) and PREADY is
  always high.  Register/FIFO side effects occur at the end of the access
  phase.
* TX and RX FIFOs are 16 entries x 8 bits.  The depth is fixed by the spec.
* Same-cycle FIFO ordering: the engine and the APB see the FIFO occupancy at
  the start of the cycle.  A push into a FIFO that is full at the start of the
  cycle is rejected even if a pop happens in the same cycle.  A pop from a
  FIFO that is empty at the start of the cycle returns 0 even if a push
  happens in the same cycle.  The S1 model documents the same same-cycle
  limitation; the TB must not rely on the opposite ordering.
* Latency convention: a TX byte is pushed at cycle 0, the engine starts the
  frame at cycle 1 (no same-cycle push/pop bypass), and the frame completes
  (last SCLK edge, RX push, TX_DONE) at cycle 1 + frame_cycles.
* Area and critical-path numbers in the option table are relative estimates,
  not synthesis results.
* Units: cycles are PCLK cycles; times are seconds unless a table header says
  microseconds/milliseconds; rates are bytes per second unless a table header
  says MB/s or kB/s.

Run
---
    python flow/tasks/SPI_MASTER/S2_arch/perf_model.py

or, for the unittest-compatible entry point:

    python -m unittest discover -s flow/tasks/SPI_MASTER/S2_arch -p 'perf_model.py' -v
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional
import unittest

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

PCLK_HZ = 50_000_000
FIFO_DEPTH = 16
DATA_BITS = 8
EDGES_PER_FRAME = 2 * DATA_BITS
APB_CYCLES_PER_ACCESS = 2
DIV_MAX = 0xFFFF

DIV_SWEEP = (0, 1, 3, 15, 255, 65535)


# ---------------------------------------------------------------------------
# Basic timing / rate formulas
# ---------------------------------------------------------------------------


def half_period_cycles(div: int) -> int:
    """PCLK cycles in one SCLK half-period: (DIV + 1)."""
    if not 0 <= div <= DIV_MAX:
        raise ValueError(f"DIV out of range: {div}")
    return div + 1


def frame_cycles(div: int) -> int:
    """PCLK cycles from frame start (CS assert) to the last SCLK edge."""
    return EDGES_PER_FRAME * half_period_cycles(div)


def sclk_hz(div: int) -> float:
    """SCLK frequency: PCLK / (2 * (DIV + 1))."""
    return PCLK_HZ / (2.0 * half_period_cycles(div))


def frame_time_s(div: int) -> float:
    """Time for one 8-bit frame at the given divider."""
    return frame_cycles(div) / PCLK_HZ


def byte_rate(div: int) -> float:
    """Sustained bytes/s for back-to-back frames (no burst-boundary overhead)."""
    return PCLK_HZ / frame_cycles(div)


def idle_latency_cycles(div: int) -> int:
    """TX push at cycle 0 to frame completion (last SCLK edge) when idle.

    The engine starts one cycle after the push because the APB push and the
    engine pop are not bypassed in the same cycle.
    """
    return 1 + frame_cycles(div)


def idle_latency_s(div: int) -> float:
    return idle_latency_cycles(div) / PCLK_HZ


def apb_utilization(div: int, accesses_per_frame: int = 2) -> float:
    """Fraction of PCLK cycles used by APB for a full-duplex byte stream.

    Two accesses per frame are assumed: one TX_DATA write and one RX_DATA
    read.  The APB transfer itself is 2 PCLK cycles.
    """
    return accesses_per_frame * APB_CYCLES_PER_ACCESS / frame_cycles(div)


def apb_service_interval_cycles(div: int, accesses_per_frame: int = 2) -> float:
    """Average PCLK cycles available per APB access at the SPI byte rate."""
    return frame_cycles(div) / accesses_per_frame


def fifo_buffer_time_s(div: int) -> float:
    """Time to fill/drain a 16-entry FIFO at the SPI byte rate."""
    return FIFO_DEPTH * frame_time_s(div)


def burst_cs_low_cycles(div: int, frames: int) -> int:
    """CS-low duration for an N-frame burst, including the final hold.

    CS asserts at t=0.  The first SCLK edge is one half-period later.  The
    last edge of frame N is at N * 16 * (DIV + 1) cycles, and CS deasserts one
    half-period after that.
    """
    if frames <= 0:
        return 0
    return frames * frame_cycles(div) + half_period_cycles(div)


def burst_effective_byte_rate(div: int, frames: int) -> float:
    """Bytes/s measured from CS assert to CS deassert for an N-frame burst."""
    return frames / (burst_cs_low_cycles(div, frames) / PCLK_HZ)


def boundary_bubble_penalty(bubble_cycles: int, div: int = 0) -> float:
    """Fraction of the SCLK-limited rate lost to `bubble_cycles` per frame."""
    return frame_cycles(div) / (frame_cycles(div) + bubble_cycles)


# ---------------------------------------------------------------------------
# Burst trace
# ---------------------------------------------------------------------------


@dataclass
class BurstTrace:
    """FIFO occupancy at frame boundaries for a preloaded burst.

    The occupancy is recorded after the frame completion (RX push) and before
    the next frame start (TX pop).  Therefore a 16-byte preload shows TX levels
    15, 14, ..., 0 and RX levels 1, 2, ..., 16 at the 16 frame boundaries.
    """

    div: int
    frames_requested: int
    start_cycles: List[int] = field(default_factory=list)
    completion_cycles: List[int] = field(default_factory=list)
    tx_levels: List[int] = field(default_factory=list)
    rx_levels: List[int] = field(default_factory=list)
    tx_ovf: int = 0
    rx_ovf: int = 0


def trace_burst(
    div: int,
    preload: int = FIFO_DEPTH,
    frames: Optional[int] = None,
    extra_push_after_first_pop: bool = False,
) -> BurstTrace:
    """Trace a preloaded burst with no APB service.

    Parameters
    ----------
    div:
        SCLK divider.  DIV=0 is the maximum SCLK rate.
    preload:
        Number of TX bytes written before ENABLE is set.  Values above 16
        model a full FIFO plus rejected writes (TX_OVF).
    frames:
        Number of frames to attempt.  Defaults to min(preload, 16).
    extra_push_after_first_pop:
        If true, model one extra TX_DATA write immediately after the first
        frame-start pop.  This is used to send a 17th byte into a 16-byte RX
        FIFO and observe RX_OVF.
    """
    if frames is None:
        frames = min(preload, FIFO_DEPTH)

    tx = min(preload, FIFO_DEPTH)
    tx_ovf = max(0, preload - FIFO_DEPTH)
    rx = 0
    rx_ovf = 0
    f = frame_cycles(div)
    trace = BurstTrace(div=div, frames_requested=frames)

    for index in range(frames):
        if tx <= 0:
            break
        start = 1 + index * f
        trace.start_cycles.append(start)

        # Frame start: pop one TX byte.
        tx -= 1

        # Optional extra push immediately after the first pop.  This models
        # software refilling the FIFO one cycle after the first frame starts.
        if index == 0 and extra_push_after_first_pop:
            if tx < FIFO_DEPTH:
                tx += 1
            else:
                tx_ovf += 1

        # Frame completion: push one RX byte (or discard it if full).
        trace.completion_cycles.append(start + f)
        if rx < FIFO_DEPTH:
            rx += 1
        else:
            rx_ovf += 1

        trace.tx_levels.append(tx)
        trace.rx_levels.append(rx)

    trace.tx_ovf = tx_ovf
    trace.rx_ovf = rx_ovf
    return trace


# ---------------------------------------------------------------------------
# Formatting helpers
# ---------------------------------------------------------------------------


def _fmt_hz(value: float) -> str:
    if value >= 1e6:
        return f"{value / 1e6:.6f} MHz"
    if value >= 1e3:
        return f"{value / 1e3:.3f} kHz"
    return f"{value:.3f} Hz"


def _fmt_rate(value: float) -> str:
    if value >= 1e6:
        return f"{value / 1e6:.6f} MB/s"
    if value >= 1e3:
        return f"{value / 1e3:.3f} kB/s"
    return f"{value:.3f} B/s"


def _fmt_time_s(value: float) -> str:
    if value >= 1.0:
        return f"{value:.6f} s"
    if value >= 1e-3:
        return f"{value * 1e3:.6f} ms"
    return f"{value * 1e6:.6f} us"


def _fmt_int(value: int) -> str:
    return f"{value:,}"


# ---------------------------------------------------------------------------
# Tables
# ---------------------------------------------------------------------------


def print_assumptions() -> None:
    print("Assumptions")
    print("-" * 100)
    print("- PCLK = 50.000 MHz, one clock domain; spi_sclk is a generated output, not a clock.")
    print("- 8-bit frames, MSB first, 16 SCLK edges per frame (two per bit).")
    print("- SCLK half-period = (DIV + 1) PCLK cycles; f_sclk = PCLK / (2 * (DIV + 1)).")
    print("- Back-to-back frame cadence = 16 * (DIV + 1) PCLK cycles.")
    print("- APB3 transfer = 2 PCLK cycles (setup + access); PREADY is always high.")
    print("- Full-duplex service workload = one TX_DATA write and one RX_DATA read per frame.")
    print("- FIFO depth = 16 entries x 8 bits; no DMA; no same-cycle FIFO push/pop bypass.")
    print("- Latency convention: TX push cycle 0, frame start cycle 1, completion = last SCLK edge.")
    print("- Area and LUT-depth numbers in the option table are relative estimates, not synthesis results.")
    print()


def print_divider_table() -> None:
    print("Table 1: SCLK divider sweep (same workload for every row)")
    print("-" * 136)
    print(
        f"{'DIV':>5} {'half-period':>12} {'f_sclk':>14} {'frame':>10} "
        f"{'byte rate':>16} {'frame time':>14} {'TX push->done':>24} "
        f"{'APB util':>10} {'FIFO 16B':>14}"
    )
    print(
        f"{'':>5} {'(PCLK cyc)':>12} {'':>14} {'(cyc)':>10} "
        f"{'':>16} {'':>14} {'(cyc / time)':>24} {'(2 acc/frame)':>10} {'buffer':>14}"
    )
    print("-" * 136)
    for div in DIV_SWEEP:
        h = half_period_cycles(div)
        f = frame_cycles(div)
        print(
            f"{div:>5} {h:>12,} {_fmt_hz(sclk_hz(div)):>14} {f:>10,} "
            f"{_fmt_rate(byte_rate(div)):>16} {_fmt_time_s(frame_time_s(div)):>14} "
            f"{idle_latency_cycles(div):>12,} / {_fmt_time_s(idle_latency_s(div)):<9} "
            f"{apb_utilization(div) * 100:>9.4f}% {_fmt_time_s(fifo_buffer_time_s(div)):>14}"
        )
    print()
    print("  Note: 'byte rate' is the sustained rate for back-to-back frames.  A finite burst")
    print("  adds half a SCLK period of CS hold at the end; see Table 2 for the 16-byte burst.")
    print()


def print_apb_section() -> None:
    print("Table 2: APB service interval, FIFO margin, and burst overhead")
    print("-" * 100)
    for div in (0, 1, 3, 15):
        f = frame_cycles(div)
        interval = apb_service_interval_cycles(div)
        print(
            f"DIV={div:<5} frame={f:>6,} cyc  "
            f"APB access slot every {interval:>7.1f} cyc (2 accesses/frame)  "
            f"APB util={apb_utilization(div) * 100:>7.3f}%  "
            f"16-byte FIFO buffer={_fmt_time_s(fifo_buffer_time_s(div))}"
        )
    print()
    div = 0
    f = frame_cycles(div)
    n = FIFO_DEPTH
    burst_cycles = burst_cs_low_cycles(div, n)
    burst_time = burst_cycles / PCLK_HZ
    print(f"DIV=0, {n}-byte burst, no APB service:")
    print(f"  CS-low burst duration       : {burst_cycles} cyc = {_fmt_time_s(burst_time)}")
    print(f"  Effective burst byte rate    : {_fmt_rate(burst_effective_byte_rate(div, n))} "
          f"({burst_effective_byte_rate(div, n) / byte_rate(div) * 100:.2f}% of sustained)")
    print(f"  APB transfer time            : {APB_CYCLES_PER_ACCESS} cyc")
    print(f"  APB accesses needed per frame: 2 (1 TX write + 1 RX read)")
    print(f"  Average APB access interval  : {apb_service_interval_cycles(div, 2):.0f} cyc "
          f"({apb_service_interval_cycles(div, 2) / APB_CYCLES_PER_ACCESS:.0f}x a 2-cycle transfer)")
    print(f"  CPU service slack before loss: {n} frames = {n * f} cyc = "
          f"{_fmt_time_s(fifo_buffer_time_s(div))}")
    print(f"  Boundary bubble cost         : 1 extra cyc/frame -> "
          f"{boundary_bubble_penalty(1, 0) * 100:.2f}% of the SCLK-limited rate")
    print()


def print_fifo_trace() -> None:
    print("Table 3: FIFO occupancy over a 16-byte preloaded burst, DIV=0, no APB service")
    print("-" * 100)
    trace16 = trace_burst(0, preload=FIFO_DEPTH, frames=FIFO_DEPTH)
    print(f"{'frame':>5} {'start cyc':>10} {'done cyc':>9} {'TX level':>9} {'RX level':>9}  note")
    print("-" * 100)
    for i, (start, done, tx, rx) in enumerate(
        zip(trace16.start_cycles, trace16.completion_cycles, trace16.tx_levels, trace16.rx_levels),
        start=1,
    ):
        note = ""
        if rx == FIFO_DEPTH:
            note = "RX full; next unread completion would set RX_OVF"
        print(f"{i:>5} {start:>10} {done:>9} {tx:>9} {rx:>9}  {note}")
    print("-" * 100)
    print(
        f"16 frames: TX {trace16.tx_levels[0]} -> {trace16.tx_levels[-1]}, "
        f"RX {trace16.rx_levels[0]} -> {trace16.rx_levels[-1]}, "
        f"TX_OVF={trace16.tx_ovf}, RX_OVF={trace16.rx_ovf}"
    )

    trace17 = trace_burst(0, preload=FIFO_DEPTH, frames=FIFO_DEPTH + 1,
                          extra_push_after_first_pop=True)
    print()
    print("17th frame with one late TX_DATA push after the first TX pop (RX not read):")
    print(
        f"  frame 17 start={trace17.start_cycles[-1]} cyc, "
        f"done={trace17.completion_cycles[-1]} cyc, "
        f"TX={trace17.tx_levels[-1]}, RX={trace17.rx_levels[-1]}, "
        f"RX_OVF={trace17.rx_ovf}"
    )
    print("  This is the buffer-sizing knee: a 16-entry RX FIFO absorbs exactly 16")
    print("  unread bytes; the 17th completed frame is discarded and sets RX_OVF.")
    print()


# Architecture option data: the throughput is computed, the area/LUT-depth/
# verification entries are relative engineering estimates with the assumptions
# stated in architecture.md section 5.9.
OPTIONS = (
    {
        "name": "A: single engine + circular flop FIFOs",
        "bubble_cycles": 0,
        "relative_area": 1.00,
        "boundary_path_lut": 5,
        "apb_read_path_lut": 5,
        "verification": "low",
        "risk": "low",
        "verdict": "SELECTED",
    },
    {
        "name": "B: prefetch engine + holding regs + RAM FIFOs",
        "bubble_cycles": 0,
        "relative_area": 1.25,
        "boundary_path_lut": 3,
        "apb_read_path_lut": 6,
        "verification": "high",
        "risk": "medium-high",
        "verdict": "rejected: no throughput gain; APB zero-wait/RAM risk",
    },
    {
        "name": "C: single engine + prefetch reg + circular flop FIFOs",
        "bubble_cycles": 0,
        "relative_area": 1.08,
        "boundary_path_lut": 3,
        "apb_read_path_lut": 5,
        "verification": "medium",
        "risk": "low-medium",
        "verdict": "rejected: timing margin not needed at 50 MHz",
    },
)


def print_option_table() -> None:
    print("Table 4: Architecture option comparison at the same DIV=0 workload")
    print("-" * 128)
    print(
        f"{'option':<52} {'sustained':>16} {'idle lat':>14} "
        f"{'area':>6} {'bnd path':>9} {'APB path':>9} {'verif':>8} {'verdict':>8}"
    )
    print(
        f"{'':<52} {'byte rate':>16} {'(cyc)':>14} "
        f"{'(rel)':>6} {'(LUT lvl)':>9} {'(LUT lvl)':>9} {'':>8} {'':>8}"
    )
    print("-" * 128)
    for option in OPTIONS:
        rate = PCLK_HZ / (frame_cycles(0) + option["bubble_cycles"])
        print(
            f"{option['name']:<52} {_fmt_rate(rate):>16} {idle_latency_cycles(0):>14,} "
            f"{option['relative_area']:>6.2f} {option['boundary_path_lut']:>9} "
            f"{option['apb_read_path_lut']:>9} {option['verification']:>8} {option['verdict']:>8}"
        )
    print("-" * 128)
    print("  All three options are SCLK-limited: a single MOSI line carries one bit per SCLK")
    print("  edge, so no engine structure can exceed 1 byte per 16 * (DIV + 1) PCLK cycles.")
    print("  The only way to lose throughput is a boundary bubble; the selected option keeps")
    print("  the half-period counter running across frame boundaries and has zero bubble.")
    print(f"  A 1-cycle bubble would reduce the DIV=0 rate to "
          f"{_fmt_rate(PCLK_HZ / (frame_cycles(0) + 1))} "
          f"({boundary_bubble_penalty(1, 0) * 100:.2f}% of sustained).")
    print()


def print_header() -> None:
    print("SPI_MASTER S2 architecture performance model")
    print("=" * 100)
    print("Task: SPI_MASTER     Stage: S2_arch     Clock: 50 MHz     Frame: 8-bit, MSB first")
    print("Every option is judged on the same DIV=0, 16-byte, full-duplex workload.")
    print()


# ---------------------------------------------------------------------------
# Self-test
# ---------------------------------------------------------------------------


def selftest() -> int:
    """Deterministic self-test of the model formulas and the burst trace."""

    def close(a: float, b: float, tol: float = 1e-9) -> bool:
        return abs(a - b) <= tol * max(1.0, abs(a), abs(b))

    # Divider and frame formulas.
    assert half_period_cycles(0) == 1
    assert frame_cycles(0) == 16
    assert close(sclk_hz(0), 25_000_000.0)
    assert close(byte_rate(0), 3_125_000.0)
    assert close(frame_time_s(0), 16 / PCLK_HZ)
    assert idle_latency_cycles(0) == 17
    assert close(idle_latency_s(0), 17 / PCLK_HZ)
    assert close(apb_utilization(0, 2), 0.25)
    assert close(apb_service_interval_cycles(0, 2), 8.0)
    assert close(fifo_buffer_time_s(0), 16 * 16 / PCLK_HZ)
    assert close(burst_effective_byte_rate(0, 16), 16 / (257 / PCLK_HZ))

    assert frame_cycles(1) == 32
    assert close(byte_rate(1), 1_562_500.0)
    assert close(apb_utilization(1, 2), 0.125)
    assert idle_latency_cycles(1) == 33

    assert frame_cycles(15) == 256
    assert close(byte_rate(15), 195_312.5)
    assert idle_latency_cycles(15) == 257

    assert frame_cycles(255) == 4096
    assert close(byte_rate(255), 12_207.03125)

    assert frame_cycles(65535) == 1_048_576
    assert close(sclk_hz(65535), 381.4697265625)
    assert close(byte_rate(65535), 47.6837158203125)
    assert idle_latency_cycles(65535) == 1_048_577
    assert close(fifo_buffer_time_s(65535), 16 * 1_048_576 / PCLK_HZ)

    assert burst_cs_low_cycles(0, 16) == 257
    assert burst_cs_low_cycles(0, 1) == 17
    assert burst_cs_low_cycles(1, 16) == 16 * 32 + 2
    assert close(boundary_bubble_penalty(1, 0), 16 / 17)

    # 16-byte burst, no APB service: the FIFO exactly covers the burst.
    t16 = trace_burst(0, preload=16, frames=16)
    assert len(t16.start_cycles) == 16
    assert len(t16.completion_cycles) == 16
    assert t16.start_cycles == [1 + 16 * i for i in range(16)]
    assert t16.completion_cycles == [1 + 16 * (i + 1) for i in range(16)]
    assert t16.completion_cycles[-1] == 257
    assert t16.tx_levels == list(range(15, -1, -1))
    assert t16.rx_levels == list(range(1, 17))
    assert t16.tx_ovf == 0
    assert t16.rx_ovf == 0

    # 17th frame with one late TX push: RX_OVF at the 17th completion.
    t17 = trace_burst(0, preload=16, frames=17, extra_push_after_first_pop=True)
    assert len(t17.start_cycles) == 17
    assert t17.start_cycles[-1] == 257
    assert t17.completion_cycles[-1] == 273
    assert t17.tx_levels == [16] + list(range(15, -1, -1))
    assert t17.rx_levels == list(range(1, 17)) + [16]
    assert t17.tx_ovf == 0
    assert t17.rx_ovf == 1

    # TX FIFO overflow on preload.
    t_ovf = trace_burst(0, preload=17, frames=16)
    assert t_ovf.tx_ovf == 1
    assert t_ovf.tx_levels == list(range(15, -1, -1))

    # A 1-frame burst at DIV=1: start=1, completion=33.
    t1 = trace_burst(1, preload=1, frames=1)
    assert t1.start_cycles == [1]
    assert t1.completion_cycles == [33]
    assert t1.tx_levels == [0]
    assert t1.rx_levels == [1]

    # Option table throughput is SCLK-limited for all credible options.
    assert close(PCLK_HZ / (frame_cycles(0) + 0), 3_125_000.0)
    assert close(PCLK_HZ / (frame_cycles(0) + 1), 2_941_176.470588235)

    print("Self-test: PASS")
    return 0


# ---------------------------------------------------------------------------
# Entry points
# ---------------------------------------------------------------------------


def main() -> int:
    print_header()
    print_assumptions()
    print_divider_table()
    print_apb_section()
    print_fifo_trace()
    print_option_table()
    return selftest()


class PerfModelTest(unittest.TestCase):
    """Unittest wrapper for environments that only allow `python -m unittest`."""

    def test_main(self) -> None:
        self.assertEqual(main(), 0)


if __name__ == "__main__":
    raise SystemExit(main())
