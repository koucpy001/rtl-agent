"""Transaction scoreboard for AXI_LITE_REGFILE.

The expected B/R transactions are produced by the S1 reference model at the
same aclk edge where the RTL commits the side effect / samples the read data.
This module holds the expected transactions and checks them against the
observed cycle records:

  * a write that fires at cycle T must show BVALID at T+2 with the model
    response, must be 0 at T+1, and must not reappear after the handshake;
  * a read whose AR handshake is at cycle T must show RVALID at T+2 with the
    model data, must be 0 at T+1, and must hold the payload while stalled;
  * every response must have a matching request (no orphan response) and every
    request must get exactly one response (no duplicate, no lost response).

The scoreboard does not read DUT internals to decide what to expect.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

OKAY = 0
SLVERR = 2
DECERR = 3


@dataclass
class PendingWrite:
    fire_cycle: int
    addr: int
    data: int
    strb: int
    resp: int


@dataclass
class PendingRead:
    ar_cycle: int
    addr: int
    data: Optional[int] = None
    resp: Optional[int] = None


class Scoreboard:
    def __init__(self, coverage=None) -> None:
        self.coverage = coverage
        self.pending_writes: list[PendingWrite] = []
        self.pending_reads: list[PendingRead] = []
        self.accepted_writes = 0
        self.accepted_reads = 0
        self.b_handshakes = 0
        self.r_handshakes = 0
        self.b_stall_cycles = 0
        self.r_stall_cycles = 0
        self.b_stall_run = 0
        self.r_stall_run = 0
        self.b_ready_kind: Optional[str] = None
        self.r_ready_kind: Optional[str] = None
        self.orphan_b = False
        self.orphan_r = False
        self.errors: list[str] = []
        self._last_read_expected: tuple[Optional[int], Optional[int]] = (None, None)
        self._last_write_expected: Optional[int] = None

    # ------------------------------------------------------------------
    # Bookkeeping
    # ------------------------------------------------------------------
    def reset(self) -> None:
        self.pending_writes.clear()
        self.pending_reads.clear()
        self.accepted_writes = 0
        self.accepted_reads = 0
        self.b_handshakes = 0
        self.r_handshakes = 0
        self.b_stall_cycles = 0
        self.r_stall_cycles = 0
        self.b_stall_run = 0
        self.r_stall_run = 0
        self.b_ready_kind = None
        self.r_ready_kind = None
        self.orphan_b = False
        self.orphan_r = False
        self.errors.clear()
        self._last_read_expected = (None, None)
        self._last_write_expected = None

    def clear_in_flight(self) -> None:
        """Drop expectations for transactions aborted by reset (F-006)."""
        self.accepted_writes -= len(self.pending_writes)
        self.accepted_reads -= len(self.pending_reads)
        self.pending_writes.clear()
        self.pending_reads.clear()
        self._last_read_expected = (None, None)
        self._last_write_expected = None
        self.b_stall_run = 0
        self.r_stall_run = 0

    def expect_write(self, fire_cycle: int, addr: int, data: int, strb: int, resp: int) -> None:
        self.pending_writes.append(
            PendingWrite(
                fire_cycle=fire_cycle,
                addr=addr & 0xFFF,
                data=data & 0xFFFF_FFFF,
                strb=strb & 0xF,
                resp=resp & 0x3,
            )
        )
        self.accepted_writes += 1
        self._last_write_expected = resp & 0x3

    def expect_read(self, ar_cycle: int, addr: int) -> None:
        self.pending_reads.append(PendingRead(ar_cycle=ar_cycle, addr=addr & 0xFFF))
        self.accepted_reads += 1

    def fill_read(self, ar_cycle: int, addr: int, data: int, resp: int) -> None:
        for pending in self.pending_reads:
            if pending.ar_cycle == ar_cycle and pending.addr == (addr & 0xFFF):
                pending.data = data & 0xFFFF_FFFF
                pending.resp = resp & 0x3
                self._last_read_expected = (pending.data, pending.resp)
                return
        raise AssertionError(
            f"model read at AR cycle {ar_cycle} for 0x{addr:03x} has no pending read"
        )

    def last_write_expected_resp(self) -> Optional[int]:
        return self._last_write_expected

    def last_read_expected(self) -> tuple[Optional[int], Optional[int]]:
        return self._last_read_expected

    # ------------------------------------------------------------------
    # Per-cycle checking
    # ------------------------------------------------------------------
    def _fail(self, rec, message: str) -> None:
        detail = f"{message} | {rec.describe()}"
        self.errors.append(detail)
        raise AssertionError(detail)

    def check_cycle(self, rec) -> None:
        self._check_write_response(rec)
        self._check_read_response(rec)
        self._check_encodings(rec)
        if self.coverage is not None:
            self.coverage.sample_scoreboard(rec, self)

    def _check_write_response(self, rec) -> None:
        if rec.bvalid:
            if not self.pending_writes:
                self.orphan_b = True
                self._fail(rec, "BVALID observed with no accepted write (orphan B response)")
            pending = self.pending_writes[0]
            if rec.cycle < pending.fire_cycle + 2:
                self._fail(
                    rec,
                    "BVALID arrived before T+2 "
                    f"(fire cycle {pending.fire_cycle}, expected {pending.fire_cycle + 2})",
                )
            if rec.bresp != pending.resp:
                self._fail(
                    rec,
                    f"BRESP mismatch for write 0x{pending.addr:03x}: "
                    f"expected {pending.resp}, got {rec.bresp}",
                )
            if rec.bready:
                if rec.cycle != pending.fire_cycle + 2:
                    # A stalled B must be handshaked in the first T+2 cycle;
                    # later handshakes are legal only after observed stalls.
                    if rec.cycle > pending.fire_cycle + 2 and self.b_stall_run == 0:
                        self._fail(rec, "B handshake delayed without an observed stall")
                self.pending_writes.pop(0)
                self.b_handshakes += 1
                self.b_stall_run = 0
                if self.coverage is not None:
                    if rec.cycle == pending.fire_cycle + 2:
                        self.coverage.hit("CX-003", "b_ready_at_t2")
                    else:
                        self.coverage.hit("CX-003", "b_ready_late")
            else:
                self.b_stall_cycles += 1
                self.b_stall_run += 1
                if self.coverage is not None:
                    self.coverage.hit("VC-007", "b_stall_1_cycle")
                    if self.b_stall_run > 1:
                        self.coverage.hit("VC-007", "b_stall_multi_cycle")
        else:
            if self.pending_writes:
                pending = self.pending_writes[0]
                if rec.cycle >= pending.fire_cycle + 2:
                    self._fail(
                        rec,
                        "BVALID missing at T+2 "
                        f"(fire cycle {pending.fire_cycle}, expected {pending.fire_cycle + 2})",
                    )

    def _check_read_response(self, rec) -> None:
        if rec.rvalid:
            if not self.pending_reads:
                self.orphan_r = True
                self._fail(rec, "RVALID observed with no accepted read (orphan R response)")
            pending = self.pending_reads[0]
            if rec.cycle < pending.ar_cycle + 2:
                self._fail(
                    rec,
                    "RVALID arrived before T+2 "
                    f"(AR cycle {pending.ar_cycle}, expected {pending.ar_cycle + 2})",
                )
            if pending.data is None:
                self._fail(rec, "RVALID before the model read data was sampled")
            if rec.rdata != pending.data or rec.rresp != pending.resp:
                self._fail(
                    rec,
                    f"R payload mismatch for read 0x{pending.addr:03x}: "
                    f"expected data=0x{pending.data:08x} resp={pending.resp}, "
                    f"got data=0x{rec.rdata:08x} resp={rec.rresp}",
                )
            if rec.rready:
                if rec.cycle > pending.ar_cycle + 2 and self.r_stall_run == 0:
                    self._fail(rec, "R handshake delayed without an observed stall")
                self.pending_reads.pop(0)
                self.r_handshakes += 1
                self.r_stall_run = 0
                if self.coverage is not None:
                    if rec.cycle == pending.ar_cycle + 2:
                        self.coverage.hit("CX-003", "r_ready_at_t2")
                    else:
                        self.coverage.hit("CX-003", "r_ready_late")
            else:
                self.r_stall_cycles += 1
                self.r_stall_run += 1
                if self.coverage is not None:
                    self.coverage.hit("VC-007", "r_stall_1_cycle")
                    if self.r_stall_run > 1:
                        self.coverage.hit("VC-007", "r_stall_multi_cycle")
        else:
            if self.pending_reads:
                pending = self.pending_reads[0]
                if rec.cycle >= pending.ar_cycle + 2:
                    self._fail(
                        rec,
                        "RVALID missing at T+2 "
                        f"(AR cycle {pending.ar_cycle}, expected {pending.ar_cycle + 2})",
                    )

    def _check_encodings(self, rec) -> None:
        if rec.bvalid:
            if rec.bresp == 1:
                self._fail(rec, "BRESP drove the reserved encoding 2'b01")
            if rec.bresp not in (OKAY, SLVERR, DECERR):
                self._fail(rec, f"BRESP is not OKAY/SLVERR/DECERR: {rec.bresp}")
        if rec.rvalid:
            if rec.rresp not in (OKAY, DECERR):
                self._fail(rec, f"RRESP must be OKAY or DECERR only, got {rec.rresp}")

    # ------------------------------------------------------------------
    # End of test
    # ------------------------------------------------------------------
    def finish(self, coverage=None) -> None:
        if self.pending_writes:
            pending = self.pending_writes[0]
            raise AssertionError(
                "test ended with an outstanding write response: "
                f"addr=0x{pending.addr:03x} fire_cycle={pending.fire_cycle}"
            )
        if self.pending_reads:
            pending = self.pending_reads[0]
            raise AssertionError(
                "test ended with an outstanding read response: "
                f"addr=0x{pending.addr:03x} ar_cycle={pending.ar_cycle}"
            )
        if self.accepted_writes != self.b_handshakes:
            raise AssertionError(
                f"write response count mismatch: accepted={self.accepted_writes} "
                f"B handshakes={self.b_handshakes}"
            )
        if self.accepted_reads != self.r_handshakes:
            raise AssertionError(
                f"read response count mismatch: accepted={self.accepted_reads} "
                f"R handshakes={self.r_handshakes}"
            )
        cov = coverage if coverage is not None else self.coverage
        if cov is not None:
            cov.hit("VC-008", "exactly_one_b")
            cov.hit("VC-008", "exactly_one_r")
            if not self.orphan_b and not self.orphan_r:
                cov.hit("VC-008", "zero_orphan_response")
