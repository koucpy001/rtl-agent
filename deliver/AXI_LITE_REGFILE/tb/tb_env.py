"""Cocotb environment for AXI_LITE_REGFILE.

The environment owns the clock/reset sequencing, the AXI-Lite driver, the S1
reference model adapter, the transaction scoreboard, and the coverage model.

Model timing (the part that must never drift)
---------------------------------------------
`RegFileModel.sample_irq_src()` is called exactly once per aclk edge after the
internal reset release.  The per-edge call order is:

  1. scheduled read data sample (`model.read`) - captures the pre-edge value;
  2. write side effect at the fire edge (`model.write`);
  3. IRQ input sample (`model.sample_irq_src`).

That order implements:
  * read-after-write at the AR edge: a T write is applied before the T+1 read,
    a T+1 write is applied after the T+1 read (pre-edge old value);
  * W1C set-wins: the clear is applied before the synchronized set sample.

The environment derives the write fire cycle from its own AW/W capture state,
not from the RTL `wr_valid`, so a DUT that fires late is detected by the T+2
response check rather than silently accepted.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Dict, List, Optional

from axi_lite_driver import (
    AxiLiteDriver,
    CycleRecord,
    DriveValue,
    ReadResult,
    WriteResult,
    resolve,
)
from coverage_model import COVERAGE
from scoreboard import DECERR, OKAY, SLVERR, Scoreboard


def _load_reference_model():
    path = Path(__file__).resolve().parents[2] / "S1_spec" / "model.py"
    spec = importlib.util.spec_from_file_location("axi_lite_regfile_s1_model", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load the S1 reference model from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_MODEL = _load_reference_model()
RegFileModel = _MODEL.RegFileModel
REG_OFFSETS: Dict[str, int] = _MODEL.REG_OFFSETS

RESET_VALUES = {
    "ID": 0x4158_494C,
    "SCRATCH": 0x0000_0000,
    "CTRL": 0x0000_0000,
    "STATUS": 0x0000_0000,
    "IRQ_STATUS": 0x0000_0000,
    "IRQ_ENABLE": 0x0000_0000,
    "SCRATCH2": 0x0000_0000,
    "VERSION": 0x0001_0000,
}


class TbEnv:
    def __init__(self, dut) -> None:
        self.dut = dut
        self.driver = AxiLiteDriver(dut, on_edge=self._on_edge)
        self.driver._peer = self
        self.model = RegFileModel()
        self.scoreboard = Scoreboard(COVERAGE)
        self.cov = COVERAGE
        self._active = False
        self._aw_capture: Optional[tuple[int, int]] = None
        self._w_capture: Optional[tuple[int, int]] = None
        self._read_sample: Optional[tuple[int, int, int]] = None
        self._expected_irq_o: Optional[int] = None
        self._expected_irq_status: Optional[int] = None
        self._expected_armed: Optional[int] = None
        self._expected_arm_count: Optional[int] = None
        self.reset_count = 0

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    async def start(self, irq_level: int = 0) -> None:
        await self.driver.start(irq_level=irq_level)
        self._reset_model_and_checks()
        self.model.reset()
        self._expected_irq_o = 0
        self._active = True
        self.reset_count += 1

        obs = self.driver.async_obs
        self.cov.on_reset_window(obs)
        if obs.get("rst_n") == 0:
            self.cov.hit("VC-003", "async_assert_without_aclk")
        edges = self.driver.reset_obs.get("edges", [])
        if len(edges) == 2:
            if edges[0]["rst_n"] == 0 and edges[0]["q1"] == 1:
                self.cov.hit("VC-003", "release_edge_1")
            if edges[1]["rst_n"] == 1 and edges[1]["q2"] == 1:
                self.cov.hit("VC-003", "release_edge_2_ready")

    def finish(self) -> None:
        self._active = False
        self.driver.finish()
        self.scoreboard.finish(self.cov)
        self.cov.write_reports()

    async def drain(self, cycles: int = 4) -> None:
        """Idle cycles after the test body so multi-cycle SVA sequences complete.

        The clock is stopped between tests.  A reset release creates a `##1/##2`
        SVA sequence; finishing a very short test before those two edges would
        let the sequence resume after the next test asserts reset.  Four idle
        cycles make every pending sequence complete while rst_n is still high.
        """
        if not self._active:
            return
        try:
            await self.driver.idle(cycles)
        except Exception:
            # The test already failed; draining must not hide the primary error.
            pass

    async def close(self) -> None:
        await self.drain(4)
        self.finish()

    async def reset(self, assert_cycles: int = 3, irq_level: int = 0) -> None:
        """Abort all in-flight work with an asynchronous reset and resync the model."""
        self.scoreboard.clear_in_flight()
        self._aw_capture = None
        self._w_capture = None
        self._read_sample = None
        self._active = False
        obs = await self.driver.reset(assert_cycles=assert_cycles, irq_level=irq_level)
        self.cov.on_reset_window(obs)
        self.cov.reset_cycles += 1
        edges = self.driver.reset_obs.get("edges", [])
        if len(edges) == 2:
            if edges[0]["rst_n"] == 0 and edges[0]["q1"] == 1:
                self.cov.hit("VC-003", "release_edge_1")
            if edges[1]["rst_n"] == 1 and edges[1]["q2"] == 1:
                self.cov.hit("VC-003", "release_edge_2_ready")
        self.model.reset()
        self._expected_irq_o = 0
        self._expected_irq_status = 0
        self._expected_armed = 0
        self._expected_arm_count = 0
        self._active = True
        self.reset_count += 1

    def _reset_model_and_checks(self) -> None:
        self.scoreboard.reset()
        self._aw_capture = None
        self._w_capture = None
        self._read_sample = None
        self._expected_irq_o = 0
        self._expected_irq_status = 0
        self._expected_armed = 0
        self._expected_arm_count = 0

    # ------------------------------------------------------------------
    # Per-edge model synchronisation and checking
    # ------------------------------------------------------------------
    def _on_edge(self, rec: CycleRecord) -> None:
        if not self._active:
            raise AssertionError("model edge callback after the test finished")
        if rec.rst_n != 1:
            raise AssertionError(
                "step() ran while the internal reset was active; reset must be "
                f"handled through env.reset(): {rec.describe()}"
            )

        # The combinational irq_o in this cycle must match the model state
        # after the previous edge.
        if self._expected_irq_o is not None and rec.irq_o != self._expected_irq_o:
            raise AssertionError(
                f"irq_o mismatch in cycle {rec.cycle}: expected {self._expected_irq_o}, "
                f"got {rec.irq_o}; model irq_status=0x{self.model.irq_status:x} "
                f"irq_enable=0x{self.model.irq_enable:x}"
            )
        if self._expected_irq_status is not None and rec.irq_status_q != self._expected_irq_status:
            raise AssertionError(
                f"IRQ_STATUS mismatch in cycle {rec.cycle}: expected "
                f"0x{self._expected_irq_status:x}, got 0x{rec.irq_status_q:x}"
            )
        if self._expected_armed is not None and rec.armed_q != self._expected_armed:
            raise AssertionError(
                f"IRQ armed mismatch in cycle {rec.cycle}: expected "
                f"0x{self._expected_armed:x}, got 0x{rec.armed_q:x}"
            )
        if self._expected_arm_count is not None and rec.arm_count_q != self._expected_arm_count:
            raise AssertionError(
                f"arm_count mismatch in cycle {rec.cycle}: expected "
                f"{self._expected_arm_count}, got {rec.arm_count_q}"
            )
        expected_rising = rec.irq_sync & ~rec.ff2_q & rec.armed_q & 0xF
        if rec.irq_rising != expected_rising:
            raise AssertionError(
                f"irq_rising mismatch in cycle {rec.cycle}: expected 0x{expected_rising:x} "
                f"(irq_sync=0x{rec.irq_sync:x} ff2_q=0x{rec.ff2_q:x} "
                f"armed=0x{rec.armed_q:x}), got 0x{rec.irq_rising:x}"
            )

        # 1. Read data sample scheduled at this edge (AR at cycle-1).
        if self._read_sample is not None and self._read_sample[0] == rec.cycle:
            _, ar_cycle, addr = self._read_sample
            data, resp = self.model.read(addr)
            self.scoreboard.fill_read(ar_cycle, addr, data, resp)
            self._read_sample = None

        # 2. AW/W capture and the write fire at this edge.
        if rec.aw_hs:
            self._aw_capture = (rec.awaddr, rec.awprot)
        if rec.w_hs:
            self._w_capture = (rec.wdata, rec.wstrb)
        if self._aw_capture is not None and self._w_capture is not None:
            addr, _awprot = self._aw_capture
            data, strb = self._w_capture
            resp = self.model.write(addr, data, strb)
            self.scoreboard.expect_write(rec.cycle, addr, data, strb, resp)
            self._aw_capture = None
            self._w_capture = None

        # 3. Schedule the T+1 read data sample.
        if rec.ar_hs:
            self._read_sample = (rec.cycle + 1, rec.cycle, rec.araddr)
            self.scoreboard.expect_read(rec.cycle, rec.araddr)

        # 4. One IRQ input sample per aclk edge (write-before-sample => set-wins).
        self.model.sample_irq_src(rec.irq_src)
        self._expected_irq_o = self.model.irq_o()
        self._expected_irq_status = self.model.irq_status
        self._expected_armed = sum(
            1 << bit for bit, armed in enumerate(self.model.armed) if armed
        )
        self._expected_arm_count = self.model.arm_count

        # 5. Scoreboard + coverage for this cycle.
        self.scoreboard.check_cycle(rec)
        prev = self.record(rec.cycle - 1)
        self.cov.sample_cycle(rec, prev)

    def record(self, cycle: int) -> Optional[CycleRecord]:
        if not self.driver.history:
            return None
        base = self.driver.history[0].cycle
        index = cycle - base
        if 0 <= index < len(self.driver.history):
            return self.driver.history[index]
        return None

    # ------------------------------------------------------------------
    # Cycle driver passthroughs
    # ------------------------------------------------------------------
    @property
    def cycle(self) -> int:
        return self.driver.cycle

    async def step(self, **kwargs) -> CycleRecord:
        return await self.driver.step(**kwargs)

    async def idle(self, cycles: int = 1, **kwargs) -> List[CycleRecord]:
        return await self.driver.idle(cycles, **kwargs)

    def _note_write_timing(self, result: WriteResult, addr: int, data: int, strb: int, prot: int) -> None:
        hist = self.driver.history
        fire = result.fire_cycle
        rec1 = self.record(fire + 1)
        rec2 = self.record(fire + 2)
        if rec1 is not None and rec1.bvalid == 0:
            self.cov.hit("VC-010", "no_bvalid_at_t1")
            self.cov.hit("CX-009", "write_t1_no_bvalid")
        if rec2 is not None and rec2.bvalid == 1:
            self.cov.hit("VC-010", "bvalid_at_t2")
            self.cov.hit("VC-010", "write_side_effect_at_t")
            self.cov.hit("CX-009", "write_t2_bvalid")
        if result.b_cycle is not None:
            after = self.record(result.b_cycle + 1)
            if after is not None and after.awready and after.wready:
                self.cov.hit("VC-010", "ready_at_t3")
        order = (
            "aw_w_same_cycle"
            if result.aw_cycle == result.w_cycle
            else "aw_first"
            if result.aw_cycle < result.w_cycle
            else "w_first"
        )
        bready_one = True
        if result.b_cycle is not None:
            b_rec = self.record(result.b_cycle)
            bready_one = bool(b_rec.bready) if b_rec is not None else True
        self.cov.note_order(order, bready_one)
        observed = result.bresp if result.bresp is not None else result.expected_resp
        self.cov.sample_write(addr, data, strb, prot, observed if observed is not None else OKAY)

    def _note_read_timing(self, result: ReadResult, addr: int, prot: int) -> None:
        self.cov.hit("VC-011", "araddr_capture_at_t")
        rec1 = self.record(result.ar_cycle + 1)
        rec2 = self.record(result.ar_cycle + 2)
        if rec1 is not None:
            if rec1.rvalid == 0:
                self.cov.hit("CX-009", "read_t1_no_rvalid")
            if rec1.rvalid_s1_q and not rec1.rvalid:
                self.cov.hit("VC-011", "rd_valid_only_t1")
        if rec2 is not None and rec2.rvalid == 1:
            self.cov.hit("VC-011", "rvalid_at_t2")
            self.cov.hit("CX-009", "read_t2_rvalid")
        if result.r_cycle is not None:
            after = self.record(result.r_cycle + 1)
            if after is not None and after.arready:
                self.cov.hit("VC-011", "arready_at_t3")
        self.cov.sample_read(addr, prot, result.data if result.data is not None else 0,
                             result.resp if result.resp is not None else OKAY)

    # ------------------------------------------------------------------
    # Whole transactions (instrumented wrappers)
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
        result = await self.driver.write(
            addr,
            data,
            strb=strb,
            prot=prot,
            aw_skew=aw_skew,
            w_skew=w_skew,
            bready=bready,
            rready=rready,
            irq=irq,
            wait_b=wait_b,
            timeout=timeout,
        )
        self._note_write_timing(result, addr, data, strb, prot)
        return result

    async def read(
        self,
        addr: int,
        prot: int = 0,
        rready: DriveValue = 1,
        bready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> ReadResult:
        result = await self.driver.read(
            addr,
            prot=prot,
            rready=rready,
            bready=bready,
            irq=irq,
            timeout=timeout,
        )
        self._note_read_timing(result, addr, prot)
        return result

    async def offer_aw(self, *args, **kwargs) -> CycleRecord:
        return await self.driver.offer_aw(*args, **kwargs)

    async def offer_w(self, *args, **kwargs) -> CycleRecord:
        return await self.driver.offer_w(*args, **kwargs)

    async def offer_ar(self, *args, **kwargs) -> CycleRecord:
        return await self.driver.offer_ar(*args, **kwargs)

    async def wait_b(self, *args, **kwargs) -> CycleRecord:
        return await self.driver.wait_b(*args, **kwargs)

    async def wait_r(self, *args, **kwargs) -> CycleRecord:
        return await self.driver.wait_r(*args, **kwargs)

    async def wait_b_and_r(
        self,
        bready: DriveValue = 1,
        rready: DriveValue = 1,
        irq: DriveValue = 0,
        timeout: int = 64,
    ) -> List[CycleRecord]:
        """Step until both a B and an R handshake have been observed."""
        records: List[CycleRecord] = []
        b_done = r_done = False
        for _ in range(timeout):
            current = self.cycle
            rec = await self.step(
                bready=resolve(bready, current),
                rready=resolve(rready, current),
                irq=resolve(irq, current),
            )
            records.append(rec)
            b_done = b_done or rec.b_hs
            r_done = r_done or rec.r_hs
            if b_done and r_done:
                return records
        raise TimeoutError(
            f"B/R handshakes did not both occur in {timeout} cycles "
            f"(B={b_done}, R={r_done})"
        )

    # ------------------------------------------------------------------
    # Register/state checks
    # ------------------------------------------------------------------
    async def check_reset_values(self) -> None:
        for name, offset in REG_OFFSETS.items():
            result = await self.read(offset)
            expected = RESET_VALUES[name]
            if result.data != expected or result.resp != OKAY:
                raise AssertionError(
                    f"reset read {name} (0x{offset:03x}): "
                    f"expected data=0x{expected:08x} resp={OKAY}, "
                    f"got data=0x{(result.data or 0):08x} resp={result.resp}"
                )
            if result.expected_data != expected:
                raise AssertionError(
                    f"model reset value for {name} is 0x{(result.expected_data or 0):08x}, "
                    f"spec says 0x{expected:08x}"
                )
            self.cov.hit("VC-001", f"reset_{name.lower()}")

    async def check_all_regs(self) -> Dict[str, int]:
        observed: Dict[str, int] = {}
        for name, offset in REG_OFFSETS.items():
            result = await self.read(offset)
            if result.data != result.expected_data or result.resp != result.expected_resp:
                raise AssertionError(
                    f"state check {name}: expected data=0x{(result.expected_data or 0):08x} "
                    f"resp={result.expected_resp}, got data=0x{(result.data or 0):08x} "
                    f"resp={result.resp}"
                )
            observed[name] = int(result.data or 0)
        return observed

    async def snapshot_state(self) -> Dict[str, int]:
        """Read all eight registers and return the full architectural snapshot."""
        snapshot = await self.check_all_regs()
        rec = self.record(self.cycle - 1)
        snapshot["IRQ_O"] = int(rec.irq_o) if rec is not None else int(self.dut.irq_o.value)
        return snapshot

    async def wait_cycles(self, cycles: int, **kwargs) -> List[CycleRecord]:
        return await self.driver.idle(cycles, **kwargs)

    def irq_o(self) -> int:
        rec = self.record(self.cycle - 1)
        if rec is not None:
            return int(rec.irq_o)
        return int(self.dut.irq_o.value)

    @staticmethod
    def resolve(value: DriveValue, cycle: int) -> int:
        return resolve(value, cycle)
