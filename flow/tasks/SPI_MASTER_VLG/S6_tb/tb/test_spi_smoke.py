"""Directed smoke tests for SPI_MASTER (S6 Phase 1).

The test docstrings carry the vplan VS-xxx IDs they implement.  Every test uses
``TbEnv`` so the S1 model is ticked exactly once per PCLK and pin-level checks
come from ``SpiMonitor`` rather than RTL internals.
"""

from __future__ import annotations

import random

import cocotb

from tb.scoreboard import (
    CTRL_ENABLE,
    CTRL_LOOPBACK,
    INT_RX_OVF,
    INT_TX_DONE,
    INT_TX_OVF,
    REG_CLK_DIV,
    REG_CTRL,
    REG_INT_EN,
    REG_INT_STATUS,
    REG_RX_DATA,
    REG_STATUS,
    REG_TX_DATA,
    REG_TX_THRESH,
    REG_RX_THRESH,
    STATUS_RX_FULL,
    STATUS_RX_LEVEL_SHIFT,
    STATUS_TX_EMPTY,
    STATUS_TX_FULL,
    STATUS_TX_LEVEL_SHIFT,
    STATUS_LEVEL_MASK,
)
from tb.spi_monitor import msb_first_bits
from tb.tb_env import TbEnv

TIMEOUT_MS = 20


def _tx_level(status: int) -> int:
    return (status >> STATUS_TX_LEVEL_SHIFT) & STATUS_LEVEL_MASK


def _rx_level(status: int) -> int:
    return (status >> STATUS_RX_LEVEL_SHIFT) & STATUS_LEVEL_MASK


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_reset_values_and_apb_registers(dut):
    """VS-001, VS-002, VS-003, VS-004, VS-005, VS-011: reset values and APB rules."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.check_reset_values()

        # RW write/read-back with field masking (VS-002).
        await tb.write_reg("CTRL", 0x0000_000F)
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

        # Invalid classes: reserved offsets, unaligned offsets, RO write, WO read.
        await tb.apb.write(0x024, 0xFFFF_FFFF)
        await tb.apb.write(0x100, 0xFFFF_FFFF)
        await tb.apb.write(0x002, 0xFFFF_FFFF)
        await tb.apb.write(REG_STATUS, 0xFFFF_FFFF)
        await tb.apb.write(REG_RX_DATA, 0xFFFF_FFFF)
        assert await tb.apb.read(0x024) == 0
        assert await tb.apb.read(0x100) == 0
        assert await tb.apb.read(0x002) == 0
        assert await tb.read_reg("TX_DATA") == 0
        assert await tb.read_reg("TX_DATA") == 0

        after = await tb.read_all_regs()
        assert before == after, f"invalid access changed state: {before} -> {after}"
        await tb.check_idle_model()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_loopback_single_frame_all_modes(dut):
    """VS-026, VS-027, VS-032: one loopback frame in each SPI mode, modes 0-3."""
    tb = TbEnv(dut)
    payloads = (0xA5, 0x3C, 0x81, 0x7E)
    try:
        await tb.start()
        for mode, payload in enumerate(payloads):
            await tb.reset()
            await tb.configure_clocking(mode, 1, loopback=True)
            await tb.push_tx(payload)
            tb.monitor.configure(mode, 1)
            await tb.enable_clocking(mode, loopback=True)
            await tb.wait_until_idle()

            tb.monitor.assert_clean()
            assert len(tb.monitor.bursts) == 1, f"mode {mode}: {len(tb.monitor.bursts)} bursts"
            burst = tb.monitor.bursts[0]
            assert len(burst.frames) == 1, f"mode {mode}: {len(burst.frames)} frames"
            frame = burst.frames[0]
            assert frame.edge_count == 16
            assert frame.sample_mosi_bits == msb_first_bits(payload), (
                f"mode {mode}: MOSI bits {frame.sample_mosi_bits} != "
                f"{msb_first_bits(payload)}"
            )
            assert frame.tx_byte == payload
            assert burst.cs_low_cycles == 17 * (1 + 1), (
                f"mode {mode}: CS low {burst.cs_low_cycles}, expected 34"
            )
            assert burst.hold_cycles == 2, f"mode {mode}: hold {burst.hold_cycles}, expected 2"

            rx = await tb.pop_rx()
            assert rx == payload, f"mode {mode}: loopback RX 0x{rx:02x} != 0x{payload:02x}"
            int_status = await tb.read_reg("INT_STATUS")
            assert int_status & INT_TX_DONE, f"mode {mode}: TX_DONE not set"
            await tb.check_idle_model()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_two_frame_cs_low_burst(dut):
    """VS-034, VS-035: two loopback frames keep CS low and complete normally."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.configure_clocking(0, 1, loopback=True)
        await tb.push_tx(0x11)
        await tb.push_tx(0x22)
        tb.monitor.configure(0, 1)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()

        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 1, f"{len(tb.monitor.bursts)} bursts, expected 1"
        burst = tb.monitor.bursts[0]
        assert len(burst.frames) == 2, f"{len(burst.frames)} frames, expected 2"
        assert burst.cs_low_cycles == 2 * 16 * 2 + 2, (
            f"CS low {burst.cs_low_cycles}, expected {2 * 16 * 2 + 2}"
        )
        assert burst.hold_cycles == 2
        assert burst.frames[1].gap_from_prev == 2, (
            f"inter-frame gap {burst.frames[1].gap_from_prev}, expected 2"
        )
        assert [f.tx_byte for f in burst.frames] == [0x11, 0x22]

        rx = await tb.drain_rx(2)
        assert rx == [0x11, 0x22], f"RX order {rx}"
        await tb.check_idle_model()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_fifo_levels_full_empty_and_overflow(dut):
    """VS-046, VS-048, VS-049: exact levels, full/empty flags, TX/RX overflow."""
    tb = TbEnv(dut)
    try:
        await tb.start()

        # TX levels 0..16 while disabled and no frames running.
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 0
        for value in range(16):
            await tb.push_tx(value)
            status = await tb.read_reg("STATUS")
            assert _tx_level(status) == value + 1, (
                f"TX level {_tx_level(status)} after {value + 1} pushes"
            )
            assert bool(status & STATUS_TX_EMPTY) == (value + 1 == 0)
            assert bool(status & STATUS_TX_FULL) == (value + 1 == 16)

        # A 17th push is rejected and sets TX_OVF (VS-046).
        await tb.push_tx(0xAA)
        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 16
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_OVF, "TX_OVF not set on 17th TX push"

        # Run 16 loopback frames without popping: RX fills to 16.
        tb.monitor.configure(0, 0)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 1
        burst = tb.monitor.bursts[0]
        assert len(burst.frames) == 16, f"{len(burst.frames)} frames, expected 16"
        assert burst.cs_low_cycles == 16 * 16 + 1

        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 0, f"TX level {_tx_level(status)} after burst"
        assert _rx_level(status) == 16, f"RX level {_rx_level(status)} after burst"
        assert status & STATUS_TX_EMPTY
        assert status & STATUS_RX_FULL
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_DONE
        assert not (int_status & INT_RX_OVF), "RX_OVF set before the 17th completion"

        # The 17th completion discards the byte and sets RX_OVF and TX_DONE.
        await tb.push_tx(0x55)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 2
        assert len(tb.monitor.bursts[1].frames) == 1
        status = await tb.read_reg("STATUS")
        assert _rx_level(status) == 16, f"RX level {_rx_level(status)} after overflow"
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_RX_OVF, "RX_OVF not set on 17th completion"
        assert int_status & INT_TX_DONE, "TX_DONE not set on overflow completion"

        # The first 16 bytes are intact; the discarded 0x55 never appears.
        rx = await tb.drain_rx(16)
        assert rx == list(range(16)), f"RX order after overflow: {rx}"
        await tb.check_idle_model()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_tx_done_interrupt(dut):
    """VS-058, VS-061: TX_DONE sets at frame completion, IRQ is level, W1C clears."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.write_reg("CTRL", CTRL_LOOPBACK)  # ENABLE=0, MODE=0, loopback
        await tb.write_reg("CLK_DIV", 0)
        await tb.write_reg("INT_EN", INT_TX_DONE)
        await tb.push_tx(0x5A)
        tb.monitor.configure(0, 0)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()

        tb.monitor.assert_clean()
        int_status = await tb.read_reg("INT_STATUS")
        assert int_status & INT_TX_DONE, "TX_DONE not set after frame completion"
        assert int(dut.spi_irq.value) == 1, "spi_irq should be high for enabled TX_DONE"

        # Reading INT_STATUS must not clear the flag.
        assert await tb.read_reg("INT_STATUS") & INT_TX_DONE

        # W1C clears TX_DONE; the masked threshold flags remain visible but IRQ low.
        await tb.write_reg("INT_STATUS", INT_TX_DONE)
        int_status = await tb.read_reg("INT_STATUS")
        assert not (int_status & INT_TX_DONE), "TX_DONE not cleared by W1C"
        assert int(dut.spi_irq.value) == 0, "spi_irq should be low after W1C"
        await tb.check_idle_model()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_enable_zero_orderly_stop(dut):
    """VS-040, VS-042, VS-050: ENABLE=0 completes the frame, retains FIFO data."""
    tb = TbEnv(dut)
    try:
        await tb.start()
        await tb.configure_clocking(0, 3, loopback=True)
        for value in (0xA1, 0xB2, 0xC3):
            await tb.push_tx(value)
        tb.monitor.configure(0, 3)
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_model_busy()
        await tb.wait_cycles(3)

        # Disable in the middle of the first frame; the frame completes.
        await tb.write_reg("CTRL", CTRL_LOOPBACK)
        await tb.wait_until_idle()

        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 1
        assert len(tb.monitor.bursts[0].frames) == 1, (
            f"{len(tb.monitor.bursts[0].frames)} frames after disable, expected 1"
        )
        assert tb.monitor.bursts[0].frames[0].tx_byte == 0xA1

        status = await tb.read_reg("STATUS")
        assert _tx_level(status) == 2, f"TX level {_tx_level(status)} after stop"
        assert _rx_level(status) == 1, f"RX level {_rx_level(status)} after stop"
        assert not (status & STATUS_TX_EMPTY)
        assert await tb.pop_rx() == 0xA1

        # Re-enable and finish the retained burst.
        await tb.enable_clocking(0, loopback=True)
        await tb.wait_until_idle()
        tb.monitor.assert_clean()
        assert len(tb.monitor.bursts) == 2
        assert len(tb.monitor.bursts[1].frames) == 2
        assert [f.tx_byte for f in tb.monitor.bursts[1].frames] == [0xB2, 0xC3]
        rx = await tb.drain_rx(2)
        assert rx == [0xB2, 0xC3], f"retained RX order {rx}"
        await tb.check_idle_model()
    finally:
        tb.finish()


@cocotb.test(timeout_time=TIMEOUT_MS, timeout_unit="ms")
async def test_seeded_random_apb(dut):
    """VS-007 seed smoke: random APB traffic with no frame activity, model-checked."""
    tb = TbEnv(dut)
    rng = random.Random(cocotb.RANDOM_SEED)
    addresses = [
        REG_CTRL,
        REG_CLK_DIV,
        REG_STATUS,
        REG_INT_EN,
        REG_INT_STATUS,
        REG_TX_DATA,
        REG_TX_THRESH,
        REG_RX_THRESH,
        0x024,  # reserved
        0x002,  # unaligned
    ]
    try:
        await tb.start()
        for _ in range(24):
            addr = rng.choice(addresses)
            if rng.random() < 0.55:
                data = rng.getrandbits(32)
                if addr == REG_CTRL:
                    data &= ~CTRL_ENABLE
                if addr == REG_TX_DATA:
                    data &= 0xFF
                await tb.apb.write(addr, data)
            else:
                await tb.apb.read(addr)

            # Compare every register after the operation.  No frame is running
            # because CTRL.ENABLE is forced low.
            await tb.read_all_regs()
            assert int(dut.spi_irq.value) == tb.model.irq
    finally:
        tb.finish()
