"""APB3 driver for the SPI_MASTER register interface.

The block has zero wait states: PREADY is tied high and PSLVERR is tied low.
Transfers are driven in the classic APB3 setup/access sequence with one PCLK
cycle in each phase.  Inputs change on the falling edge so they are stable at
the rising edge where the DUT samples them.

The driver also owns scoreboard time for the duration of a transfer: the S1
model is ticked once per PCLK edge.  The model-side APB effect is applied
immediately after the access-phase edge, matching the RTL side-effect cycle at
transaction granularity.
"""

from __future__ import annotations

from cocotb.triggers import FallingEdge, NextTimeStep, ReadOnly, RisingEdge

from .scoreboard import Scoreboard


class ApbDriver:
    def __init__(self, dut, scoreboard: Scoreboard) -> None:
        self.dut = dut
        self.scoreboard = scoreboard
        # True when the driver has just deasserted PSEL/PENABLE at a falling
        # edge.  A following transfer can start its setup phase at that same
        # edge, which keeps back-to-back APB traffic cycle-exact.
        self.at_falling = False

    def invalidate_phase(self) -> None:
        """Mark that simulation time has advanced since the last transfer."""
        self.at_falling = False

    # ------------------------------------------------------------------
    # Inputs
    # ------------------------------------------------------------------
    def init_inputs(self) -> None:
        """Drive idle APB values and a low MISO before the clock starts."""
        self.dut.PSEL.value = 0
        self.dut.PENABLE.value = 0
        self.dut.PWRITE.value = 0
        self.dut.PADDR.value = 0
        self.dut.PWDATA.value = 0
        self.dut.spi_miso.value = 0

    async def reset(self, assert_cycles: int = 4, release_cycles: int = 3) -> None:
        """Assert PRESETn, then wait for the two-flop synchronizer release.

        The caller owns oracle/reset side effects; this method only drives the
        APB pin defaults and the active-low reset pin.
        """
        self.init_inputs()
        self.dut.PRESETn.value = 0
        for _ in range(assert_cycles):
            await RisingEdge(self.dut.PCLK)
        self.dut.PRESETn.value = 1
        for _ in range(release_cycles):
            await RisingEdge(self.dut.PCLK)
        await ReadOnly()
        await NextTimeStep()
        self.at_falling = False

    # ------------------------------------------------------------------
    # Public transfers
    # ------------------------------------------------------------------
    async def write(self, addr: int, data: int, setup_cycles: int = 1) -> None:
        await self._transfer(addr, write=True, data=data, setup_cycles=setup_cycles)

    async def read(
        self, addr: int, compare_model: bool = True, setup_cycles: int = 1
    ) -> int:
        rdata, expected, cs_n_sample = await self._transfer(
            addr, write=False, data=0, setup_cycles=setup_cycles
        )
        if compare_model:
            self.scoreboard.check_read(
                addr, rdata, expected, cs_n_at_sample=cs_n_sample
            )
        return rdata

    # ------------------------------------------------------------------
    # APB3 transfer
    # ------------------------------------------------------------------
    async def _transfer(
        self, addr: int, write: bool, data: int, setup_cycles: int = 1
    ):
        addr &= 0xFFF
        data &= 0xFFFF_FFFF
        if setup_cycles < 1:
            raise ValueError("APB setup_cycles must be at least 1")

        # Setup phase: PSEL=1, PENABLE=0, held for setup_cycles PCLK cycles.
        if self.at_falling:
            self.at_falling = False
        else:
            await FallingEdge(self.dut.PCLK)
        self.dut.PSEL.value = 1
        self.dut.PENABLE.value = 0
        self.dut.PADDR.value = addr
        self.dut.PWRITE.value = 1 if write else 0
        self.dut.PWDATA.value = data

        for index in range(setup_cycles):
            await self._tick_rising()
            self._check_response(f"setup[{index}]")

        # Access phase: PENABLE=1 for exactly one PCLK cycle.
        await FallingEdge(self.dut.PCLK)
        self.dut.PENABLE.value = 1

        # PRDATA must be sampled in the access phase, before the rising edge
        # that commits the side effect.  This matters for RX_DATA: the pop
        # advances rd_ptr at the edge, so a post-edge sample would return the
        # next FIFO entry instead of the byte being read.
        await ReadOnly()
        self._check_response("access")
        rdata = int(self.dut.PRDATA.value)
        cs_n_sample = int(self.dut.spi_cs_n.value)

        # Access phase completes at this rising edge: side effects commit.
        await self._tick_rising(already_sampled=True)

        # Apply the same transaction to the oracle after the edge.
        if write:
            self.scoreboard.model.apb_write(addr, data)
            expected = None
        else:
            expected = self.scoreboard.model.apb_read(addr)

        # Deassert PSEL/PENABLE.
        await FallingEdge(self.dut.PCLK)
        self.dut.PENABLE.value = 0
        self.dut.PSEL.value = 0
        self.dut.PWRITE.value = 0
        self.dut.PWDATA.value = 0
        self.at_falling = True

        return rdata, expected, cs_n_sample

    async def _tick_rising(self, already_sampled: bool = False) -> None:
        """Wait for the rising edge and advance model time."""
        await RisingEdge(self.dut.PCLK)
        self.scoreboard.tick()
        if not already_sampled:
            await ReadOnly()

    def _check_response(self, phase: str) -> None:
        pready = int(self.dut.PREADY.value)
        pslverr = int(self.dut.PSLVERR.value)
        assert pready == 1, f"APB {phase}: PREADY={pready}, expected 1"
        assert pslverr == 0, f"APB {phase}: PSLVERR={pslverr}, expected 0"
