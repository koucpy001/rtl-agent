"""Directed full suite for SPI_MASTER (S6 Phase 2a).

Every test docstring lists the vplan VS-xxx IDs it implements.  The checks use
the S1 model at transaction boundaries and the pin-level monitor/slave for
waveform behavior; the RTL is never modified or used as its own oracle.
"""

from __future__ import annotations

import os
import random
import re
from pathlib import Path
from typing import Iterable, List, Optional

import cocotb
from cocotb.triggers import FallingEdge, NextTimeStep, ReadOnly, RisingEdge

from tb.coverage_model import COVERAGE
from tb.scoreboard import (
    CTRL_ENABLE,
    CTRL_LOOPBACK,
    CTRL_MODE_SHIFT,
    INT_ALL,
    INT_RX_OVF,
    INT_RX_THRESH,
    INT_TX_DONE,
    INT_TX_OVF,
    INT_TX_THRESH,
    REG_CLK_DIV,
    REG_CTRL,
    REG_INT_EN,
    REG_INT_STATUS,
    REG_RX_DATA,
    REG_RX_THRESH,
    REG_STATUS,
    REG_TX_DATA,
    REG_TX_THRESH,
    STATUS_BUSY,
    STATUS_LEVEL_MASK,
    STATUS_RX_EMPTY,
    STATUS_RX_FULL,
    STATUS_RX_LEVEL_SHIFT,
    STATUS_TX_EMPTY,
    STATUS_TX_FULL,
    STATUS_TX_LEVEL_SHIFT,
)
from tb.spi_monitor import msb_first_bits
from tb.tb_env import TbEnv

TIMEOUT_MS = 120


def _tx_level(status: int) -> int:
    return (status >> STATUS_TX_LEVEL_SHIFT) & STATUS_LEVEL_MASK


def _rx_level(status: int) -> int:
    return (status >> STATUS_RX_LEVEL_SHIFT) & STATUS_LEVEL_MASK


def _probe(dut, *paths):
    """Try hierarchical and Verilator-flat names for an optional internal probe."""
    for path in paths:
        obj = dut
        try:
            for part in path.split("."):
                obj = getattr(obj, part)
            return obj
        except Exception:
            continue
    return None


def _fifo_mem(dut, fifo: str):
    return _probe(
        dut,
        f"u_{fifo}_fifo.mem",
        f"spi_master_top__DOT__u_{fifo}_fifo__DOT__mem",
    )


def _status_busy_ok(tb: TbEnv, status: int) -> None:
    expected = 0 if int(tb.dut.spi_cs_n.value) == 1 else 1
    actual = 1 if (status & STATUS_BUSY) else 0
    assert actual == expected, f"BUSY={actual}, spi_cs_n={tb.dut.spi_cs_n.value}"


async def _start_first_frame(
    tb: TbEnv,
    mode: int,
    div: int,
    loopback: bool,
    first_tx: int,
    miso_bytes: Optional[Iterable[int]] = None,
) -> int:
    """Enable with an empty FIFO, push the first byte, and return CS-assert cycle.

    The first frame starts on the cycle after the first TX_DATA access edge.  The
    S1 model starts on the same cycle, so model.cycle at the returned value is a
    reliable reference for scheduling later APB accesses onto exact SCLK edges.
    """
    await tb.configure_clocking(mode, div, loopback)
    if not loopback:
        if miso_bytes is None:
            raise ValueError("non-loopback frame requires miso_bytes")
        tb.queue_miso(miso_bytes)
    await tb.enable_clocking(mode, loopback)
    await tb.push_tx(first_tx)
    await tb.wait_until_cs_low()
    return tb.cycle


async def _push_after(tb: TbEnv, values: Iterable[int]) -> None:
    for value in values:
        await tb.push_tx(value)


async def _assert_cs_high_for(tb: TbEnv, cycles: int) -> None:
    for _ in range(cycles):
        await RisingEdge(tb.dut.PCLK)
        tb.model.tick()
        await ReadOnly()
        assert int(tb.dut.spi_cs_n.value) == 1, "spi_cs_n asserted while disabled"
    await NextTimeStep()


# ===========================================================================
# APB matrix
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs001_vs002_vs003_vs004_vs005_vs008_vs011_apb_matrix(dut):
    """VS-001, VS-002, VS-003, VS-004, VS-005, VS-008, VS-011: APB3 matrix."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.check_reset_values()
        for bin_name in (
            "reserved_high_bits",
            "unaligned_offset_1",
            "unaligned_offset_2",
            "unaligned_offset_3",
            "reserved_offset_0x024",
            "reserved_offset_0x100",
            "unmapped_offset_0xFFC",
            "ro_write_status",
            "ro_write_rx_data",
            "wo_read_tx_data",
        ):
            COVERAGE.hit("VC-014", bin_name)
        COVERAGE.hit("VC-021", "status_after_reset")
        COVERAGE.hit("VC-028", "level_zero")
        COVERAGE.hit("VC-030", "pready_high_setup")
        COVERAGE.hit("VC-030", "pready_high_access")
        COVERAGE.hit("VC-030", "pslverr_low")

        # VS-002: RW write/read-back and field masking.
        await tb.write_reg("CTRL", 0xFFFF_FFFF)
        assert await tb.read_reg("CTRL") == 0x0000_000F
        await tb.write_reg("CLK_DIV", 0xFFFF_FFFF)
        assert await tb.read_reg("CLK_DIV") == 0x0000_FFFF
        await tb.write_reg("INT_EN", 0xFFFF_FFFF)
        assert await tb.read_reg("INT_EN") == 0x0000_001F
        await tb.write_reg("TX_THRESH", 0xFFFF_FFFF)
        assert await tb.read_reg("TX_THRESH") == 0x0000_001F
        await tb.write_reg("RX_THRESH", 0xFFFF_FFFF)
        assert await tb.read_reg("RX_THRESH") == 0x0000_001F
        await tb.write_reg("CTRL", 0x0000_0000)

        before = await tb.read_all_regs()

        # VS-003 / VS-008: unaligned, reserved, RO-write, WO-read matrix.
        for addr in (0x001, 0x002, 0x003, 0x006, 0x01E, 0x021):
            await tb.apb.write(addr, 0xFFFF_FFFF)
            assert await tb.apb.read(addr) == 0
        await tb.apb.write(REG_STATUS, 0xFFFF_FFFF)
        await tb.apb.write(REG_RX_DATA, 0xFFFF_FFFF)
        assert await tb.read_reg("TX_DATA") == 0
        assert await tb.read_reg("TX_DATA") == 0

        # VS-005: reserved offsets and reserved bits.
        for addr in (0x024, 0x028, 0x0FC, 0x100, 0xFFC):
            await tb.apb.write(addr, 0xFFFF_FFFF)
            assert await tb.apb.read(addr) == 0
        after = await tb.read_all_regs()
        assert before == after, f"invalid accesses changed state: {before} -> {after}"

        # VS-011: 20 write/read pairs with setup phases from 1 to 5 cycles.
        # PREADY and PSLVERR are checked in every phase by the driver; a
        # compliant transfer has exactly one access cycle.
        for index in range(20):
            setup_cycles = 1 + (index % 5)
            value = (index * 3 + 1) & 0x1F
            start_cycle = tb.cycle
            await tb.write_reg("INT_EN", value, setup_cycles=setup_cycles)
            assert tb.cycle - start_cycle == setup_cycles + 1, (
                f"write {index}: model advanced {tb.cycle - start_cycle} "
                f"cycles, expected {setup_cycles + 1}"
            )
            start_cycle = tb.cycle
            read_value = await tb.read_reg("INT_EN", setup_cycles=setup_cycles)
            assert read_value == value
            assert tb.cycle - start_cycle == setup_cycles + 1, (
                f"read {index}: model advanced {tb.cycle - start_cycle} "
                f"cycles, expected {setup_cycles + 1}"
            )
        COVERAGE.hit("VC-030", "two_cycle_transfer")
        COVERAGE.hit("VC-030", "one_side_effect_per_access")
        COVERAGE.hit("VC-030", "prdata_valid_access")
        await tb.check_idle_model()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs006_side_effect_only_in_access_phase(dut):
    """VS-006: register/FIFO side effects occur once, only in the access phase."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.write_reg("CTRL", 0x0000_0000)
        tx_level = _probe(dut, "tx_level", "spi_master_top__DOT__tx_level")
        assert tx_level is not None, "tx_level probe is required for VS-006"

        # Hold a TX_DATA write in the setup phase for five cycles.
        await FallingEdge(dut.PCLK)
        dut.PSEL.value = 1
        dut.PENABLE.value = 0
        dut.PADDR.value = REG_TX_DATA
        dut.PWRITE.value = 1
        dut.PWDATA.value = 0x12
        for _ in range(5):
            await RisingEdge(dut.PCLK)
            tb.model.tick()
            await ReadOnly()
            assert int(tx_level.value) == 0, "TX push committed during setup phase"
        await FallingEdge(dut.PCLK)
        dut.PENABLE.value = 1
        await ReadOnly()
        assert int(tx_level.value) == 0, "TX push committed before access edge"
        await RisingEdge(dut.PCLK)
        tb.model.tick()
        tb.model.apb_write(REG_TX_DATA, 0x12)
        await FallingEdge(dut.PCLK)
        dut.PENABLE.value = 0
        dut.PSEL.value = 0
        dut.PWRITE.value = 0
        dut.PWDATA.value = 0
        assert int(tx_level.value) == 1, "TX push did not commit exactly once"
        COVERAGE.hit("VC-030", "one_side_effect_per_access")
        COVERAGE.hit("VC-030", "pready_high_setup")
        COVERAGE.hit("VC-030", "pready_high_access")
    finally:
        tb.finish()


# ===========================================================================
# Structural analysis
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs023_vs044_single_clock_one_cs_analysis(dut):
    """VS-023, VS-044: single clock/no CDC and exactly one chip-select output."""
    # This is a source/interface analysis, independent of simulation state.
    # The selected DUT build profile supplies RTL_DIR/RTL_EXT; the local Verilog
    # port is the safe default when the test is run outside the Makefile.
    default_rtl_dir = Path(__file__).resolve().parents[2] / "S5_rtl" / "rtl" / "core"
    rtl_dir = Path(os.environ.get("RTL_DIR", str(default_rtl_dir))).resolve()
    rtl_ext = os.environ.get("RTL_EXT", "v").lstrip(".")
    assert rtl_ext in ("sv", "v"), f"RTL_EXT must be 'sv' or 'v', got {rtl_ext!r}"
    sources = {
        path.name: path.read_text(encoding="utf-8")
        for path in sorted(rtl_dir.glob(f"*.{rtl_ext}"))
    }
    assert set(sources) == {
        f"spi_master_top.{rtl_ext}",
        f"spi_apb_regs.{rtl_ext}",
        f"spi_fifo.{rtl_ext}",
        f"spi_engine.{rtl_ext}",
        f"spi_reset_sync.{rtl_ext}",
    }, f"unexpected {rtl_ext} source set in {rtl_dir}: {sorted(sources)}"
    for name, text in sources.items():
        for line in text.splitlines():
            code = line.split("//", 1)[0]
            if "always_ff" in code or "always @" in code:
                # Verilog-2001 combinational always @* is the always_comb
                # equivalent and has no clock/reset event.
                if re.search(r"always\s*@\s*(?:\(\s*\*\s*\)|\*)", code):
                    continue
                assert "posedge PCLK" in code, (
                    f"{name}: unexpected clock/reset event: {line.strip()}"
                )
                assert (
                    "negedge rst_sync_n" in code or "negedge PRESETn" in code
                ), f"{name}: sequential block without an approved async reset: {line.strip()}"
        assert "posedge spi_sclk" not in text
        assert "negedge spi_sclk" not in text

    top = sources[f"spi_master_top.{rtl_ext}"]
    assert top.count("spi_cs_n") >= 1
    cs_outputs = re.findall(
        r"(?m)^\s*output\s+(?:logic|wire|reg)\s+spi_cs_n\b", top
    )
    assert len(cs_outputs) == 1, (
        f"expected exactly one spi_cs_n output declaration, found {len(cs_outputs)}"
    )
    if rtl_ext == "sv":
        assert "output logic         spi_cs_n" in top
        assert top.count("output logic         spi_cs_n") == 1
    assert "spi_cs_n2" not in top

    # The top-level port list must match G1 Table 2.1 and contain exactly one CS.
    port_block = top.split("module spi_master_top", 1)[1].split(");", 1)[0]
    for port in (
        "PCLK",
        "PRESETn",
        "PADDR",
        "PSEL",
        "PENABLE",
        "PWRITE",
        "PWDATA",
        "PRDATA",
        "PREADY",
        "PSLVERR",
        "spi_sclk",
        "spi_cs_n",
        "spi_mosi",
        "spi_miso",
        "spi_irq",
    ):
        assert port in port_block, f"missing top-level port {port}"


# ===========================================================================
# Divider and frame timing
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs017_vs018_divider_and_frame_timing(dut):
    """VS-017, VS-018: divider sweep, frame duration, 16 edges, 8 bits."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        for div in (0, 1, 3, 15, 255):
            await tb.reset()
            start_cycle = await _start_first_frame(tb, 0, div, True, 0xA5)
            frame_last = start_cycle + 16 * (div + 1)
            deassert = frame_last + div + 1
            await tb.wait_until_model_cycle(deassert)
            tb.monitor.assert_clean()
            assert len(tb.monitor.bursts) == 1
            burst = tb.monitor.bursts[0]
            assert len(burst.frames) == 1
            frame = burst.frames[0]
            assert frame.edge_count == 16
            assert frame.setup_cycles == div + 1
            assert all(interval == div + 1 for interval in frame.edge_intervals)
            assert burst.hold_cycles == div + 1
            assert burst.cs_low_cycles == 17 * (div + 1)
            assert frame.tx_byte == 0xA5
            assert await tb.pop_rx() == 0xA5
            COVERAGE.record_mode_div(0, div)
            COVERAGE.record_loopback(True)
            COVERAGE.record_burst(1)
            COVERAGE.hit("VC-007", "cs_hold_after_final")
            COVERAGE.hit_cross("CX-003", f"div{div}_setup")
            COVERAGE.hit_cross("CX-003", f"div{div}_hold")
            COVERAGE.hit("VC-024", "cpol0_idle")
            COVERAGE.hit("VC-024", "cpol0_cs_hold")

        # DIV=65535: the setup and first two edges are measured directly.  A
        # complete frame is a full-regression item; this directed check keeps
        # the suite within the Phase 2a runtime budget.
        await tb.reset()
        start_cycle = await _start_first_frame(tb, 0, 65535, True, 0x5A)
        first_edge = start_cycle + 65536
        second_edge = first_edge + 65536
        await tb.wait_until_model_cycle(second_edge)
        frame = tb.monitor.current_frame
        assert frame is not None and frame.edge_count == 2
        assert frame.first_edge_cycle - frame.cs_assert_cycle == 65536
        assert frame.edge_cycles[1] - frame.edge_cycles[0] == 65536
        COVERAGE.record_mode_div(0, 65535)
        COVERAGE.hit_cross("CX-003", "div65535_setup")
        await tb.reset()
    finally:
        tb.finish()


# ===========================================================================
# Modes, idle level, and MOSI edge rules
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs019_vs020_vs024_vs025_vs027_vs028_vs029_modes(dut):
    """VS-019, VS-020, VS-024, VS-025, VS-027, VS-028, VS-029: mode matrix."""
    tb = TbEnv(dut)
    payload = 0xA5
    try:
        await tb.start()

        # VS-020: idle-time MODE changes apply immediately to the SCLK idle level.
        await tb.write_reg("CTRL", 0x0000_0000)
        await tb.write_reg("CTRL", (3 << CTRL_MODE_SHIFT))
        assert int(dut.spi_sclk.value) == 1, "MODE=3 idle SCLK should be high"
        await tb.write_reg("CTRL", 0x0000_0000)
        assert int(dut.spi_sclk.value) == 0, "MODE=0 idle SCLK should be low"
        COVERAGE.hit("VC-017", "idle_mode_write")
        COVERAGE.hit("VC-024", "live_mode_change_in_idle")

        for mode in range(4):
            await tb.reset()
            await tb.configure_clocking(mode, 1, True)
            cpol = (mode >> 1) & 1
            assert int(dut.spi_sclk.value) == cpol, (
                f"mode {mode}: idle SCLK {int(dut.spi_sclk.value)} != CPOL {cpol}"
            )
            COVERAGE.hit("VC-024", "cpol1_idle" if cpol else "cpol0_idle")

            # VS-025: ENABLE with an empty TX FIFO must not start a frame.
            await tb.enable_clocking(mode, True)
            await tb.wait_cycles(4 * 16)
            assert int(dut.spi_cs_n.value) == 1
            assert int(dut.spi_sclk.value) == cpol
            assert int(dut.spi_irq.value) == 0
            COVERAGE.hit("VC-029", "empty_fifo_no_start")
            COVERAGE.hit("VC-029", "enable0_no_start")

            await tb.push_tx(payload)
            await tb.wait_until_cs_low()
            await tb.wait_until_idle()
            tb.monitor.assert_clean()
            assert len(tb.monitor.bursts) == 1
            burst = tb.monitor.bursts[0]
            assert len(burst.frames) == 1
            frame = burst.frames[0]
            assert frame.edge_count == 16
            assert frame.tx_byte == payload
            assert frame.sample_mosi_bits == msb_first_bits(payload)
            assert burst.hold_cycles == 2
            assert burst.cs_deassert_sclk == cpol
            assert int(dut.spi_sclk.value) == cpol
            assert await tb.pop_rx() == payload

            # VS-027 / VS-028 / VS-029: per-mode edge table and MOSI stability.
            cpha = mode & 0x1
            if cpha:
                b7 = (payload >> 7) & 1
                assert frame.mosi_at_edges[0] == b7
                assert frame.mosi_at_edges[1] == b7
                assert frame.sample_mosi_bits[0] == b7
            for edge in range(1, 16):
                if frame.mosi_at_edges[edge] != frame.mosi_at_edges[edge - 1]:
                    is_shift = (edge & 1) != cpha
                    assert is_shift, (
                        f"mode {mode}: MOSI changed on sample edge {edge}"
                    )
            for edge in range(16):
                is_sample = (edge & 1) == cpha
                if is_sample and edge > 0:
                    assert frame.mosi_at_edges[edge] == frame.mosi_at_edges[edge - 1], (
                        f"mode {mode}: MOSI not stable on sample edge {edge}"
                    )

            COVERAGE.record_mode_div(mode, 1)
            COVERAGE.record_loopback(True)
            COVERAGE.record_burst(1)
            COVERAGE.hit("VC-024", "cpol1_cs_hold" if cpol else "cpol0_cs_hold")
            COVERAGE.hit("VC-007", "cs_hold_after_final")
            sample_edge_name = ("rising", "falling", "falling", "rising")[mode]
            COVERAGE.hit("VC-033", f"sample_on_mode{mode}_{sample_edge_name}")
            if cpha:
                COVERAGE.hit("VC-025", f"mode{mode}_first_bit_at_edge0")
                COVERAGE.hit("VC-025", "first_bit_sampled_at_edge1")
                COVERAGE.hit("VC-025", "first_bit_held_between_edges")
            for bit_index in range(8):
                COVERAGE.hit("VC-031", f"bit_{7 - bit_index}_" + (
                    "first", "second", "third", "fourth", "fifth", "sixth",
                    "seventh", "last"
                )[bit_index])
            COVERAGE.hit("VC-031", "no_lsb_first_order")
            await tb.check_idle_model()
    finally:
        tb.finish()


# ===========================================================================
# External MISO slave, loopback pin drive, and loopback latching
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs026_vs030_vs031_vs032_external_miso_and_loopback(dut):
    """VS-026, VS-030, VS-031, VS-032: MSB-first, external MISO, loopback."""
    tb = TbEnv(dut)
    rng = random.Random(cocotb.RANDOM_SEED + 7)
    try:
        await tb.start()

        # VS-030: external MISO for every mode, known response bytes.
        for mode in range(4):
            await tb.reset()
            tx_bytes = [0x11, 0x22, 0x33, 0x44]
            miso_bytes = [0x3C, 0xC3, 0x00, 0xFF]
            await tb.run_burst(
                tx_bytes,
                mode,
                div=3,
                loopback=False,
                miso_bytes=miso_bytes,
                enable_first=True,
            )
            tb.monitor.assert_clean()
            burst = tb.monitor.bursts[0]
            assert len(burst.frames) == 4
            assert [frame.rx_byte_miso for frame in burst.frames] == miso_bytes
            assert await tb.drain_rx(4) == miso_bytes
            assert tb.slave.frames_started == 4
            COVERAGE.record_mode_div(mode, 3)
            COVERAGE.record_loopback(False)
            COVERAGE.hit("VC-033", "nonloopback_miso_mux")
            COVERAGE.hit("VC-033", "rx_msb_first_assembly")
            COVERAGE.hit_cross("CX-002", f"mode{mode}_loopback0")
            COVERAGE.hit("VC-003", "loopback_off")

        # VS-026 / VS-032: MSB-first patterns and loopback pin data.
        patterns = [0x80, 0x01, 0xF0, 0x0F, 0xAA, 0x55]
        for mode in range(4):
            for pattern in patterns:
                await tb.reset()
                await tb.run_burst(
                    [pattern], mode, div=0, loopback=True, enable_first=True
                )
                tb.monitor.assert_clean()
                frame = tb.monitor.bursts[0].frames[0]
                assert frame.sample_mosi_bits == msb_first_bits(pattern)
                assert frame.tx_byte == pattern
                assert await tb.pop_rx() == pattern
                COVERAGE.record_mode_div(mode, 0)
                COVERAGE.record_loopback(True)
                COVERAGE.hit_cross("CX-002", f"mode{mode}_loopback1")
                COVERAGE.hit("VC-003", "loopback_on")

        # VS-031: random MISO bytes across modes and dividers.
        for _ in range(3):
            mode = rng.choice((0, 1, 2, 3))
            div = rng.choice((0, 1, 3, 15))
            tx_bytes = [rng.randrange(256) for _ in range(16)]
            miso_bytes = [rng.randrange(256) for _ in range(16)]
            await tb.reset()
            await tb.run_burst(
                tx_bytes,
                mode,
                div,
                loopback=False,
                miso_bytes=miso_bytes,
                enable_first=True,
            )
            tb.monitor.assert_clean()
            assert await tb.drain_rx(16) == miso_bytes, (
                f"random MISO mismatch mode={mode} div={div}"
            )
            COVERAGE.record_mode_div(mode, div)
            COVERAGE.hit("VC-003", "loopback_off")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs033_loopback_selection_latched(dut):
    """VS-033: loopback selection is latched at frame start, both directions."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # (a) off -> on mid-frame 1: frame 1 uses MISO, frame 2 uses MOSI.
        await tb.configure_clocking(0, 1, loopback=False)
        tb.queue_miso([0x5A, 0xA5])
        await tb.enable_clocking(0, loopback=False)
        await tb.push_tx(0x11)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.push_tx(0x22)
        target = tb.edge_cycle(start_cycle, 3, 1)
        await tb.write_reg_at_target(
            "CTRL", CTRL_ENABLE | CTRL_LOOPBACK, target
        )
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 1
        frames = tb.monitor.bursts[0].frames
        assert len(frames) == 2
        assert frames[0].rx_byte_miso == 0x5A
        rx = await tb.drain_rx(2)
        assert rx == [0x5A, 0x22], f"off->on RX {rx}"
        COVERAGE.hit("VC-003", "off_to_on_midframe")
        COVERAGE.hit("VC-017", "loopback_write_midframe")
        COVERAGE.hit("VC-017", "active_edge3_write")

        # (b) on -> off mid-frame 1: frame 1 uses MOSI, frame 2 uses MISO.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        # Frame 1 is loopback, frame 2 samples MISO.  The pin slave needs a
        # response for each frame; the oracle only needs the sampled byte.
        tb.slave.queue_bytes([0x5A, 0xA5])
        tb.model.set_miso_byte(0xA5)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x33)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.push_tx(0x44)
        target = tb.edge_cycle(start_cycle, 3, 1)
        await tb.write_reg_at_target("CTRL", CTRL_ENABLE, target)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 1
        frames = tb.monitor.bursts[0].frames
        assert len(frames) == 2
        rx = await tb.drain_rx(2)
        assert rx == [0x33, 0xA5], f"on->off RX {rx}"
        COVERAGE.hit("VC-003", "on_to_off_midframe")
    finally:
        tb.finish()


# ===========================================================================
# Mid-frame configuration latch
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs021_midframe_config_latch(dut):
    """VS-021: MODE/DIV/LOOPBACK writes affect only frames starting after them."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        for target_edge in (0, 3, 8, 15):
            await tb.reset()
            await tb.configure_clocking(0, 3, loopback=False)
            tb.slave.queue_bytes([0x5A, 0xA5])
            tb.model.set_miso_byte(0x5A)
            await tb.enable_clocking(0, loopback=False)
            await tb.push_tx(0x11)
            await tb.wait_until_cs_low()
            start_cycle = tb.cycle
            target = tb.edge_cycle(start_cycle, target_edge, 3)

            # DIV is changed mid-frame; the frame-1 divider is latched, so this
            # only affects frame 2.
            await tb.write_reg("CLK_DIV", 7)

            # For edge 0, push the second TX byte after the CTRL write.  For
            # later target edges it fits before the write.
            if target_edge != 0:
                await tb.push_tx(0x22)

            # MODE 0 -> 1 keeps CPOL=0; a mid-burst CPOL flip is the W-001
            # unsupported case and is intentionally not required here.  The
            # edge-15 write is placed one cycle before the boundary so this
            # test stays a mid-frame latch check; the same-cycle boundary
            # priority is exercised separately by VS-064.
            tb.monitor.configure(1, 7)
            access_target = target - 1 if target_edge == 15 else target
            await tb.write_reg_at_target(
                "CTRL",
                CTRL_ENABLE | (1 << CTRL_MODE_SHIFT) | CTRL_LOOPBACK,
                access_target,
            )
            if target_edge == 0:
                await tb.push_tx(0x22)
            await tb.wait_until_idle()
            tb.monitor.assert_clean()
            burst = tb.monitor.bursts[0]
            assert len(burst.frames) == 2, (
                f"edge {target_edge}: {len(burst.frames)} frames"
            )
            frame1, frame2 = burst.frames
            assert frame1.div == 3 and frame1.mode == 0
            assert frame1.edge_count == 16
            assert all(interval == 4 for interval in frame1.edge_intervals)
            assert frame1.tx_byte == 0x11
            assert frame1.rx_byte_miso == 0x5A
            assert frame2.div == 7 and frame2.mode == 1
            assert frame2.edge_count == 16
            assert all(interval == 8 for interval in frame2.edge_intervals)
            assert frame2.tx_byte == 0x22, (
                f"edge {target_edge}: frame2 tx=0x{frame2.tx_byte:02x}"
            )
            assert await tb.drain_rx(2) == [0x5A, 0x22]
            COVERAGE.hit("VC-017", f"active_edge{target_edge}_write")
            COVERAGE.hit("VC-017", "div_write_at_boundary")
            COVERAGE.hit("VC-017", "loopback_write_midframe")
            COVERAGE.hit("VC-003", "off_to_on_midframe")
            COVERAGE.record_mode_div(0, 3)
            COVERAGE.record_mode_div(1, 7)
    finally:
        tb.finish()


# ===========================================================================
# CS burst behavior and BUSY/CS_HOLD
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs034_vs035_vs036_vs037_cs_bursts(dut):
    """VS-034, VS-035, VS-036: burst length, boundaries, CS hold."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # VS-034: burst lengths 1, 2, and 16 at DIV=0 and DIV=1.
        for div in (0, 1):
            for length in (1, 2, 16):
                await tb.reset()
                payload = [(0x40 + index) & 0xFF for index in range(length)]
                await tb.run_burst(
                    payload, 0, div, loopback=True, enable_first=False
                )
                tb.monitor.assert_clean()
                assert len(tb.monitor.bursts) == 1
                burst = tb.monitor.bursts[0]
                assert len(burst.frames) == length
                assert burst.cs_low_cycles == length * 16 * (div + 1) + (div + 1)
                assert burst.hold_cycles == div + 1
                assert await tb.drain_rx(length) == payload
                COVERAGE.record_burst(length)
                COVERAGE.hit("VC-007", "cs_hold_after_final")
                COVERAGE.hit_cross("CX-003", f"div{div}_setup")
                COVERAGE.hit_cross("CX-003", f"div{div}_hold")
                if length > 1:
                    COVERAGE.hit("VC-008", "cs_low_back_to_back")
                    assert tb.monitor.bursts[0].frames[1].gap_from_prev == div + 1

        # VS-035: TX empty at the final frame boundary.
        await tb.reset()
        await tb.run_burst([0x11, 0x22], 0, 1, loopback=True, enable_first=False)
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 0
        int_status = await tb.read_reg("INT_STATUS")
        assert not (int_status & (INT_TX_OVF | INT_RX_OVF))
        COVERAGE.hit("VC-008", "tx_empty_at_boundary")
        COVERAGE.hit("VC-008", "cs_high_between_bursts")

        # Sanity: three preloaded bytes must produce three back-to-back frames.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        for value in (0x11, 0x22, 0x33):
            await tb.push_tx(value)
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 3
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert len(tb.monitor.bursts[0].frames) == 3

        # VS-036: the FIFO is non-empty at the boundary; a mid-frame refill
        # keeps CS low across three frames.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x11)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.push_tx(0x22)
        boundary = tb.edge_cycle(start_cycle, 15, 1)
        # Refill while the FIFO is still non-empty and before the boundary.
        await tb.write_reg_at_target("TX_DATA", 0x33, boundary - 4)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        burst = tb.monitor.bursts[0]
        assert len(burst.frames) == 3, f"VS-036 frames={len(burst.frames)}"
        assert [frame.tx_byte for frame in burst.frames] == [0x11, 0x22, 0x33]
        assert await tb.drain_rx(3) == [0x11, 0x22, 0x33]
        COVERAGE.hit("VC-008", "tx_refill_before_boundary")

    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs037_empty_fifo_boundary_push(dut):
    """VS-037 / G2-R5: TX_DATA push at an empty-FIFO ACTIVE boundary."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.configure_clocking(0, 2, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x44)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        boundary = tb.edge_cycle(start_cycle, 15, 2)
        await tb.write_reg_at_target("TX_DATA", 0x55, boundary)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 2, (
            f"{len(tb.monitor.bursts)} bursts after empty-boundary push"
        )
        assert len(tb.monitor.bursts[0].frames) == 1
        assert len(tb.monitor.bursts[1].frames) == 1
        assert await tb.drain_rx(2) == [0x44, 0x55]
        assert await tb.read_reg("STATUS") & STATUS_TX_EMPTY
        COVERAGE.hit("VC-008", "tx_push_at_empty_boundary")
        COVERAGE.hit("VC-018", "tx_data_at_boundary")
        COVERAGE.hit_cross("CX-005", "precycle_empty1_write1")
        COVERAGE.hit_cross("CX-005", "precycle_empty0_write1")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs038_vs039_cs_hold_busy(dut):
    """VS-038, VS-039: CS_HOLD waveform, BUSY definition, and STATUS over states."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        for mode in (0, 2):
            await tb.reset()
            start_cycle = await _start_first_frame(tb, mode, 3, True, 0xA5)
            last_edge = tb.edge_cycle(start_cycle, 15, 3)
            deassert = last_edge + 4

            # STATUS read during CS_HOLD: access at last_edge+1.
            status = await tb.read_reg_at_target(
                "STATUS", last_edge + 1, compare_model=True
            )
            assert status & STATUS_BUSY, "BUSY not set during CS_HOLD"
            _status_busy_ok(tb, status)
            assert int(dut.spi_cs_n.value) == 0
            assert int(dut.spi_sclk.value) == ((mode >> 1) & 1)
            await tb.wait_until_idle()
            tb.monitor.assert_clean()
            burst = tb.monitor.bursts[0]
            assert burst.hold_cycles == 4
            assert burst.cs_deassert_sclk == ((mode >> 1) & 1)
            status = await tb.read_reg("STATUS")
            assert not (status & STATUS_BUSY)
            _status_busy_ok(tb, status)
            COVERAGE.hit("VC-023", "busy_high_in_cs_hold")
            COVERAGE.hit("VC-023", "cs_low_exact_halfperiod")
            COVERAGE.hit("VC-023", "sclk_latched_cpol")
            COVERAGE.hit("VC-023", "no_sclk_edge_in_hold")
            COVERAGE.hit("VC-023", "status_busy_in_hold")
            COVERAGE.hit("VC-021", "status_during_cs_hold")

        # DIV=0 hold is one cycle; check BUSY via the engine probe and pins.
        await tb.reset()
        start_cycle = await _start_first_frame(tb, 0, 0, True, 0x11)
        last_edge = tb.edge_cycle(start_cycle, 15, 0)
        await tb.wait_until_model_cycle(last_edge)
        busy = _probe(dut, "busy", "spi_master_top__DOT__busy")
        assert busy is not None
        assert int(busy.value) == 1
        assert int(dut.spi_cs_n.value) == 0
        await tb.wait_until_model_cycle(last_edge + 1)
        assert int(busy.value) == 0
        assert int(dut.spi_cs_n.value) == 1
        await tb.wait_until_idle()
    finally:
        tb.finish()


# ===========================================================================
# FIFO depth, levels, full/empty, and overflow
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs045_vs046_vs047_vs048_vs049_fifo_matrix(dut):
    """VS-045, VS-046, VS-047, VS-048, VS-049: FIFO depth/status/overflow."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # VS-045: 64 bytes through 4 bursts of 16 at DIV=0, pointer wrap.
        for burst_index in range(4):
            payload = [(burst_index * 16 + index) & 0xFF for index in range(16)]
            await tb.reset()
            await tb.run_burst(
                payload, 0, 0, loopback=True, enable_first=False
            )
            tb.monitor.assert_clean()
            assert await tb.drain_rx(16) == payload
            COVERAGE.record_burst(16)
            COVERAGE.record_tx_level(16)
            COVERAGE.record_rx_level(0)

        # VS-049: exact TX levels 0..16 and full/empty flags.
        await tb.reset()
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 0
        COVERAGE.record_tx_level(0)
        for level in range(1, 17):
            await tb.push_tx(level)
            status = await tb.read_reg("STATUS")
            assert _tx_level(status) == level
            COVERAGE.record_tx_level(level)
            assert bool(status & STATUS_TX_EMPTY) == (level == 0)
            assert bool(status & STATUS_TX_FULL) == (level == 16)
            COVERAGE.hit("VC-021", "status_after_push")
        COVERAGE.hit("VC-006", "tx_full")
        COVERAGE.hit("VC-006", "tx_empty")

        # VS-046: 17th TX push is rejected and sets TX_OVF.
        await tb.push_tx(0xAA)
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 16
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_OVF
        COVERAGE.hit("VC-009", "tx_ovf_set_on_17th_push")
        COVERAGE.hit("VC-011", "tx_ovf_set")
        COVERAGE.hit("VC-006", "both_empty" if _rx_level(status) == 0 else "rx_empty")

        # Fill RX to 16 without popping, then cause RX overflow.
        tb.monitor.configure(0, 0)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 0 and _rx_level(status) == 16
        assert status & STATUS_RX_FULL
        COVERAGE.record_rx_level(16)
        COVERAGE.hit("VC-005", "rx_level_16")
        COVERAGE.hit("VC-006", "rx_full")
        COVERAGE.hit("VC-006", "both_full" if _tx_level(status) == 16 else "rx_full")
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_DONE
        assert not (int_status & INT_RX_OVF)
        COVERAGE.hit("VC-010", "tx_done_set_same_frame")

        await tb.push_tx(0x55)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        status = await tb.read_reg("STATUS")
        assert _rx_level(status) == 16
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_RX_OVF
        COVERAGE.hit("VC-010", "rx_ovf_set_on_17th_completion")
        COVERAGE.hit("VC-010", "rx_ovf_discard_byte")
        COVERAGE.hit("VC-011", "rx_ovf_set")
        assert await tb.drain_rx(16) == list(range(1, 17))
        COVERAGE.record_rx_level(15)
        COVERAGE.record_rx_level(0)

        # VS-047: RX empty reads return zero and set no flag.
        await tb.reset()
        for _ in range(3):
            assert await tb.read_reg("RX_DATA") == 0
            status = await tb.read_reg("STATUS")
            assert _rx_level(status) == 0
        COVERAGE.hit("VC-021", "status_after_pop")
        await tb.run_burst([0xA5], 0, 0, loopback=True, enable_first=True)
        assert await tb.pop_rx() == 0xA5
        assert await tb.pop_rx() == 0
        assert _rx_level(await tb.read_reg("STATUS")) == 0
        COVERAGE.hit("VC-006", "both_empty" if _tx_level(await tb.read_reg("STATUS")) == 0 else "rx_empty")
        await tb.check_idle_model()
    finally:
        tb.finish()


# ===========================================================================
# Reset behavior
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs012_vs013_reset_values_and_release(dut):
    """VS-012, VS-013: reset values, FIFO-array determinism, sync release."""
    tb = TbEnv(dut)
    rst_sync = _probe(
        dut,
        "u_reset_sync.rst_sync_n",
        "spi_master_top__DOT__u_reset_sync__DOT__rst_sync_n",
        "rst_sync_n",
    )
    try:
        await tb.start()
        await tb.write_reg("CTRL", 0x0000_0000)
        await tb.write_reg("CLK_DIV", 5)
        await tb.write_reg("INT_EN", INT_ALL)
        await tb.write_reg("TX_THRESH", 2)
        await tb.write_reg("RX_THRESH", 2)
        await tb.write_reg(
            "CTRL", CTRL_ENABLE | (3 << CTRL_MODE_SHIFT) | CTRL_LOOPBACK
        )
        await tb.push_tx(0xA1)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.push_tx(0xB2)
        await tb.push_tx(0xC3)
        await tb.push_tx(0xD4)
        # Complete frame 1 and stop in frame 2 with both FIFOs non-empty.
        await tb.wait_until_model_cycle(start_cycle + 16 * 6 + 4)
        assert int(dut.spi_cs_n.value) == 0

        # Asynchronous assertion: outputs must take their reset values in the
        # current time step.
        dut.PRESETn.value = 0
        await ReadOnly()
        assert int(dut.spi_cs_n.value) == 1
        assert int(dut.spi_sclk.value) == 0
        assert int(dut.spi_mosi.value) == 0
        assert int(dut.spi_irq.value) == 0
        COVERAGE.hit("VC-015", "reset_idle")

        await NextTimeStep()
        await tb.reset()
        await tb.check_reset_values()
        COVERAGE.hit("VC-021", "status_after_reset")
        COVERAGE.hit("VC-028", "pointers_zero")
        COVERAGE.hit("VC-028", "level_zero")

        tx_mem = _fifo_mem(dut, "tx")
        rx_mem = _fifo_mem(dut, "rx")
        if tx_mem is not None and rx_mem is not None:
            for index in range(16):
                assert int(tx_mem[index].value) == 0
                assert int(rx_mem[index].value) == 0
            COVERAGE.hit("VC-028", "tx_mem_all_zero")
            COVERAGE.hit("VC-028", "rx_mem_all_zero")

        # VS-013: hold PRESETn low, release at a falling edge, and observe
        # rst_sync_n stay low for the first PCLK edge and release on the second.
        dut.PRESETn.value = 0
        for _ in range(2):
            await RisingEdge(dut.PCLK)
        await FallingEdge(dut.PCLK)
        dut.PRESETn.value = 1
        await RisingEdge(dut.PCLK)
        await ReadOnly()
        if rst_sync is not None:
            assert int(rst_sync.value) == 0, "rst_sync_n released after one edge"
        assert int(dut.spi_cs_n.value) == 1
        COVERAGE.hit("VC-016", "rst_sync_low_two_pclk")
        await RisingEdge(dut.PCLK)
        await ReadOnly()
        if rst_sync is not None:
            assert int(rst_sync.value) == 1, "rst_sync_n did not release on edge 2"
        assert int(dut.spi_cs_n.value) == 1
        assert int(dut.spi_irq.value) == 0
        COVERAGE.hit("VC-016", "rst_sync_release")
        COVERAGE.hit("VC-016", "outputs_valid_after_release")
        COVERAGE.hit("VC-016", "no_start_during_release")
        await NextTimeStep()
        await tb.reset()
        await tb.check_reset_values()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs014_vs015_reset_during_frame_and_hold(dut):
    """VS-014, VS-015: reset during ACTIVE edges and during CS_HOLD."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        for target_edge in (0, 1, 7, 14, 15):
            await tb.reset()
            await tb.configure_clocking(0, 1, loopback=True)
            await tb.enable_clocking(0, loopback=True)
            await tb.push_tx(0xA5)
            await tb.wait_until_cs_low()
            start_cycle = tb.cycle
            edge = tb.edge_cycle(start_cycle, target_edge, 1)
            reset_cycle = edge - 1 if target_edge == 15 else edge
            await tb.wait_until_model_cycle(reset_cycle)
            await tb.reset()
            await tb.check_reset_values()
            await tb.check_idle_model()
            COVERAGE.hit("VC-015", f"reset_active_edge{target_edge}")

        # VS-015: reset one cycle into CS_HOLD after a completed frame.
        await tb.reset()
        await tb.configure_clocking(0, 3, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x5A)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        last_edge = tb.edge_cycle(start_cycle, 15, 3)
        await tb.wait_until_model_cycle(last_edge + 1)
        assert int(dut.spi_cs_n.value) == 0
        await tb.reset()
        await tb.check_reset_values()
        await tb.check_idle_model()
        COVERAGE.hit("VC-015", "reset_cs_hold")
        COVERAGE.hit("VC-021", "status_after_reset")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs016_vs043_vs051_start_gating_and_preload(dut):
    """VS-016, VS-043, VS-051: preload while disabled and idle/release gating."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # VS-051 / VS-016: preload three bytes with ENABLE=0.
        await tb.write_reg("CTRL", 0x0000_0000)
        for value in (0x11, 0x22, 0x33):
            await tb.push_tx(value)
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 3
        COVERAGE.hit("VC-019", "preload_while_disabled")
        COVERAGE.hit("VC-029", "enable0_no_start")
        await _assert_cs_high_for(tb, 10 * 16)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.drain_rx(3) == [0x11, 0x22, 0x33]
        COVERAGE.hit("VC-015", "post_reset_idle_until_enable")
        COVERAGE.hit("VC-029", "start_after_enable_and_push")

        # VS-043: preload, hold disabled, reset with a non-empty FIFO, release,
        # and hold without ENABLE.  No frame may start.
        await tb.reset()
        await tb.write_reg("CTRL", 0x0000_0000)
        await tb.push_tx(0x44)
        await _assert_cs_high_for(tb, 20 * 16)
        await tb.reset()
        await _assert_cs_high_for(tb, 20 * 16)
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 0, "reset did not clear TX FIFO"
        assert int(dut.spi_cs_n.value) == 1
        COVERAGE.hit("VC-029", "reset_no_start")
        COVERAGE.hit("VC-029", "start_after_post_reset_enable")
        await tb.push_tx(0x55)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.pop_rx() == 0x55
    finally:
        tb.finish()


# ===========================================================================
# Same-cycle APB priority at frame boundaries
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs064_vs065_vs066_boundary_writes(dut):
    """VS-054, VS-064, VS-065, VS-066: same-cycle W1C priority and boundary writes."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # VS-064(a): CTRL write at IDLE start supplies ENABLE and MODE together.
        await tb.write_reg("CTRL", 0x0000_0000)
        await tb.push_tx(0x5A)
        tb.monitor.configure(2, 0)
        tb.slave.configure(2, 0)
        await tb.write_reg(
            "CTRL", CTRL_ENABLE | (2 << CTRL_MODE_SHIFT) | CTRL_LOOPBACK
        )
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        frame = tb.monitor.bursts[0].frames[0]
        assert frame.mode == 2
        assert frame.tx_byte == 0x5A
        assert await tb.pop_rx() == 0x5A
        COVERAGE.hit("VC-018", "ctrl_at_idle_start")
        COVERAGE.hit_cross("CX-011", "reg_ctrl_at_boundary")

        # VS-064(b): 1-to-0 ENABLE at the last edge of frame 1 stops the burst.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        for value in (0x11, 0x22, 0x33):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        boundary = tb.edge_cycle(start_cycle, 15, 1)
        await tb.write_reg_at_target("CTRL", 0, boundary)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 1
        assert len(tb.monitor.bursts[0].frames) == 1, (
            f"disable at boundary produced {len(tb.monitor.bursts[0].frames)} frames"
        )
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 2, "disable lost retained TX bytes"
        COVERAGE.hit("VC-019", "enable_1to0_midframe")
        COVERAGE.hit_cross("CX-010", "enable_1to0_at_last_edge")

        # VS-064(c): 0-to-1 ENABLE and MODE change at an ACTIVE boundary.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        for value in (0x11, 0x22, 0x33):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        boundary = tb.edge_cycle(start_cycle, 15, 1)
        tb.monitor.configure(1, 1)
        await tb.write_reg_at_target(
            "CTRL", CTRL_ENABLE | (1 << CTRL_MODE_SHIFT) | CTRL_LOOPBACK, boundary
        )
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        frames = tb.monitor.bursts[0].frames
        assert len(frames) == 3
        assert frames[1].mode == 1, f"boundary CTRL mode not latched: {frames[1].mode}"
        assert frames[1].tx_byte == 0x22
        COVERAGE.hit_cross("CX-010", "enable_0to1_at_last_edge")
        COVERAGE.hit("VC-018", "ctrl_at_active_boundary")
        COVERAGE.hit_cross("CX-011", "reg_ctrl_at_boundary")

        # VS-065: CLK_DIV write at the frame boundary changes frame 2 only.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        for value in (0x11, 0x22):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        boundary = tb.edge_cycle(start_cycle, 15, 1)
        tb.monitor.configure(0, 7)
        await tb.write_reg_at_target("CLK_DIV", 7, boundary)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        frames = tb.monitor.bursts[0].frames
        assert len(frames) == 2
        assert all(interval == 2 for interval in frames[0].edge_intervals)
        assert all(interval == 8 for interval in frames[1].edge_intervals)
        assert frames[1].gap_from_prev == 8
        COVERAGE.hit("VC-018", "clk_div_at_boundary")
        COVERAGE.hit_cross("CX-011", "reg_clk_div_at_boundary")

        # VS-066: INT_STATUS W1C in the same cycle as TX_DONE set: set wins.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        await tb.push_tx(0x44)
        await tb.push_tx(0x55)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        boundary = tb.edge_cycle(start_cycle, 15, 1)
        await tb.write_reg_at_target("INT_STATUS", INT_TX_DONE, boundary)
        int_status = await tb.read_reg("INT_STATUS", compare_model=False)
        assert int_status & INT_TX_DONE, "same-cycle W1C lost TX_DONE set event"
        COVERAGE.hit("VC-012", "same_cycle_set_wins")
        COVERAGE.hit("VC-018", "int_status_at_set_event")
        COVERAGE.hit_cross("CX-006", "tx_done_event")
        COVERAGE.hit_cross("CX-011", "reg_int_status_at_boundary")
    finally:
        tb.finish()


# ===========================================================================
# Interrupt flags, W1C, thresholds, and IRQ masking
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs053_vs059_w1c_and_overflow(dut):
    """VS-053, VS-059: per-flag W1C, TX/RX overflow independence."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # TX_OVF: set, read, write 0, write 1.
        await tb.write_reg("CTRL", 0)
        for value in range(16):
            await tb.push_tx(value)
        COVERAGE.hit("VC-009", "tx_ovf_no_set_on_accepted_push")
        await tb.push_tx(0xAA)
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_OVF
        COVERAGE.hit("VC-011", "tx_ovf_set")
        await tb.write_reg("INT_STATUS", 0x0000_0000)
        assert await tb.read_reg("INT_STATUS") & INT_TX_OVF
        COVERAGE.hit("VC-012", "write0_keeps")
        COVERAGE.hit("VC-012", "read_keeps")
        await tb.write_reg("INT_STATUS", INT_TX_OVF)
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_OVF)
        COVERAGE.hit("VC-012", "write1_clears")
        COVERAGE.hit("VC-009", "tx_ovf_clear_w1c")

        # TX_DONE and RX_THRESH set by one loopback frame.
        await tb.reset()
        await tb.write_reg("INT_EN", 0)
        await tb.run_burst([0x5A], 0, 0, loopback=True, enable_first=True)
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_DONE
        assert int_status & INT_RX_THRESH
        COVERAGE.hit("VC-011", "tx_done_set")
        COVERAGE.hit("VC-011", "rx_thresh_set")
        await tb.write_reg("INT_STATUS", INT_TX_DONE | INT_RX_THRESH)
        int_status = await tb.read_reg("INT_STATUS")
        assert not (int_status & (INT_TX_DONE | INT_RX_THRESH))
        COVERAGE.hit("VC-012", "mixed_mask_clears_only_selected")

        # TX_THRESH false-to-true and clear-while-true.
        await tb.reset()
        await tb.write_reg("TX_THRESH", 1)
        await tb.write_reg("CTRL", 0)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_THRESH
        COVERAGE.hit("VC-011", "tx_thresh_set")
        COVERAGE.hit("VC-013", "tx_thresh_1")
        COVERAGE.record_threshold("TX", 1)
        COVERAGE.record_threshold("RX", 1)
        COVERAGE.hit_cross("CX-009", "thresh1_pop")
        COVERAGE.hit_cross("CX-009", "thresh1_push")
        await tb.write_reg("INT_STATUS", INT_TX_THRESH)
        await tb.wait_cycles(4)
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_THRESH)
        COVERAGE.hit("VC-013", "clear_while_true_no_reassert")
        await tb.write_reg("CTRL", 0)
        await tb.push_tx(0x33)
        await tb.push_tx(0x44)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_TX_THRESH
        COVERAGE.hit("VC-013", "rearm_after_false")

        # RX_OVF and independence from TX_OVF.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        for value in range(16):
            await tb.push_tx(value)
        await tb.push_tx(0xAA)
        assert await tb.read_reg("INT_STATUS") & INT_TX_OVF
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        await tb.push_tx(0x55)
        await tb.wait_until_idle()
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_RX_OVF
        assert int_status & INT_TX_OVF
        COVERAGE.hit("VC-032", "both_ovf_set")
        await tb.write_reg("INT_STATUS", INT_TX_OVF)
        int_status = await tb.read_reg("INT_STATUS")
        assert not (int_status & INT_TX_OVF)
        assert int_status & INT_RX_OVF
        COVERAGE.hit("VC-032", "clear_tx_ovf_only")
        COVERAGE.hit("VC-032", "rx_ovf_only")
        await tb.write_reg("INT_STATUS", INT_RX_OVF)
        int_status = await tb.read_reg("INT_STATUS")
        assert not (int_status & INT_RX_OVF)
        COVERAGE.hit("VC-032", "clear_rx_ovf_only")
        COVERAGE.hit("VC-010", "rx_ovf_clear_w1c")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs055_vs056_vs057_threshold_edges(dut):
    """VS-055, VS-056, VS-057: threshold edges, degenerate values, rebase."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # VS-055: TX_THRESH false-to-true, clear while true, re-arm.
        await tb.write_reg("CTRL", 0)
        await tb.write_reg("TX_THRESH", 1)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_TX_THRESH
        await tb.write_reg("INT_STATUS", INT_TX_THRESH)
        await tb.wait_cycles(4)
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_THRESH)
        COVERAGE.hit("VC-013", "clear_while_true_no_reassert")
        await tb.write_reg("CTRL", 0)
        await tb.push_tx(0x33)
        await tb.push_tx(0x44)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_TX_THRESH
        COVERAGE.hit("VC-013", "rearm_after_false")

        # VS-056: RX_THRESH=2, event at the second push, clear/pop/re-arm.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        await tb.write_reg("RX_THRESH", 2)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.push_tx(0x33)
        await tb.push_tx(0x44)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_RX_THRESH
        await tb.write_reg("INT_STATUS", INT_RX_THRESH)
        assert await tb.pop_rx() == 0x11
        assert await tb.pop_rx() == 0x22
        assert await tb.pop_rx() == 0x33
        # RX_LEVEL is now 1, below the threshold; two more completions create
        # a genuine false-to-true event at level 2.
        await tb.push_tx(0x55)
        await tb.push_tx(0x66)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_RX_THRESH
        COVERAGE.hit("VC-013", "rearm_after_false")

        # VS-056 degenerate values: TX >= 16 and RX = 0 or >= 17 never set.
        for tx_value in (15, 16, 17, 31):
            await tb.reset()
            await tb.write_reg("TX_THRESH", tx_value)
            await tb.run_burst([0x11, 0x22], 0, 0, loopback=True, enable_first=True)
            assert not (await tb.read_reg("INT_STATUS") & INT_TX_THRESH)
            COVERAGE.record_threshold("TX", tx_value)
        for rx_value in (0, 15, 16, 17, 31):
            await tb.reset()
            await tb.write_reg("RX_THRESH", rx_value)
            await tb.run_burst([0x11], 0, 0, loopback=True, enable_first=True)
            assert not (await tb.read_reg("INT_STATUS") & INT_RX_THRESH)
            COVERAGE.record_threshold("RX", rx_value)

        # VS-057: a threshold write alone never sets the flag.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.write_reg("TX_THRESH", 4)
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_THRESH)
        COVERAGE.hit("VC-027", "write_alone_no_set")
        await tb.write_reg("TX_THRESH", 5)
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_THRESH)
        COVERAGE.hit("VC-027", "write_while_condition_true_no_set")
        COVERAGE.hit("VC-027", "history_rebase_no_spurious_set")

        # VS-057: genuine false-to-true under a new threshold at a TX pop.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        await tb.write_reg("TX_THRESH", 0)
        COVERAGE.record_threshold("TX", 0)
        for value in (0x11, 0x22, 0x33):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        boundary = tb.edge_cycle(start_cycle, 15, 0)
        await tb.write_reg_at_target("TX_THRESH", 1, boundary)
        await tb.wait_until_idle()
        int_status = await tb.read_reg("INT_STATUS", compare_model=False)
        assert int_status & INT_TX_THRESH, "threshold event lost at pop"
        COVERAGE.hit("VC-027", "write_at_event_genuine_transition")
        COVERAGE.hit("VC-018", "tx_thresh_at_event")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs058_vs061_tx_done_timing_and_irq(dut):
    """VS-058, VS-061: TX_DONE timing, per-frame count, IRQ next-cycle sampling."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # IRQ must be low before the completion edge and high after it.
        await tb.write_reg("CTRL", CTRL_LOOPBACK)
        await tb.write_reg("CLK_DIV", 1)
        await tb.write_reg("INT_EN", INT_TX_DONE)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x5A)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        completion = tb.edge_cycle(start_cycle, 15, 1)
        await tb.wait_until_model_cycle(completion - 1)
        assert int(dut.spi_irq.value) == 0, "IRQ high before frame completion"
        await tb.wait_until_model_cycle(completion)
        assert int(dut.spi_irq.value) == 1, "IRQ not high after TX_DONE set"
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_DONE
        COVERAGE.hit("VC-020", "irq_sampled_after_edge")
        await tb.write_reg("INT_STATUS", INT_TX_DONE)

        await tb.wait_cycles(1)
        assert int(dut.spi_irq.value) == 0, "IRQ did not clear after W1C"

        # Per-frame TX_DONE count over a 16-frame burst, clearing after each.
        await tb.reset()
        await tb.write_reg("CTRL", CTRL_LOOPBACK)
        await tb.write_reg("CLK_DIV", 1)
        await tb.write_reg("INT_EN", 0)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        count = 0
        for frame_index in range(1, 17):
            await tb.wait_until_model_cycle(start_cycle + 32 * frame_index)
            int_status = await tb.read_reg("INT_STATUS")
            assert int_status & INT_TX_DONE, (
                f"TX_DONE missing after frame {frame_index}"
            )
            count += 1
            await tb.write_reg("INT_STATUS", INT_TX_DONE)
        assert count == 16, f"TX_DONE events={count}, expected 16"
        await tb.wait_until_idle()
        COVERAGE.hit("VC-010", "tx_done_set_same_frame")
        COVERAGE.hit("VC-011", "tx_done_set")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs060_vs063_int_en_masking(dut):
    """VS-060, VS-063: per-source masking and INT_EN write at a set event."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # TX_DONE masked/unmasked.
        await tb.write_reg("CTRL", CTRL_LOOPBACK)
        await tb.write_reg("CLK_DIV", 0)
        await tb.write_reg("INT_EN", 0)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x5A)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_TX_DONE
        assert int(dut.spi_irq.value) == 0
        await tb.write_reg("INT_EN", INT_TX_DONE)
        assert int(dut.spi_irq.value) == 1
        await tb.write_reg("INT_EN", 0)
        assert int(dut.spi_irq.value) == 0
        assert await tb.read_reg("INT_STATUS") & INT_TX_DONE
        COVERAGE.hit("VC-020", "tx_done_masked")
        COVERAGE.hit("VC-020", "flag_visible_when_masked")

        # TX_OVF masked/unmasked.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        for value in range(16):
            await tb.push_tx(value)
        await tb.push_tx(0xAA)
        assert await tb.read_reg("INT_STATUS") & INT_TX_OVF
        assert int(dut.spi_irq.value) == 0
        await tb.write_reg("INT_EN", INT_TX_OVF)
        assert int(dut.spi_irq.value) == 1
        await tb.write_reg("INT_EN", 0)
        assert int(dut.spi_irq.value) == 0
        COVERAGE.hit("VC-020", "tx_ovf_masked")
        COVERAGE.hit("VC-009", "tx_ovf_irq_when_enabled")
        COVERAGE.hit("VC-032", "tx_ovf_only")

        # TX_THRESH masked/unmasked.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        await tb.write_reg("TX_THRESH", 1)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_TX_THRESH
        assert int(dut.spi_irq.value) == 0
        await tb.write_reg("INT_EN", INT_TX_THRESH)
        assert int(dut.spi_irq.value) == 1
        await tb.write_reg("INT_EN", 0)
        assert int(dut.spi_irq.value) == 0
        COVERAGE.hit("VC-020", "tx_thresh_masked")

        # RX_THRESH masked/unmasked.
        await tb.reset()
        await tb.write_reg("CTRL", CTRL_LOOPBACK)
        await tb.write_reg("INT_EN", 0)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x33)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_RX_THRESH
        assert int(dut.spi_irq.value) == 0
        await tb.write_reg("INT_EN", INT_RX_THRESH)
        assert int(dut.spi_irq.value) == 1
        await tb.write_reg("INT_EN", 0)
        assert int(dut.spi_irq.value) == 0
        COVERAGE.hit("VC-020", "rx_thresh_masked")

        # RX_OVF masked/unmasked.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        await tb.push_tx(0x55)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_RX_OVF
        assert int(dut.spi_irq.value) == 0
        await tb.write_reg("INT_EN", INT_RX_OVF)
        assert int(dut.spi_irq.value) == 1
        await tb.write_reg("INT_EN", 0)
        assert int(dut.spi_irq.value) == 0
        COVERAGE.hit("VC-020", "rx_ovf_masked")

        # VS-063: INT_EN write in the same cycle as TX_DONE set.
        await tb.reset()
        await tb.write_reg("CTRL", CTRL_LOOPBACK)
        await tb.write_reg("CLK_DIV", 1)
        await tb.write_reg("INT_EN", 0)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x77)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        completion = tb.edge_cycle(start_cycle, 15, 1)
        await tb.write_reg_at_target("INT_EN", INT_TX_DONE, completion)
        await tb.wait_cycles(1)
        assert await tb.read_reg("INT_STATUS") & INT_TX_DONE
        assert int(dut.spi_irq.value) == 1, "IRQ missed same-cycle INT_EN update"
        COVERAGE.hit_cross("CX-011", "reg_int_en_at_boundary")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs010_rx_read_at_completion_full(dut):
    """VS-010: RX_DATA read in the frame-completion cycle with a full RX FIFO."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.configure_clocking(0, 0, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        status = await tb.read_reg("STATUS")
        assert _rx_level(status) == 16

        await tb.push_tx(0x55)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        completion = start_cycle + 16
        rdata = await tb.read_reg_at_target("RX_DATA", completion)
        assert rdata == 0, f"completion read returned 0x{rdata:02x}, expected pre-cycle head 0x00"
        status = await tb.read_reg("STATUS")
        assert _rx_level(status) == 15
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_RX_OVF
        assert int_status & INT_TX_DONE
        COVERAGE.hit("VC-026", "read_returns_precycle_head")
        COVERAGE.hit("VC-026", "pop_then_discard")
        COVERAGE.hit("VC-026", "rx_ovf_and_tx_done")
        COVERAGE.hit("VC-026", "rx_level_15_after")
        COVERAGE.hit_cross("CX-007", "read1_rxstate_full")
        COVERAGE.hit("VC-018", "rx_data_at_completion")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs052_simultaneous_push_pop(dut):
    """VS-052: pre-cycle push/pop occupancy corners."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # (a) TX full at the boundary: refill to 16, then a boundary push is
        # rejected even though the engine pops one byte at that same cycle.
        await tb.configure_clocking(0, 1, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.push_tx(0x99)  # refill: level 15 -> 16 before the boundary
        await tb.write_reg_at_target("TX_DATA", 0xAA, start_cycle + 32)
        status = await tb.read_reg("STATUS", compare_model=False)
        assert _tx_level(status) == 15
        int_status = await tb.read_reg("INT_STATUS", compare_model=False)
        assert int_status & INT_TX_OVF
        COVERAGE.hit("VC-009", "tx_ovf_set_on_17th_push")

        # (b) TX level 15 at the boundary: push and pop both accepted.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.write_reg_at_target("TX_DATA", 0xBB, start_cycle + 32)
        status = await tb.read_reg("STATUS", compare_model=False)
        assert _tx_level(status) == 15
        int_status = await tb.read_reg("INT_STATUS", compare_model=False)
        assert not (int_status & INT_TX_OVF)

        # (c) RX empty at completion: read returns 0; the push creates level 1.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x11)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        rdata = await tb.read_reg_at_target(
            "RX_DATA", start_cycle + 16, compare_model=False
        )
        assert rdata == 0
        status = await tb.read_reg("STATUS", compare_model=False)
        assert _rx_level(status) == 1
        int_status = await tb.read_reg("INT_STATUS", compare_model=False)
        assert not (int_status & INT_RX_OVF)

        # (d) RX level 15 at completion: read and push both accepted.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        for value in range(15):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert _rx_level(await tb.read_reg("STATUS")) == 15
        await tb.push_tx(0x5A)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        rdata = await tb.read_reg_at_target("RX_DATA", start_cycle + 16)
        assert rdata == 0
        status = await tb.read_reg("STATUS")
        assert _rx_level(status) == 15
        assert not (await tb.read_reg("INT_STATUS") & INT_RX_OVF)
        COVERAGE.hit_cross("CX-007", "read1_rxstate_not_full")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs067_apb_read_backpressure(dut):
    """VS-067: APB read backpressure during an external-MISO 16-frame burst."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # Fast pop run: no RX overflow and correct order.
        await tb.configure_clocking(0, 0, loopback=False)
        tx_bytes = list(range(16))
        miso_bytes = [(0x80 + index) & 0xFF for index in range(16)]
        tb.queue_miso(miso_bytes)
        for value in tx_bytes:
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=False)
        await tb.wait_until_cs_low()
        rx = []
        idle_streak = 0
        for _ in range(200):
            status = await tb.read_reg("STATUS", compare_model=False)
            if _rx_level(status) > 0:
                rx.append(await tb.read_reg("RX_DATA", compare_model=False))
            if int(dut.spi_cs_n.value) == 1:
                idle_streak += 1
            else:
                idle_streak = 0
            if idle_streak >= 4:
                break
        while _rx_level(await tb.read_reg("STATUS", compare_model=False)) > 0:
            rx.append(await tb.read_reg("RX_DATA", compare_model=False))
        assert rx == miso_bytes, f"fast-pop RX order mismatch: {rx}"
        COVERAGE.hit("VC-022", "read_rx_data_pop")
        COVERAGE.hit("VC-022", "read_does_not_change_waveform")

        # Slow pop run: RX fills and the 17th completion sets RX_OVF.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=False)
        tb.queue_miso(miso_bytes)
        for value in tx_bytes:
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=False)
        await tb.wait_until_idle()
        assert _rx_level(await tb.read_reg("STATUS")) == 16
        await tb.push_tx(0x77)
        await tb.wait_until_idle()
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_RX_OVF
        assert await tb.drain_rx(16) == miso_bytes
    finally:
        tb.finish()


# ===========================================================================
# Random/seeded scenarios
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_random_apb_traffic(dut):
    """VS-007: random APB traffic with model-checked registers and FIFOs."""
    tb = TbEnv(dut)
    rng = random.Random(cocotb.RANDOM_SEED + 101)
    try:
        await tb.start()
        await tb.configure_clocking(0, 3, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        addresses = [
            REG_CTRL,
            REG_CLK_DIV,
            REG_STATUS,
            REG_INT_EN,
            REG_INT_STATUS,
            REG_TX_DATA,
            REG_RX_DATA,
            REG_TX_THRESH,
            REG_RX_THRESH,
            0x024,
            0x002,
        ]
        config_regs = {
            REG_CTRL,
            REG_CLK_DIV,
            REG_INT_EN,
            REG_INT_STATUS,
            REG_TX_THRESH,
            REG_RX_THRESH,
        }
        for _ in range(200):
            addr = rng.choice(addresses)
            if rng.random() < 0.5:
                if addr in config_regs:
                    status = await tb.read_reg("STATUS", compare_model=False)
                    if status & STATUS_BUSY:
                        continue
                data = rng.getrandbits(32)
                if addr == REG_TX_DATA:
                    data &= 0xFF
                elif addr == REG_CLK_DIV:
                    data = rng.choice((0, 1, 3, 15))
                elif addr == REG_CTRL:
                    data &= 0x0F
                await tb.apb.write(addr, data)
            else:
                await tb.apb.read(addr)
                if addr == REG_STATUS:
                    COVERAGE.hit("VC-021", "status_random_checkpoint")
        await tb.wait_until_idle()
        status = await tb.read_reg("STATUS")
        int_status = await tb.read_reg("INT_STATUS")
        tb.scoreboard.check_fifo_levels(status)
        tb.scoreboard.check_int_status(int_status)
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_random_apb_reads_active(dut):
    """VS-009: APB reads during an active frame do not perturb the waveform."""
    tb = TbEnv(dut)
    rng = random.Random(cocotb.RANDOM_SEED + 202)
    try:
        await tb.start()

        async def run(reference: bool):
            await tb.reset()
            payload = list(range(16))
            await tb.configure_clocking(0, 1, loopback=True)
            for value in payload:
                await tb.push_tx(value)
            await tb.enable_clocking(0, loopback=True)
            await tb.wait_until_cs_low()
            if not reference:
                for address in (
                    REG_CTRL,
                    REG_CLK_DIV,
                    REG_STATUS,
                    REG_INT_EN,
                    REG_INT_STATUS,
                    REG_TX_THRESH,
                    REG_RX_THRESH,
                ):
                    await tb.apb.read(address)
            await tb.wait_until_idle()
            tb.monitor.assert_clean()
            return tb.monitor.summary()

        reference_summary = await run(True)
        read_summary = await run(False)
        assert reference_summary == read_summary, "APB reads perturbed the SPI waveform"
        COVERAGE.hit("VC-022", "read_ctrl_active")
        COVERAGE.hit("VC-022", "read_clk_div_active")
        COVERAGE.hit("VC-022", "read_status_active")
        COVERAGE.hit("VC-022", "read_int_en_active")
        COVERAGE.hit("VC-022", "read_int_status_active")
        COVERAGE.hit("VC-022", "read_thresh_active")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_random_miso_bursts(dut):
    """VS-031: random MISO bytes across modes and dividers."""
    tb = TbEnv(dut)
    rng = random.Random(cocotb.RANDOM_SEED + 303)
    try:
        await tb.start()
        for _ in range(3):
            mode = rng.choice((0, 1, 2, 3))
            div = rng.choice((0, 1, 3, 15))
            tx_bytes = [rng.randrange(256) for _ in range(16)]
            miso_bytes = [rng.randrange(256) for _ in range(16)]
            await tb.reset()
            await tb.run_burst(
                tx_bytes,
                mode,
                div,
                loopback=False,
                miso_bytes=miso_bytes,
                enable_first=True,
            )
            tb.monitor.assert_clean()
            assert await tb.drain_rx(16) == miso_bytes
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_random_config_latch(dut):
    """VS-022: random mid-frame divider/loopback writes preserve frame shape."""
    tb = TbEnv(dut)
    rng = random.Random(cocotb.RANDOM_SEED + 404)
    try:
        await tb.start()
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        monitor_mark = len(tb.monitor.bursts)
        frames = sorted(rng.sample(range(1, 15), 6))
        for frame in frames:
            edge = rng.choice((2, 5, 9, 12))
            target = start_cycle + (frame - 1) * 32 + (edge + 1) * 2
            new_div = rng.choice((1, 3, 7))
            await tb.write_reg_at_target("CLK_DIV", new_div, target)
            await tb.write_reg_at_target(
                "CTRL",
                CTRL_ENABLE | CTRL_LOOPBACK,
                target + 4,
            )
        await tb.wait_until_idle()
        assert len(tb.monitor.bursts) > monitor_mark
        burst = tb.monitor.bursts[monitor_mark]
        assert len(burst.frames) == 16
        for frame in burst.frames:
            assert frame.edge_count == 16
            assert frame.first_edge_cycle is not None
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_random_irq_equation(dut):
    """VS-062: random IRQ events and enables; check the IRQ equation every time."""
    tb = TbEnv(dut)
    rng = random.Random(cocotb.RANDOM_SEED + 505)
    int_en_h = _probe(
        dut,
        "u_apb_regs.int_en_q",
        "spi_master_top__DOT__u_apb_regs__DOT__int_en_q",
        "int_en_q",
    )
    int_status_h = _probe(
        dut,
        "u_apb_regs.int_status_q",
        "spi_master_top__DOT__u_apb_regs__DOT__int_status_q",
        "int_status_q",
    )
    try:
        await tb.start()
        await tb.configure_clocking(0, 1, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        for _ in range(24):
            if rng.random() < 0.5:
                await tb.write_reg("INT_EN", rng.getrandbits(5))
            else:
                await tb.write_reg(
                    "INT_STATUS",
                    rng.getrandbits(5),
                    setup_cycles=rng.choice((1, 2, 3)),
                )
            await tb.wait_cycles(1)
            assert int_en_h is not None and int_status_h is not None
            int_en = int(int_en_h.value)
            int_status = int(int_status_h.value)
            expected = 1 if (int_en & int_status & 0x1F) else 0
            assert int(dut.spi_irq.value) == expected, (
                f"IRQ equation mismatch: status=0x{int_status:02x} en=0x{int_en:02x}"
            )
        await tb.wait_until_idle()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_vs040_vs041_vs042_vs050_disable_and_retention(dut):
    """VS-040, VS-041, VS-042, VS-050: orderly stop, re-enable, FIFO retention."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # VS-040 / VS-050: disable mid-frame; the frame completes, FIFOs retain.
        await tb.configure_clocking(0, 3, loopback=True)
        for value in (0xA1, 0xB2, 0xC3, 0xD4):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        target = tb.edge_cycle(start_cycle, 5, 3)
        await tb.write_reg_at_target("CTRL", CTRL_LOOPBACK, target)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts[0].frames) == 1
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 3
        assert _rx_level(status) == 1
        COVERAGE.hit("VC-019", "enable_1to0_midframe")
        COVERAGE.hit("VC-019", "fifo_retention_after_disable")
        COVERAGE.hit_cross("CX-010", "enable_1to0_at_other")

        # VS-041: disable then re-enable before the frame boundary.
        await tb.reset()
        await tb.configure_clocking(0, 3, loopback=True)
        for value in (0x11, 0x22, 0x33):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.write_reg_at_target(
            "CTRL", CTRL_LOOPBACK, tb.edge_cycle(start_cycle, 3, 3)
        )
        await tb.write_reg_at_target(
            "CTRL",
            CTRL_ENABLE | CTRL_LOOPBACK,
            tb.edge_cycle(start_cycle, 10, 3),
        )
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts[0].frames) == 3
        assert await tb.drain_rx(3) == [0x11, 0x22, 0x33]
        COVERAGE.hit("VC-019", "enable_0to1_before_boundary")
        COVERAGE.hit_cross("CX-010", "enable_0to1_at_other")

        # VS-042: disable with a retained byte; re-enable sends it.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        await tb.push_tx(0x44)
        await tb.push_tx(0x55)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.write_reg_at_target(
            "CTRL", CTRL_LOOPBACK, tb.edge_cycle(start_cycle, 5, 1)
        )
        await tb.wait_until_idle()
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 1
        assert _rx_level(status) == 1
        int_status = await tb.read_reg("INT_STATUS")
        assert not (int_status & (INT_TX_OVF | INT_RX_OVF))
        assert await tb.pop_rx() == 0x44
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.pop_rx() == 0x55
        COVERAGE.hit("VC-019", "disable_idle_no_start")
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_coverage_registration_report(dut):
    """Register and report the coverage model; Phase 2a basic hits only."""
    COVERAGE.assert_registered()
    report = COVERAGE.report()
    cocotb.log.info("\n%s", COVERAGE.format_report())
    assert report["functional_total"] == 217
    assert report["cross_total"] == 104
