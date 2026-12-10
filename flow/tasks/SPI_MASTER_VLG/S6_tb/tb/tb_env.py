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
    REG_OFFSETS,
    RESET_VALUES,
    Scoreboard,
)
from .spi_monitor import SpiMonitor
from .spi_slave import SpiSlave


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
        self.slave = SpiSlave(dut)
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
        self.slave.start()
        await self.reset()

    def finish(self) -> None:
        self.slave.stop()
        self.monitor.stop()
        if self.clock is not None:
            self.clock.stop()

    async def reset(self) -> None:
        """Assert PRESETn, release through the two-flop synchronizer, reset oracle."""
        await self.apb.reset(self.RESET_ASSERT_CYCLES, self.RESET_RELEASE_CYCLES)
        self.model.reset()
        self.monitor.clear()
        self.slave.clear()

    # ------------------------------------------------------------------
    # Model-time-aware waits
    # ------------------------------------------------------------------
    @property
    def cycle(self) -> int:
        """True PCLK cycle count maintained by the monitor."""
        return self.monitor.last_cycle

    async def _leave_read_only(self) -> None:
        await NextTimeStep()

    async def wait_cycles(self, cycles: int) -> None:
        self.apb.invalidate_phase()
        for _ in range(cycles):
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
        await self._leave_read_only()

    async def wait_until_cs_low(self, max_cycles: int = 200_000) -> None:
        self.apb.invalidate_phase()
        if int(self.dut.spi_cs_n.value) == 0:
            # The frame may already have started in the cycle that just
            # completed an APB access (preloaded FIFO + ENABLE write).
            await NextTimeStep()
            return
        for _ in range(max_cycles):
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
            if int(self.dut.spi_cs_n.value) == 0:
                await self._leave_read_only()
                return
        raise TimeoutError(f"spi_cs_n did not assert within {max_cycles} PCLK cycles")

    async def wait_until_model_busy(self, max_cycles: int = 200_000) -> None:
        self.apb.invalidate_phase()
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
        self.apb.invalidate_phase()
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

    async def wait_until_model_cycle(self, target: int, max_cycles: int = 300_000) -> None:
        """Advance to true PCLK cycle ``target`` and return in a writable phase.

        The monitor maintains the authoritative PCLK count.  Keeping this
        scheduler separate from the oracle's internal cycle counter means an
        APB transfer that skips an oracle tick cannot shift a directed access
        by one cycle.
        """
        if target < self.monitor.last_cycle:
            raise ValueError(
                f"target cycle {target} is in the past (current {self.monitor.last_cycle})"
            )
        self.apb.invalidate_phase()
        guard = 0
        while self.monitor.last_cycle < target:
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
            await NextTimeStep()
            guard += 1
            if guard > max_cycles:
                raise TimeoutError(
                    f"PCLK cycle did not reach {target} within {max_cycles} cycles"
                )

    async def wait_for_sclk_edges(
        self, count: int, mode: int, max_cycles: int = 300_000
    ) -> None:
        """Wait for ``count`` SCLK transitions of a single frame, then return."""
        self.apb.invalidate_phase()
        cpol = (mode >> 1) & 0x1
        prev = int(self.dut.spi_sclk.value)
        seen = 0
        for _ in range(max_cycles):
            await RisingEdge(self.dut.PCLK)
            self.model.tick()
            await ReadOnly()
            level = int(self.dut.spi_sclk.value)
            if level != prev:
                prev = level
                seen += 1
                if seen == count:
                    await self._leave_read_only()
                    return
        raise TimeoutError(f"did not observe {count} SCLK edges within {max_cycles} cycles")

    @staticmethod
    def edge_cycle(frame_start_cycle: int, edge_index: int, div: int) -> int:
        """Absolute PCLK cycle of SCLK edge ``edge_index`` (0..15) in a frame."""
        return frame_start_cycle + (edge_index + 1) * ((div & 0xFFFF) + 1)

    # ------------------------------------------------------------------
    # Register API
    # ------------------------------------------------------------------
    async def write_reg(self, name: str, value: int, setup_cycles: int = 1) -> None:
        await self.apb.write(REG_OFFSETS[name.upper()], value, setup_cycles=setup_cycles)

    async def read_reg(
        self, name: str, compare_model: bool = True, setup_cycles: int = 1
    ) -> int:
        return await self.apb.read(
            REG_OFFSETS[name.upper()],
            compare_model=compare_model,
            setup_cycles=setup_cycles,
        )

    async def push_tx(self, value: int) -> None:
        await self.write_reg("TX_DATA", value & 0xFF)

    async def pop_rx(self) -> int:
        return await self.read_reg("RX_DATA")

    async def write_reg_at_target(self, name: str, value: int, access_cycle: int) -> None:
        """Align an APB write access phase to ``access_cycle``.

        If the previous transfer just ended at the falling edge that is exactly
        two cycles before the target, start immediately so no PCLK is skipped.
        Otherwise advance to the target setup cycle first.
        """
        start_cycle = access_cycle - 2
        if not (self.cycle == start_cycle and self.apb.at_falling):
            await self.wait_until_model_cycle(start_cycle)
        await self.write_reg(name, value)

    async def read_reg_at_target(
        self,
        name: str,
        access_cycle: int,
        compare_model: bool = True,
    ) -> int:
        """Align an APB read access phase to ``access_cycle``."""
        start_cycle = access_cycle - 2
        if not (self.cycle == start_cycle and self.apb.at_falling):
            await self.wait_until_model_cycle(start_cycle)
        return await self.read_reg(name, compare_model=compare_model)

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
        self.monitor.configure(mode, div)
        self.slave.configure(mode, div)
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

    def queue_miso(self, values: Iterable[int]) -> None:
        """Queue matching MISO responses for the pin slave and the S1 oracle."""
        values = [value & 0xFF for value in values]
        self.slave.queue_bytes(values)
        for value in values:
            self.model.set_miso_byte(value)

    async def run_burst(
        self,
        payload: Iterable[int],
        mode: int,
        div: int,
        loopback: bool = True,
        miso_bytes: Iterable[int] | None = None,
        enable_first: bool = True,
    ) -> None:
        """Preload bytes, run the burst, and return after CS has gone high.

        ``enable_first=True`` enables the engine with an empty TX FIFO and then
        pushes the payload.  The RTL and the S1 model both start the first frame
        one cycle after the first push, which keeps their frame timing aligned
        for later same-cycle checks.  ``enable_first=False`` preserves the
        Phase 1 preload-then-enable order.
        """
        await self.configure_clocking(mode, div, loopback)
        if not loopback:
            if miso_bytes is None:
                raise ValueError("non-loopback burst requires miso_bytes")
            self.queue_miso(miso_bytes)
        payload = list(payload)
        if enable_first:
            await self.enable_clocking(mode, loopback)
            for value in payload:
                await self.push_tx(value)
        else:
            for value in payload:
                await self.push_tx(value)
            await self.enable_clocking(mode, loopback)
        if payload:
            await self.wait_until_cs_low()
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
