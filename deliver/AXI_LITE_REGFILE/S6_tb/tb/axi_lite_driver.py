"""Cycle-accurate AXI4-Lite driver for the AXI_LITE_REGFILE testbench.

Timing convention
-----------------
The driver is the only owner of simulation time while a test runs.  A cycle
record describes the values that are sampled at the *rising edge that ends that
cycle*:

  * inputs are driven immediately after the previous rising edge, so they are
    stable at the sampling edge;
  * registered outputs and internal flags are stable for the whole cycle;
  * the handshake flags (`aw_hs`, `w_hs`, `ar_hs`, `b_hs`, `r_hs`) are the
    VALID/READY pairs of that cycle.

With this convention a request handshake at cycle ``T`` produces the write
side effect at the T edge, ``bvalid_d1_q`` in cycle ``T+1``, ``bvalid`` in
cycle ``T+2`` and READY in cycle ``T+3`` - exactly the F-055/F-056 contract.

All responses are checked by the environment scoreboard; this module only
drives legal AXI4-Lite masters and records what happened.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional

import cocotb
from cocotb.triggers import FallingEdge, NextTimeStep, ReadOnly, RisingEdge, Timer

CLOCK_PERIOD_NS = 10
HALF_PERIOD_NS = CLOCK_PERIOD_NS // 2
SETTLE_NS = 1

DriveValue = int | Callable[[int], int]


def resolve(value: DriveValue, cycle: int) -> int:
    """Resolve a constant or a per-cycle callable into an integer."""
    if callable(value):
        return int(value(cycle))
    return int(value)


@dataclass
class CycleRecord:
    """All values observed in one aclk cycle (the cycle ending at the next edge)."""

    cycle: int
    rst_n: int

    # Driven inputs for this cycle.
    awvalid: int
    awaddr: int
    awprot: int
    wvalid: int
    wdata: int
    wstrb: int
    arvalid: int
    araddr: int
    arprot: int
    bready: int
    rready: int
    irq_src: int

    # Top-level outputs during this cycle.
    awready: int
    wready: int
    arready: int
    bvalid: int
    bresp: int
    rvalid: int
    rdata: int
    rresp: int
    irq_o: int

    # Internal observation points used by the protocol checks and coverage.
    bvalid_d1_q: int
    rvalid_s1_q: int
    wr_busy_q: int
    rd_busy_q: int
    aw_pending_q: int
    w_pending_q: int
    ctrl_enable_q: int
    irq_status_q: int
    irq_enable_q: int
    armed_q: int
    arm_count_q: int
    irq_rising: int
    irq_clear: int
    irq_sync: int
    irq_sync_ff1: int
    ff2_q: int

    # Handshakes at the rising edge that closes this cycle.
    aw_hs: bool = False
    w_hs: bool = False
    ar_hs: bool = False
    b_hs: bool = False
    r_hs: bool = False

    def describe(self) -> str:
        return (
            f"cycle {self.cycle}: "
            f"awv={self.awvalid} awr={self.awready} awaddr=0x{self.awaddr:03x} "
            f"wv={self.wvalid} wr={self.wready} wdata=0x{self.wdata:08x} "
            f"wstrb=0x{self.wstrb:x} "
            f"arv={self.arvalid} arr={self.arready} araddr=0x{self.araddr:03x} "
            f"bv={self.bvalid} br={self.bready} bresp={self.bresp} "
            f"rv={self.rvalid} rr={self.rready} rdata=0x{self.rdata:08x} "
            f"rresp={self.rresp} irq_src=0x{self.irq_src:x} irq_o={self.irq_o} "
            f"pulse_b={self.bvalid_d1_q} pulse_r={self.rvalid_s1_q} "
            f"busy_w={self.wr_busy_q} busy_r={self.rd_busy_q}"
        )


@dataclass
class WriteResult:
    aw_cycle: int
    w_cycle: int
    fire_cycle: int
    b_cycle: Optional[int]
    bresp: Optional[int]
    expected_resp: Optional[int]


@dataclass
class ReadResult:
    ar_cycle: int
    r_cycle: Optional[int]
    data: Optional[int]
    resp: Optional[int]
    expected_data: Optional[int]
    expected_resp: Optional[int]


class AxiLiteDriver:
    """Drive the AXI4-Lite slave and produce per-cycle records."""

    def __init__(self, dut, on_edge: Optional[Callable[[CycleRecord], None]] = None) -> None:
        self.dut = dut
        self.on_edge = on_edge
        self.cycle = 0
        self.history: List[CycleRecord] = []
        self.reset_obs: Dict[str, Any] = {}
        self.async_obs: Dict[str, Any] = {}
        self.mid_reset_obs: Dict[str, Any] = {}
        self._clock_task: Any = None
        self._clock_running = False
        self._peer: Any = None  # set by the environment after construction

        self._sig = {
            # Top-level ports.
            "awready": dut.awready,
            "wready": dut.wready,
            "arready": dut.arready,
            "bvalid": dut.bvalid,
            "bresp": dut.bresp,
            "rvalid": dut.rvalid,
            "rdata": dut.rdata,
            "rresp": dut.rresp,
            "irq_o": dut.irq_o,
            # Hierarchical observation points (documented VH hooks).
            "rst_n": dut.rst_n,
            "bvalid_d1_q": dut.u_axi_slave.bvalid_d1_q,
            "rvalid_s1_q": dut.u_axi_slave.rvalid_s1_q,
            "wr_busy_q": dut.u_axi_slave.wr_busy_q,
            "rd_busy_q": dut.u_axi_slave.rd_busy_q,
            "aw_pending_q": dut.u_axi_slave.aw_pending_q,
            "w_pending_q": dut.u_axi_slave.w_pending_q,
            "ctrl_enable_q": dut.u_reg_block.ctrl_enable_q,
            "irq_status_q": dut.u_reg_block.irq_status_q,
            "irq_enable_q": dut.u_reg_block.irq_enable_q,
            "armed_q": dut.u_reg_block.armed_q,
            "arm_count_q": dut.u_reg_block.arm_count_q,
            "irq_rising": dut.u_reg_block.irq_rising,
            "irq_clear": dut.u_reg_block.irq_clear,
            "irq_sync": dut.irq_sync,
            "irq_sync_ff1": dut.u_irq_sync.ff1_q,
            "ff2_q": dut.u_reg_block.ff2_q,
            "rst_q1": dut.u_reset_sync.q1_q,
            "rst_q2": dut.u_reset_sync.q2_q,
        }

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def _init_inputs(self, reset_level: int) -> None:
        d = self.dut
        d.aclk.value = 0
        d.aresetn.value = reset_level
        d.awvalid.value = 0
        d.awaddr.value = 0
        d.awprot.value = 0
        d.wvalid.value = 0
        d.wdata.value = 0
        d.wstrb.value = 0
        d.bready.value = 1
        d.arvalid.value = 0
        d.araddr.value = 0
        d.arprot.value = 0
        d.rready.value = 1
        d.irq_src_i.value = 0

    async def start(self, irq_level: int = 0) -> None:
        """Reset the DUT, prove the asynchronous assertion, then release it."""
        self._init_inputs(0)
        self.dut.irq_src_i.value = irq_level & 0xF
        await Timer(1, "ns")
        # VS-003: aresetn is asserted with aclk stopped.  No edge has happened
        # yet, so any reset effect observed here is asynchronous.
        await Timer(20, "ns")
        self.async_obs = self._snapshot_reset_side()
        if self.async_obs["rst_n"] != 0:
            raise AssertionError(
                "internal rst_n did not assert asynchronously: " f"{self.async_obs}"
            )

        self._clock_running = True
        self._clock_task = cocotb.start_soon(self._clock_loop())
        for _ in range(3):
            await self._raw_edge()
        await self._release_reset(irq_level=irq_level)
        self.cycle = 0
        self.history.clear()

    def finish(self) -> None:
        self._clock_running = False
        if self._clock_task is not None:
            self._clock_task.cancel()
            self._clock_task = None
        try:
            self.dut.aclk.value = 0
        except Exception:  # pragma: no cover - simulator shutdown
            pass

    async def _clock_loop(self) -> None:
        while True:
            if not self._clock_running:
                self.dut.aclk.value = 0
                await Timer(HALF_PERIOD_NS, "ns")
                continue
            self.dut.aclk.value = 0
            await Timer(HALF_PERIOD_NS, "ns")
            self.dut.aclk.value = 1
            await Timer(HALF_PERIOD_NS, "ns")

    async def _raw_edge(self) -> Dict[str, int]:
        await RisingEdge(self.dut.aclk)
        await ReadOnly()
        snapshot = self._snapshot_reset_side()
        await NextTimeStep()
        return snapshot

    def _snapshot_reset_side(self) -> Dict[str, int]:
        val = {name: int(sig.value) for name, sig in self._sig.items()}
        val["awready"] = int(self.dut.awready.value)
        val["wready"] = int(self.dut.wready.value)
        val["arready"] = int(self.dut.arready.value)
        val["bvalid"] = int(self.dut.bvalid.value)
        val["bresp"] = int(self.dut.bresp.value)
        val["rvalid"] = int(self.dut.rvalid.value)
        val["rdata"] = int(self.dut.rdata.value)
        val["rresp"] = int(self.dut.rresp.value)
        val["irq_o"] = int(self.dut.irq_o.value)
        return val

    async def _release_reset(self, irq_level: int = 0) -> None:
        """Release aresetn at a falling edge and record the 2FF release edges."""
        await FallingEdge(self.dut.aclk)
        self.dut.irq_src_i.value = irq_level & 0xF
        self.dut.aresetn.value = 1
        obs: List[Dict[str, int]] = []
        for index in range(2):
            val = await self._raw_edge()
            obs.append(
                {
                    "edge": index + 1,
                    "q1": val["rst_q1"],
                    "q2": val["rst_q2"],
                    "rst_n": val["rst_n"],
                }
            )
        self.reset_obs = {"edges": obs}
        if obs[0]["rst_n"] != 0:
            raise AssertionError(
                f"rst_n released on the first aclk edge (expected the second): {obs}"
            )
        if obs[1]["rst_n"] != 1 or obs[1]["q1"] != 1 or obs[1]["q2"] != 1:
            raise AssertionError(f"rst_n did not release on the second edge: {obs}")

    async def reset(self, assert_cycles: int = 3, irq_level: int = 0) -> Dict[str, Any]:
        """Asynchronously assert reset in the middle of a running simulation.

        The caller must have taken a snapshot of the environment expectations
        first; the environment clears the scoreboard after this call.
        """
        if self._clock_task is None:
            raise RuntimeError("reset() called before start()")
        self.dut.aresetn.value = 0
        self.dut.irq_src_i.value = irq_level & 0xF
        self.dut.awvalid.value = 0
        self.dut.wvalid.value = 0
        self.dut.arvalid.value = 0
        await Timer(1, "ns")
        self.mid_reset_obs = self._snapshot_reset_side()
        if self.mid_reset_obs["rst_n"] != 0:
            raise AssertionError(
                "internal rst_n did not assert asynchronously mid-test: "
                f"{self.mid_reset_obs}"
            )
        for _ in range(assert_cycles):
            await self._raw_edge()
        await self._release_reset(irq_level=irq_level)
        self.cycle = 0
        self.history.clear()
        return self.mid_reset_obs

    # ------------------------------------------------------------------
    # One cycle
    # ------------------------------------------------------------------
    def _drive(
        self,
        awvalid: int,
        awaddr: int,
        awprot: int,
        wvalid: int,
        wdata: int,
        wstrb: int,
        arvalid: int,
        araddr: int,
        arprot: int,
        bready: int,
        rready: int,
        irq: int,
    ) -> None:
        d = self.dut
        d.awvalid.value = 1 if awvalid else 0
        d.awaddr.value = awaddr & 0xFFF
        d.awprot.value = awprot & 0x7
        d.wvalid.value = 1 if wvalid else 0
        d.wdata.value = wdata & 0xFFFF_FFFF
        d.wstrb.value = wstrb & 0xF
        d.arvalid.value = 1 if arvalid else 0
        d.araddr.value = araddr & 0xFFF
        d.arprot.value = arprot & 0x7
        d.bready.value = 1 if bready else 0
        d.rready.value = 1 if rready else 0
        d.irq_src_i.value = irq & 0xF

    async def step(
        self,
        *,
        awvalid: int = 0,
        awaddr: int = 0,
        awprot: int = 0,
        wvalid: int = 0,
        wdata: int = 0,
        wstrb: int = 0,
        arvalid: int = 0,
        araddr: int = 0,
        arprot: int = 0,
        bready: int = 1,
        rready: int = 1,
        irq: int = 0,
    ) -> CycleRecord:
        """Drive one cycle and return the cycle record."""
        if self._clock_task is None:
            raise RuntimeError("step() called before start()")
        if not self._clock_running:
            raise RuntimeError("step() called while the clock is stopped")

        cycle = self.cycle
        self._drive(
            awvalid,
            awaddr,
            awprot,
            wvalid,
            wdata,
            wstrb,
            arvalid,
            araddr,
            arprot,
            bready,
            rready,
            irq,
        )
        await Timer(SETTLE_NS, "ns")
        await ReadOnly()

        s = self._sig
        rec = CycleRecord(
            cycle=cycle,
            rst_n=int(s["rst_n"].value),
            awvalid=int(awvalid) & 1,
            awaddr=int(awaddr) & 0xFFF,
            awprot=int(awprot) & 0x7,
            wvalid=int(wvalid) & 1,
            wdata=int(wdata) & 0xFFFF_FFFF,
            wstrb=int(wstrb) & 0xF,
            arvalid=int(arvalid) & 1,
            araddr=int(araddr) & 0xFFF,
            arprot=int(arprot) & 0x7,
            bready=int(bready) & 1,
            rready=int(rready) & 1,
            irq_src=int(irq) & 0xF,
            awready=int(s["awready"].value),
            wready=int(s["wready"].value),
            arready=int(s["arready"].value),
            bvalid=int(s["bvalid"].value),
            bresp=int(s["bresp"].value),
            rvalid=int(s["rvalid"].value),
            rdata=int(s["rdata"].value),
            rresp=int(s["rresp"].value),
            irq_o=int(s["irq_o"].value),
            bvalid_d1_q=int(s["bvalid_d1_q"].value),
            rvalid_s1_q=int(s["rvalid_s1_q"].value),
            wr_busy_q=int(s["wr_busy_q"].value),
            rd_busy_q=int(s["rd_busy_q"].value),
            aw_pending_q=int(s["aw_pending_q"].value),
            w_pending_q=int(s["w_pending_q"].value),
            ctrl_enable_q=int(s["ctrl_enable_q"].value),
            irq_status_q=int(s["irq_status_q"].value),
            irq_enable_q=int(s["irq_enable_q"].value),
            armed_q=int(s["armed_q"].value),
            arm_count_q=int(s["arm_count_q"].value),
            irq_rising=int(s["irq_rising"].value),
            irq_clear=int(s["irq_clear"].value),
            irq_sync=int(s["irq_sync"].value),
            irq_sync_ff1=int(s["irq_sync_ff1"].value),
            ff2_q=int(s["ff2_q"].value),
        )
        rec.aw_hs = bool(rec.awvalid and rec.awready)
        rec.w_hs = bool(rec.wvalid and rec.wready)
        rec.ar_hs = bool(rec.arvalid and rec.arready)
        rec.b_hs = bool(rec.bvalid and rec.bready)
        rec.r_hs = bool(rec.rvalid and rec.rready)

        await RisingEdge(self.dut.aclk)
        await ReadOnly()

        self.cycle += 1
        self.history.append(rec)
        if self.on_edge is not None:
            self.on_edge(rec)
        await NextTimeStep()
        return rec

    # ------------------------------------------------------------------
    # Idle and channel helpers
    # ------------------------------------------------------------------
    async def idle(
        self,
        cycles: int = 1,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
    ) -> List[CycleRecord]:
        records = []
        for _ in range(cycles):
            current = self.cycle
            records.append(
                await self.step(
                    bready=resolve(bready, current),
                    rready=resolve(rready, current),
                    irq=resolve(irq, current),
                )
            )
        return records

    async def offer_aw(
        self,
        addr: int,
        prot: int = 0,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> CycleRecord:
        for _ in range(timeout):
            current = self.cycle
            rec = await self.step(
                awvalid=1,
                awaddr=addr,
                awprot=prot,
                bready=resolve(bready, current),
                rready=resolve(rready, current),
                irq=resolve(irq, current),
            )
            if rec.aw_hs:
                return rec
        raise TimeoutError(f"AW handshake for 0x{addr:03x} did not occur in {timeout} cycles")

    async def offer_w(
        self,
        data: int,
        strb: int = 0xF,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> CycleRecord:
        for _ in range(timeout):
            current = self.cycle
            rec = await self.step(
                wvalid=1,
                wdata=data,
                wstrb=strb,
                bready=resolve(bready, current),
                rready=resolve(rready, current),
                irq=resolve(irq, current),
            )
            if rec.w_hs:
                return rec
        raise TimeoutError(f"W handshake for 0x{data:08x} did not occur in {timeout} cycles")

    async def offer_ar(
        self,
        addr: int,
        prot: int = 0,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> CycleRecord:
        for _ in range(timeout):
            current = self.cycle
            rec = await self.step(
                arvalid=1,
                araddr=addr,
                arprot=prot,
                bready=resolve(bready, current),
                rready=resolve(rready, current),
                irq=resolve(irq, current),
            )
            if rec.ar_hs:
                return rec
        raise TimeoutError(f"AR handshake for 0x{addr:03x} did not occur in {timeout} cycles")

    async def wait_b(
        self,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> CycleRecord:
        for _ in range(timeout):
            current = self.cycle
            rec = await self.step(
                bready=resolve(bready, current),
                rready=resolve(rready, current),
                irq=resolve(irq, current),
            )
            if rec.b_hs:
                return rec
        raise TimeoutError(f"B handshake did not occur in {timeout} cycles")

    async def wait_r(
        self,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> CycleRecord:
        for _ in range(timeout):
            current = self.cycle
            rec = await self.step(
                bready=resolve(bready, current),
                rready=resolve(rready, current),
                irq=resolve(irq, current),
            )
            if rec.r_hs:
                return rec
        raise TimeoutError(f"R handshake did not occur in {timeout} cycles")

    # ------------------------------------------------------------------
    # Whole transactions
    # ------------------------------------------------------------------
    async def write(
        self,
        addr: int,
        data: int,
        strb: int = 0xF,
        prot: int = 0,
        aw_skew: int = 0,
        w_skew: int = 0,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
        wait_b: bool = True,
        timeout: int = 64,
    ) -> WriteResult:
        """Issue one write; aw_skew/w_skew give the AW-first/W-first gap in cycles."""
        if aw_skew < 0 or w_skew < 0:
            raise ValueError("skew must be >= 0")
        if aw_skew and w_skew:
            raise ValueError("aw_skew and w_skew are mutually exclusive")

        t_aw: Optional[int] = None
        t_w: Optional[int] = None

        if aw_skew:
            rec = await self.offer_aw(addr, prot, bready, rready, irq, timeout)
            t_aw = rec.cycle
            for _ in range(aw_skew - 1):
                current = self.cycle
                await self.step(
                    bready=resolve(bready, current),
                    rready=resolve(rready, current),
                    irq=resolve(irq, current),
                )
            rec = await self.offer_w(data, strb, bready, rready, irq, timeout)
            t_w = rec.cycle
        elif w_skew:
            rec = await self.offer_w(data, strb, bready, rready, irq, timeout)
            t_w = rec.cycle
            for _ in range(w_skew - 1):
                current = self.cycle
                await self.step(
                    bready=resolve(bready, current),
                    rready=resolve(rready, current),
                    irq=resolve(irq, current),
                )
            rec = await self.offer_aw(addr, prot, bready, rready, irq, timeout)
            t_aw = rec.cycle
        else:
            aw_done = w_done = False
            while not (aw_done and w_done):
                current = self.cycle
                rec = await self.step(
                    awvalid=0 if aw_done else 1,
                    awaddr=addr,
                    awprot=prot,
                    wvalid=0 if w_done else 1,
                    wdata=data,
                    wstrb=strb,
                    bready=resolve(bready, current),
                    rready=resolve(rready, current),
                    irq=resolve(irq, current),
                )
                if rec.aw_hs:
                    aw_done = True
                    t_aw = rec.cycle
                if rec.w_hs:
                    w_done = True
                    t_w = rec.cycle

        assert t_aw is not None and t_w is not None
        fire_cycle = max(t_aw, t_w)
        b_rec: Optional[CycleRecord] = None
        if wait_b:
            b_rec = await self.wait_b(bready, rready, irq, timeout)
        expected = None
        peer = self._peer
        if peer is not None:
            expected = peer.scoreboard.last_write_expected_resp()
        return WriteResult(
            aw_cycle=t_aw,
            w_cycle=t_w,
            fire_cycle=fire_cycle,
            b_cycle=None if b_rec is None else b_rec.cycle,
            bresp=None if b_rec is None else b_rec.bresp,
            expected_resp=expected,
        )

    async def read(
        self,
        addr: int,
        prot: int = 0,
        rready: DriveValue = 1,
        bready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> ReadResult:
        rec = await self.offer_ar(addr, prot, bready, rready, irq, timeout)
        ar_cycle = rec.cycle
        r_rec = await self.wait_r(bready, rready, irq, timeout)
        peer = self._peer
        expected_data = expected_resp = None
        if peer is not None:
            expected_data, expected_resp = peer.scoreboard.last_read_expected()
        return ReadResult(
            ar_cycle=ar_cycle,
            r_cycle=r_rec.cycle,
            data=r_rec.rdata,
            resp=r_rec.rresp,
            expected_data=expected_data,
            expected_resp=expected_resp,
        )
