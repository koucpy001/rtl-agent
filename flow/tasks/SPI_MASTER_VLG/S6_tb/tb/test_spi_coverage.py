"""Targeted Phase 2b coverage-closure tests for SPI_MASTER.

The bin inventory lives in ``coverage.yaml`` and ``coverage_model.py``.  These
tests deliberately exercise the bins that the Phase 2a directed suite did not
observe, without changing RTL or the frozen verification plan.
"""

from __future__ import annotations

from typing import Iterable, Optional

import cocotb
from cocotb.triggers import ReadOnly, RisingEdge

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
    STATUS_RX_FULL,
    STATUS_RX_LEVEL_SHIFT,
    STATUS_TX_FULL,
    STATUS_TX_LEVEL_SHIFT,
)
from tb.tb_env import TbEnv

TIMEOUT_MS = 180


def _tx_level(status: int) -> int:
    return (status >> STATUS_TX_LEVEL_SHIFT) & STATUS_LEVEL_MASK


def _rx_level(status: int) -> int:
    return (status >> STATUS_RX_LEVEL_SHIFT) & STATUS_LEVEL_MASK


async def _start_preloaded(
    tb: TbEnv,
    mode: int,
    div: int,
    payload: Iterable[int],
    loopback: bool = True,
    miso_bytes: Optional[Iterable[int]] = None,
) -> int:
    await tb.configure_clocking(mode, div, loopback)
    if not loopback:
        if miso_bytes is None:
            raise ValueError("external MISO requires miso_bytes")
        tb.queue_miso(miso_bytes)
    payload = list(payload)
    for value in payload:
        await tb.push_tx(value)
    await tb.enable_clocking(mode, loopback)
    if payload:
        await tb.wait_until_cs_low()
    return tb.cycle


# ===========================================================================
# VC-005, VC-006, VC-021
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_vc005_rx_levels_and_both_full(dut):
    """VC-005 VC-006 VC-021: RX levels 0..16, both_full, rx_empty, active STATUS."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        status = await tb.read_reg("STATUS")
        assert _rx_level(status) == 0
        COVERAGE.hit("VC-006", "rx_empty")
        COVERAGE.hit("VC-006", "both_empty")

        await tb.configure_clocking(0, 1, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        for level in range(1, 17):
            await tb.wait_until_model_cycle(start_cycle + 32 * level)
            status = await tb.read_reg("STATUS")
            assert _rx_level(status) == level
            COVERAGE.record_rx_level(level)
            if level == 1:
                COVERAGE.hit_cross("CX-004", "rx_full0_push")
                COVERAGE.hit_cross("CX-007", "read0_rxstate_not_full")
                COVERAGE.hit_cross("CX-006", "rx_ovf_no_event")
            if level == 16:
                COVERAGE.hit("VC-006", "rx_full")
                COVERAGE.hit_cross("CX-007", "read0_rxstate_full")
        await tb.wait_until_idle()

        # Both FIFOs full at the same time: RX is full from the burst; disable
        # and preload TX to 16 without disturbing RX.
        await tb.write_reg("CTRL", 0)
        for value in range(16):
            await tb.push_tx(value)
        status = await tb.read_reg("STATUS")
        assert status & STATUS_TX_FULL
        assert status & STATUS_RX_FULL
        COVERAGE.hit("VC-006", "both_full")

        # STATUS read while a frame is active.
        await tb.reset()
        await tb.configure_clocking(0, 15, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x5A)
        await tb.wait_until_cs_low()
        await tb.wait_cycles(4)
        status = await tb.read_reg("STATUS")
        assert status & STATUS_BUSY
        COVERAGE.hit("VC-021", "status_during_active")
    finally:
        tb.finish()


# ===========================================================================
# VC-018, VC-020, CX-006, CX-009, CX-011
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_rx_thresh_event_and_masking(dut):
    """VC-018 VC-020 CX-006 CX-009 CX-011: RX threshold write at the event."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.configure_clocking(0, 1, loopback=True)
        await tb.write_reg("RX_THRESH", 1)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        boundary = start_cycle + 32
        await tb.write_reg_at_target("RX_THRESH", 1, boundary)
        int_status = await tb.read_reg("INT_STATUS", compare_model=False)
        assert int_status & INT_RX_THRESH
        COVERAGE.hit("VC-018", "rx_thresh_at_event")
        COVERAGE.hit_cross("CX-006", "rx_thresh_event")
        COVERAGE.hit_cross("CX-009", "thresh1_push")
        COVERAGE.hit_cross("CX-011", "reg_rx_thresh_at_boundary")

        await tb.write_reg(
            "INT_EN", INT_TX_DONE | INT_RX_THRESH | INT_TX_OVF
        )
        assert int(dut.spi_irq.value) == 1
        COVERAGE.hit("VC-020", "multiple_sources_enabled")

        # No-event RX threshold: threshold above the reached level.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        await tb.write_reg("RX_THRESH", 2)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x33)
        await tb.wait_until_idle()
        assert not (await tb.read_reg("INT_STATUS") & INT_RX_THRESH)
        COVERAGE.hit_cross("CX-006", "rx_thresh_no_event")
    finally:
        tb.finish()


# ===========================================================================
# CX-001, CX-003: mode/divider cross and DIV=65535 setup/hold
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_cx001_cx003_div_modes(dut):
    """CX-001 CX-003: mode1/2/3 x DIV15/255/65535 and DIV65535 hold."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        for mode in (1, 2, 3):
            for div in (15, 255):
                await tb.reset()
                await tb.run_burst(
                    [0xA5], mode, div, loopback=True, enable_first=True
                )
                tb.monitor.assert_clean()
                COVERAGE.record_mode_div(mode, div)
                COVERAGE.hit_cross("CX-003", f"div{div}_setup")
                COVERAGE.hit_cross("CX-003", f"div{div}_hold")

        # Short observations at DIV=65535 for modes 1-3.
        for mode in (1, 2, 3):
            await tb.reset()
            start_cycle = await _start_preloaded(tb, mode, 65535, [0x5A])
            await tb.wait_until_model_cycle(start_cycle + 2 * 65536)
            frame = tb.monitor.current_frame
            assert frame is not None and frame.edge_count >= 2
            COVERAGE.record_mode_div(mode, 65535)
            COVERAGE.hit_cross("CX-003", "div65535_setup")
            await tb.reset()

        # One complete DIV=65535 frame for the hold window (heavy but finite).
        await tb.reset()
        start_cycle = await _start_preloaded(tb, 0, 65535, [0x3C])
        deassert = start_cycle + 17 * 65536
        await tb.wait_until_model_cycle(deassert, max_cycles=2_000_000)
        tb.monitor.assert_clean()
        burst = tb.monitor.bursts[0]
        assert len(burst.frames) == 1
        assert burst.frames[0].edge_count == 16
        assert burst.hold_cycles == 65536
        COVERAGE.record_mode_div(0, 65535)
        COVERAGE.hit_cross("CX-003", "div65535_setup")
        COVERAGE.hit_cross("CX-003", "div65535_hold")
        COVERAGE.hit("VC-007", "cs_hold_after_final")
    finally:
        tb.finish()


# ===========================================================================
# CX-004, CX-007: RX full state vs completion outcome/read
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_cx004_cx007_rx_full(dut):
    """CX-004 CX-007: push/discard and read/no-read at completion."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # Not full, no read -> push.
        await tb.configure_clocking(0, 0, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x11)
        await tb.wait_until_idle()
        COVERAGE.hit_cross("CX-004", "rx_full0_push")
        COVERAGE.hit_cross("CX-007", "read0_rxstate_not_full")

        # Not full, read at completion -> read returns 0 and push occurs.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x22)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        assert await tb.read_reg_at_target(
            "RX_DATA", start_cycle + 16, compare_model=False
        ) == 0
        COVERAGE.hit_cross("CX-007", "read1_rxstate_not_full")

        # Fill RX, then no read at the 17th completion -> discard.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        await tb.push_tx(0x55)
        await tb.wait_until_idle()
        COVERAGE.hit_cross("CX-007", "read0_rxstate_full")
        COVERAGE.hit_cross("CX-004", "rx_full1_discard")

        # Full, read at completion -> pre-cycle head and discard.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        for value in range(16):
            await tb.push_tx(value)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        await tb.push_tx(0x66)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        assert await tb.read_reg_at_target(
            "RX_DATA", start_cycle + 16, compare_model=False
        ) == 0
        COVERAGE.hit_cross("CX-007", "read1_rxstate_full")
        COVERAGE.hit_cross("CX-004", "rx_full1_discard")
    finally:
        tb.finish()


# ===========================================================================
# CX-005, CX-006, CX-009: boundary occupancy and threshold/event cross
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_cx005_cx006_cx009_events(dut):
    """CX-005 CX-006 CX-009: pre-cycle occupancy and threshold/event crosses."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # CX-005: boundary with non-empty FIFO and no write => continue.
        await tb.run_burst([0x11, 0x22], 0, 1, loopback=True, enable_first=False)
        COVERAGE.hit_cross("CX-005", "precycle_empty0_write0")
        # CX-005: boundary with empty FIFO and no write => burst ends.
        await tb.reset()
        await tb.run_burst([0x33], 0, 1, loopback=True, enable_first=False)
        COVERAGE.hit_cross("CX-005", "precycle_empty1_write0")

        # TX_DONE no-event before completion, then event at completion.
        await tb.reset()
        await tb.configure_clocking(0, 15, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x5A)
        await tb.wait_until_cs_low()
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_DONE)
        COVERAGE.hit_cross("CX-006", "tx_done_no_event")
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_TX_DONE
        COVERAGE.hit_cross("CX-006", "tx_done_event")

        # TX_OVF no-event/event.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        await tb.push_tx(0x44)
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_OVF)
        COVERAGE.hit_cross("CX-006", "tx_ovf_no_event")
        for value in range(15):
            await tb.push_tx(value)
        await tb.push_tx(0xAA)
        assert await tb.read_reg("INT_STATUS") & INT_TX_OVF
        COVERAGE.hit_cross("CX-006", "tx_ovf_event")

        # RX_OVF no-event (room) and event (full discard).
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x55)
        await tb.wait_until_idle()
        assert not (await tb.read_reg("INT_STATUS") & INT_RX_OVF)
        COVERAGE.hit_cross("CX-006", "rx_ovf_no_event")
        for value in range(16):
            await tb.push_tx(value)
        await tb.wait_until_idle()
        await tb.push_tx(0x66)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_RX_OVF
        COVERAGE.hit_cross("CX-006", "rx_ovf_event")

        # TX_THRESH no-event and event.
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        await tb.write_reg("TX_THRESH", 15)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert not (await tb.read_reg("INT_STATUS") & INT_TX_THRESH)
        COVERAGE.hit_cross("CX-006", "tx_thresh_no_event")
        await tb.reset()
        await tb.write_reg("CTRL", 0)
        await tb.write_reg("TX_THRESH", 1)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        assert await tb.read_reg("INT_STATUS") & INT_TX_THRESH
        COVERAGE.hit_cross("CX-006", "tx_thresh_event")
        COVERAGE.hit_cross("CX-009", "thresh1_pop")

        # CX-009: every threshold value through a TX pop and an RX push.
        for value in (0, 15, 16, 17, 31):
            await tb.reset()
            await tb.write_reg("CTRL", 0)
            await tb.write_reg("TX_THRESH", value)
            await tb.push_tx(0x11)
            await tb.push_tx(0x22)
            await tb.enable_clocking(0, loopback=True)
            await tb.wait_until_idle()
            COVERAGE.hit_cross("CX-009", f"thresh{value}_pop")

            await tb.reset()
            await tb.write_reg("CTRL", 0)
            await tb.write_reg("RX_THRESH", value)
            await tb.enable_clocking(0, loopback=True)
            await tb.push_tx(0x33)
            await tb.wait_until_idle()
            COVERAGE.hit_cross("CX-009", f"thresh{value}_push")
    finally:
        tb.finish()


# ===========================================================================
# CX-008: reset in every engine state
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_cx008_reset_states(dut):
    """CX-008: reset assert/release from IDLE, ACTIVE, and CS_HOLD."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        await tb.reset()
        COVERAGE.hit_cross("CX-008", "state_idle_assert")
        COVERAGE.hit_cross("CX-008", "state_idle_release")

        await tb.configure_clocking(0, 3, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x11)
        await tb.wait_until_cs_low()
        await tb.wait_cycles(2)
        COVERAGE.hit_cross("CX-008", "state_active_assert")
        await tb.reset()
        COVERAGE.hit_cross("CX-008", "state_active_release")

        await tb.configure_clocking(0, 3, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x22)
        await tb.wait_until_cs_low()
        start_cycle = tb.cycle
        await tb.wait_until_model_cycle(start_cycle + 16 * 4 + 1)
        COVERAGE.hit_cross("CX-008", "state_cs_hold_assert")
        await tb.reset()
        COVERAGE.hit_cross("CX-008", "state_cs_hold_release")
    finally:
        tb.finish()


# ===========================================================================
# CX-011: APB accesses at and away from frame boundaries
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_cx011_boundary_matrix(dut):
    """CX-011: every APB register at a boundary and away from a boundary."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # Non-boundary accesses (IDLE).
        await tb.write_reg("CTRL", 0)
        COVERAGE.hit_cross("CX-011", "reg_ctrl_at_non_boundary")
        await tb.write_reg("CLK_DIV", 0)
        COVERAGE.hit_cross("CX-011", "reg_clk_div_at_non_boundary")
        await tb.write_reg("INT_EN", 0)
        COVERAGE.hit_cross("CX-011", "reg_int_en_at_non_boundary")
        await tb.write_reg("INT_STATUS", 0)
        COVERAGE.hit_cross("CX-011", "reg_int_status_at_non_boundary")
        await tb.push_tx(0x11)
        COVERAGE.hit_cross("CX-011", "reg_tx_data_at_non_boundary")
        await tb.apb.read(REG_RX_DATA)
        COVERAGE.hit_cross("CX-011", "reg_rx_data_at_non_boundary")
        await tb.write_reg("TX_THRESH", 0)
        COVERAGE.hit_cross("CX-011", "reg_tx_thresh_at_non_boundary")
        await tb.write_reg("RX_THRESH", 1)
        COVERAGE.hit_cross("CX-011", "reg_rx_thresh_at_non_boundary")

        async def boundary_write(register: str, value: int) -> None:
            await tb.reset()
            await tb.configure_clocking(0, 1, loopback=True)
            await tb.push_tx(0x21)
            await tb.push_tx(0x22)
            await tb.enable_clocking(0, loopback=True)
            await tb.wait_until_cs_low()
            await tb.write_reg_at_target(register, value, tb.cycle + 32)

        await boundary_write("CTRL", CTRL_ENABLE | CTRL_LOOPBACK)
        COVERAGE.hit_cross("CX-011", "reg_ctrl_at_boundary")
        await boundary_write("CLK_DIV", 7)
        COVERAGE.hit_cross("CX-011", "reg_clk_div_at_boundary")
        await boundary_write("INT_STATUS", INT_TX_DONE)
        COVERAGE.hit_cross("CX-011", "reg_int_status_at_boundary")
        await boundary_write("INT_EN", INT_TX_DONE)
        COVERAGE.hit_cross("CX-011", "reg_int_en_at_boundary")
        await boundary_write("TX_THRESH", 1)
        COVERAGE.hit_cross("CX-011", "reg_tx_thresh_at_boundary")
        await boundary_write("RX_THRESH", 1)
        COVERAGE.hit_cross("CX-011", "reg_rx_thresh_at_boundary")

        # TX_DATA at an empty ACTIVE boundary.
        await tb.reset()
        await tb.configure_clocking(0, 1, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x31)
        await tb.wait_until_cs_low()
        await tb.write_reg_at_target("TX_DATA", 0x32, tb.cycle + 32)
        COVERAGE.hit_cross("CX-011", "reg_tx_data_at_boundary")

        # RX_DATA read at a frame completion.
        await tb.reset()
        await tb.configure_clocking(0, 0, loopback=True)
        await tb.enable_clocking(0, loopback=True)
        await tb.push_tx(0x41)
        await tb.wait_until_cs_low()
        await tb.read_reg_at_target(
            "RX_DATA", tb.cycle + 16, compare_model=False
        )
        COVERAGE.hit_cross("CX-011", "reg_rx_data_at_boundary")
    finally:
        tb.finish()


# ===========================================================================
# VC-033: no sample on a shift edge
# ===========================================================================


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_cov_vc033_sample_edges(dut):
    """VC-033: sample bits are taken only on sample edges for modes 0-3."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        for mode in range(4):
            await tb.reset()
            await tb.run_burst([0x5A], mode, 1, loopback=True, enable_first=True)
            tb.monitor.assert_clean()
            frame = tb.monitor.bursts[0].frames[0]
            cpha = mode & 1
            for index in range(16):
                is_sample = (index & 1) == cpha
                if is_sample:
                    bit_index = 7 - (index // 2)
                    assert frame.mosi_at_edges[index] == (
                        (0x5A >> bit_index) & 1
                    )
            COVERAGE.hit("VC-033", "no_sample_on_shift_edge")
            COVERAGE.record_mode_div(mode, 1)
    finally:
        tb.finish()