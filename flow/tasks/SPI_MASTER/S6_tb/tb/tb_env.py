"""Cocotb environment for the SPI_MASTER smoke harness.

Owns the clock/reset, APB driver, SPI monitor, and transaction scoreboard.  The
key rule is that model time is advanced exactly once per PCLK edge: the APB
driver ticks the model during transfers, and the wait helpers tick it while a
test is waiting for RTL activity.  Tests must not wait on raw triggers and skip
the model.
"""

from __future__ import annotations

from typing import Dict, Iterable, List

from cocotb.clock import Clock
from cocotb.triggers import NextTimeStep, ReadOnly, RisingEdge

from .apb_driver import ApbDriver
from .scoreboard import (
    CTRL_ENABLE,
    CTRL_LOOPBACK,
    CTRL_MODE_SHIFT,
    INT_ALL,
    REG_CTRL,
    REG_OFFSETS,
    REG_RX_DATA,
    REG_STATUS,
    RESET_VALUES,
    Scoreboard,
)
from .spi_monitor import SpiMonitor


class TbEnv:
    CLOCK_PERIOD_NS = 10  # 50 MHz target in task.yaml
    RESET_ASSERT_CYCLES = 4
    RESET_RELEASE_CYCLES = 3  # two synchronizer edges + one output-valid cycle

    def __init__(self, dut) -> None:
        self.dut = dut
        self.scoreboard = Scoreboard(dut)
        self.model = self.scoreboard.model
        self.apb = ApbDriver(dut, self.scoreboard)
        self.monitor = SpiMonitor(dut)
        self.clock: Clock | None = None

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def start(self) -> None:
        self.apb.init_inputs()
        self.dut.PRESETn.value = 0
        self.clock = Clock(self.dut.PCLK, self.CLOCK_PERIOD_NS, "ns")
        self.clock.start()
        self.monitor.start()
        await self.reset()

    def finish(self) -> None:
        self.monitor.stop()
        if self.clock is not None:
            self.clock.stop()

    async def reset(self) -> None:
        """Assert PRESETn, release through the two-flop synchronizer, reset oracle."""
        await self.apb.reset(self.RESET_ASSERT_CYCLES, self.RESET_RELEASE_CYCLES)
        self.model.reset()
        self.monitor.clear()

    # ------------------------------------------------------------------
    # Model-time-aware waits
    # ------------------------------------------------------------------
    async def _leave_read_only(self) -> None:
        await NextTimeStep()

    async def wait_cycles(self, cycles: int) -> None:
        for _ in range(cycles):
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
        await self._leave_read_only()

    async def wait_until_cs_low(self, max_cycles: int = 200_000) -> None:
        for _ in range(max_cycles):
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
            if int(self.dut.spi_cs_n.value) == 0:
                await self._leave_read_only()
                return
        raise TimeoutError(f"spi_cs_n did not assert within {max_cycles} PCLK cycles")

    async def wait_until_model_busy(self, max_cycles: int = 200_000) -> None:
        for _ in range(max_cycles):
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
            if self.model.busy and int(self.dut.spi_cs_n.value) == 0:
                await self._leave_read_only()
                return
        raise TimeoutError(f"model did not enter busy within {max_cycles} PCLK cycles")

    async def wait_until_idle(self, max_cycles: int = 200_000, high_streak: int = 2) -> None:
        """Wait until CS has been high for ``high_streak`` consecutive cycles."""
        stable = 0
        for _ in range(max_cycles):
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
            if int(self.dut.spi_cs_n.value) == 1:
                stable += 1
            else:
                stable = 0
            if stable >= high_streak:
                await self._leave_read_only()
                return
        raise TimeoutError(f"spi_cs_n did not return high within {max_cycles} PCLK cycles")

    # ------------------------------------------------------------------
    # Register API
    # ------------------------------------------------------------------
    async def write_reg(self, name: str, value: int) -> None:
        await self.apb.write(REG_OFFSETS[name.upper()], value)

    async def read_reg(self, name: str, compare_model: bool = True) -> int:
        return await self.apb.read(REG_OFFSETS[name.upper()], compare_model=compare_model)

    async def push_tx(self, value: int) -> None:
        await self.write_reg("TX_DATA", value & 0xFF)

    async def pop_rx(self) -> int:
        return await self.read_reg("RX_DATA")

    async def read_all_regs(self) -> Dict[str, int]:
        """Read every implemented register in address order.

        Reading RX_DATA pops the head when non-empty; callers use this only for
        snapshots where the RX FIFO is empty or when a pop is intended.
        """
        values: Dict[str, int] = {}
        for name in (
            "CTRL",
            "CLK_DIV",
            "STATUS",
            "INT_EN",
            "INT_STATUS",
            "TX_DATA",
            "RX_DATA",
            "TX_THRESH",
            "RX_THRESH",
        ):
            values[name] = await self.read_reg(name)
        return values

    # ------------------------------------------------------------------
    # Directed burst helpers
    # ------------------------------------------------------------------
    async def configure_clocking(self, mode: int, div: int, loopback: bool) -> None:
        ctrl = ((mode & 0x3) << CTRL_MODE_SHIFT)
        if loopback:
            ctrl |= CTRL_LOOPBACK
        await self.write_reg("CTRL", ctrl)  # ENABLE=0
        await self.write_reg("CLK_DIV", div & 0xFFFF)

    async def enable_clocking(self, mode: int, loopback: bool) -> None:
        ctrl = CTRL_ENABLE | ((mode & 0x3) << CTRL_MODE_SHIFT)
        if loopback:
            ctrl |= CTRL_LOOPBACK
        await self.write_reg("CTRL", ctrl)

    async def run_burst(self, payload: Iterable[int], mode: int, div: int, loopback: bool = True) -> None:
        """Preload bytes, enable the engine, and run until CS returns high."""
        if not loopback:
            raise NotImplementedError("external MISO slave model is a Phase 3 item")
        await self.configure_clocking(mode, div, loopback)
        for value in payload:
            await self.push_tx(value)
        self.monitor.configure(mode, div)
        await self.enable_clocking(mode, loopback)
        await self.wait_until_idle()

    # ------------------------------------------------------------------
    # Directed checks
    # ------------------------------------------------------------------
    def check_idle_pins(self) -> None:
        cpol = (self.model.mode >> 1) & 0x1
        assert int(self.dut.spi_cs_n.value) == 1, "spi_cs_n must be high while idle"
        assert int(self.dut.spi_sclk.value) == cpol, (
            f"spi_sclk idle={int(self.dut.spi_sclk.value)} expected CPOL={cpol}"
        )
        assert int(self.dut.spi_mosi.value) == 0, "spi_mosi must be 0 while idle"
        assert int(self.dut.spi_irq.value) == self.model.irq, "spi_irq mismatch"

    async def check_reset_values(self) -> None:
        for name, expected in RESET_VALUES.items():
            value = await self.read_reg(name)
            assert value == expected, f"reset {name}=0x{value:08x}, expected 0x{expected:08x}"
        # Reserved and unaligned accesses.
        assert await self.apb.read(0x024) == 0, "reserved read must return 0"
        assert await self.apb.read(0x100) == 0, "reserved read must return 0"
        assert await self.apb.read(0x002) == 0, "unaligned read must return 0"
        assert int(self.dut.spi_cs_n.value) == 1
        assert int(self.dut.spi_sclk.value) == 0
        assert int(self.dut.spi_mosi.value) == 0
        assert int(self.dut.spi_irq.value) == 0
        self.scoreboard.check_irq()

    async def check_idle_model(self) -> Dict[str, int]:
        """Read STATUS/INT_STATUS at idle and compare the non-BUSY model state."""
        status = await self.read_reg("STATUS")
        int_status = await self.read_reg("INT_STATUS")
        self.scoreboard.check_fifo_levels(status)
        self.scoreboard.check_int_status(int_status)
        self.check_idle_pins()
        return {"STATUS": status, "INT_STATUS": int_status}

    async def drain_rx(self, count: int) -> List[int]:
        values: List[int] = []
        for _ in range(count):
            values.append(await self.pop_rx())
        return values
