#!/usr/bin/env python3
"""S2 architecture performance/resource model for AXI_LITE_REGFILE.

Scope
-----
This is a spreadsheet-grade architecture model, not RTL. It estimates:

* AXI4-Lite write/read channel throughput and latency under the frozen
  two-cycle response contract and a compliant single-outstanding master.
* The required AW/W capture buffer depth (1 entry each) and the fixed
  two-stage response pipelines.
* First-order FF/LUT4 resource estimates for architecture options A/B/C.
* A weighted option score and the conditions under which A or C would win.

Units and assumptions
---------------------
* Time is measured in aclk cycles; throughput in transactions/cycle.
* One write and one read may be outstanding concurrently; no bursts or IDs.
* Write response latency is fixed at two cycles: T side effect, BVALID T+2.
* Read address is captured at T, data is sampled at T+1, RVALID is T+2.
* Every channel takes about 3 cycles per transaction with 1 outstanding:
  a response handshake at T+2 and the next request accepted at T+3.
* reg_block always accepts a request (wr_ready = rd_ready = 1).
* Area estimates are pre-synthesis, 4-input-LUT equivalent, and have roughly
  +/-20% uncertainty. Module boundaries may be flattened by synthesis.
* There is no clock-frequency target (S1 assumption A13).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import random
import unittest


WRITE_LATENCY = 2
READ_LATENCY = 2
TXN_CYCLES = 3
AGGREGATE_THROUGHPUT = 2.0 / 3.0


@dataclass(frozen=True)
class Option:
    """Architecture option resource/verification estimate."""

    label: str
    ff: int
    lut4: int
    comb_levels: int
    formal_props: int
    verif_effort: float
    verif_score: int
    cdc_score: int
    area_score: int
    reuse_score: int
    risk_score: int


# Baseline point estimates after the 2-cycle pipeline revision.
# Scores are 1..5, higher is better.
# - verif_score: ease of block-level formal + debug
# - cdc_score:   CDC structural reviewability
# - area_score:  area efficiency (A is the baseline)
# - reuse_score: reusable sub-block value
# - risk_score:  integration risk (higher means lower risk)
OPTIONS: dict[str, Option] = {
    "A": Option(
        label="A monolithic axi_lite_regfile with two-stage pipelines",
        ff=199,
        lut4=320,
        comb_levels=4,
        formal_props=38,
        verif_effort=1.15,
        verif_score=2,
        cdc_score=2,
        area_score=5,
        reuse_score=1,
        risk_score=3,
    ),
    "B": Option(
        label="B axi_lite_slave + reg_block + sync2_ff + reset_sync",
        ff=201,
        lut4=340,
        comb_levels=4,
        formal_props=43,
        verif_effort=1.00,
        verif_score=5,
        cdc_score=5,
        area_score=3,
        reuse_score=4,
        risk_score=4,
    ),
    "C": Option(
        label="C fine-grained decoder/response/IRQ/register split",
        ff=211,
        lut4=380,
        comb_levels=5,
        formal_props=56,
        verif_effort=1.35,
        verif_score=3,
        cdc_score=4,
        area_score=2,
        reuse_score=5,
        risk_score=2,
    ),
}

WEIGHTS: dict[str, float] = {
    "verif": 0.30,
    "cdc": 0.20,
    "area": 0.15,
    "reuse": 0.15,
    "risk": 0.20,
}

SCORE_FIELD = {
    "verif": "verif_score",
    "cdc": "cdc_score",
    "area": "area_score",
    "reuse": "reuse_score",
    "risk": "risk_score",
}


@dataclass
class WriteResult:
    completed: int
    cycles: int
    throughput: float
    latency_min: int
    latency_max: int
    latency_mean: float
    max_aw_pending: int
    max_w_pending: int


@dataclass
class ReadResult:
    completed: int
    cycles: int
    throughput: float
    latency_min: int
    latency_max: int
    latency_mean: float


def simulate_write_channel(
    n_writes: int, bready_prob: float = 1.0, seed: int = 1
) -> WriteResult:
    """Cycle-level write channel with the fixed two-stage B response pipeline.

    Timeline for one transaction:
      T:    AW/W later handshake, register side effect, wr_resp.
      T+1:  bresp_d1_q/bvalid_d1_q hold the first response stage.
      T+2:  bresp_q/bvalid_q present BVALID; B handshake if BREADY.
      T+3:  the channel is free for the next request (bready=1 case).

    A single wr_busy flag covers T through the B handshake so that the next
    AW/W request cannot be accepted before T+3.
    """

    if not 0.0 <= bready_prob <= 1.0:
        raise ValueError("bready_prob must be in [0, 1]")

    rng = random.Random(seed)
    aw_queue = deque(range(n_writes))
    w_queue = deque(range(n_writes))
    aw_cycle: dict[int, int] = {}
    w_cycle: dict[int, int] = {}

    aw_pending = False
    w_pending = False
    aw_pending_id: int | None = None
    w_pending_id: int | None = None
    wr_busy = False
    bvalid_d1 = False
    bvalid = False
    b_later: int | None = None

    cycles = 0
    completed = 0
    latencies: list[int] = []
    max_aw_pending = 0
    max_w_pending = 0
    guard = 20 * n_writes + 100

    while completed < n_writes and cycles < guard:
        awready = (not aw_pending) and (not wr_busy)
        wready = (not w_pending) and (not wr_busy)
        awvalid = bool(aw_queue)
        wvalid = bool(w_queue)
        aw_hs = awvalid and awready
        w_hs = wvalid and wready

        wr_valid = (
            (aw_pending and w_hs)
            or (w_pending and aw_hs)
            or (aw_hs and w_hs)
        )

        bready = rng.random() < bready_prob
        b_hs = bvalid and bready

        aw_id = aw_queue[0] if aw_hs else None
        w_id = w_queue[0] if w_hs else None

        if wr_valid:
            if aw_pending:
                txn = aw_pending_id
            elif w_pending:
                txn = w_pending_id
            else:
                txn = aw_id
            assert txn is not None
            later = max(aw_cycle.get(txn, cycles), w_cycle.get(txn, cycles))
        else:
            txn = None
            later = None

        if b_hs:
            completed += 1
            assert b_later is not None
            latencies.append(cycles - b_later)

        if aw_hs:
            popped = aw_queue.popleft()
            assert popped == aw_id
            aw_cycle[aw_id] = cycles
            assert not aw_pending, "AW accepted while AW is already pending"

        if w_hs:
            popped = w_queue.popleft()
            assert popped == w_id
            w_cycle[w_id] = cycles
            assert not w_pending, "W accepted while W is already pending"

        if wr_valid:
            if aw_pending:
                assert w_id == aw_pending_id
            elif w_pending:
                assert aw_id == w_pending_id
            else:
                assert aw_id == w_id

        if wr_valid:
            aw_pending_next = False
            w_pending_next = False
            aw_pending_id_next = None
            w_pending_id_next = None
            wr_busy_next = True
            bvalid_d1_next = True
            bvalid_next = False
            b_later_next = later
        else:
            aw_pending_next = aw_pending or aw_hs
            w_pending_next = w_pending or w_hs
            aw_pending_id_next = aw_pending_id
            w_pending_id_next = w_pending_id
            if aw_hs:
                aw_pending_id_next = aw_id
            if w_hs:
                w_pending_id_next = w_id

            wr_busy_next = wr_busy and not b_hs
            bvalid_d1_next = False
            bvalid_next = bvalid_d1 or (bvalid and not bready)

            if bvalid_d1:
                b_later_next = b_later
            elif bvalid and not bready:
                b_later_next = b_later
            else:
                b_later_next = None

        aw_pending = aw_pending_next
        w_pending = w_pending_next
        aw_pending_id = aw_pending_id_next
        w_pending_id = w_pending_id_next
        wr_busy = wr_busy_next
        bvalid_d1 = bvalid_d1_next
        bvalid = bvalid_next
        b_later = b_later_next

        max_aw_pending = max(max_aw_pending, int(aw_pending))
        max_w_pending = max(max_w_pending, int(w_pending))
        cycles += 1

    assert completed == n_writes, "write channel did not complete all requests"
    assert latencies, "no write responses completed"
    return WriteResult(
        completed=completed,
        cycles=cycles,
        throughput=completed / cycles,
        latency_min=min(latencies),
        latency_max=max(latencies),
        latency_mean=sum(latencies) / len(latencies),
        max_aw_pending=max_aw_pending,
        max_w_pending=max_w_pending,
    )


def simulate_read_channel(
    n_reads: int, rready_prob: float = 1.0, seed: int = 1
) -> ReadResult:
    """Cycle-level read channel with the fixed two-stage R response pipeline.

    Timeline for one transaction:
      T:    AR handshake; capture araddr_q.
      T+1:  reg_block read data from araddr_q is the combinational rdata_s1
            stage-1 sample; the explicit output flop rdata_q captures it.
      T+2:  rdata_q/rresp_q/rvalid_q present RVALID; R handshake if RREADY.
      T+3:  the channel is free for the next AR (rready=1 case).

    A single rd_busy flag covers T through the R handshake so that the next
    AR cannot be accepted before T+3.
    """

    if not 0.0 <= rready_prob <= 1.0:
        raise ValueError("rready_prob must be in [0, 1]")

    rng = random.Random(seed)
    ar_queue = deque(range(n_reads))
    rd_busy = False
    rvalid_s1 = False
    rvalid = False
    ar_cycle: int | None = None

    cycles = 0
    completed = 0
    latencies: list[int] = []
    guard = 20 * n_reads + 100

    while completed < n_reads and cycles < guard:
        arready = not rd_busy
        arvalid = bool(ar_queue)
        ar_hs = arvalid and arready
        rready = rng.random() < rready_prob
        r_hs = rvalid and rready

        if ar_hs:
            popped = ar_queue.popleft()
            assert popped is not None
            ar_cycle = cycles

        if r_hs:
            completed += 1
            assert ar_cycle is not None
            latencies.append(cycles - ar_cycle)

        if ar_hs:
            rd_busy_next = True
            rvalid_s1_next = True
            rvalid_next = False
        else:
            rd_busy_next = rd_busy and not r_hs
            rvalid_s1_next = False
            rvalid_next = rvalid_s1 or (rvalid and not rready)

        rd_busy = rd_busy_next
        rvalid_s1 = rvalid_s1_next
        rvalid = rvalid_next
        cycles += 1

    assert completed == n_reads, "read channel did not complete all requests"
    assert latencies, "no read responses completed"
    return ReadResult(
        completed=completed,
        cycles=cycles,
        throughput=completed / cycles,
        latency_min=min(latencies),
        latency_max=max(latencies),
        latency_mean=sum(latencies) / len(latencies),
    )


def write_skew_throughput(skew_cycles: int) -> float:
    """Master-limited write throughput with a fixed AW-to-W skew.

    The master starts the next write only after the previous B response.
    With a two-cycle response and a next request accepted at T+3, a fixed
    AW-to-W skew s gives a side-effect spacing of s+3:
    throughput = 1 / (s + 3).
    """

    if skew_cycles < 0:
        raise ValueError("skew_cycles must be >= 0")
    return 1.0 / (skew_cycles + 3)


def expected_backpressure_throughput(ready_prob: float) -> float:
    """Steady-state per-channel throughput under geometric READY backpressure.

    A channel takes 3 cycles when READY is always high. With READY probability
    p, the expected additional wait at the response cycle is (1-p)/p, so the
    throughput is p / (1 + 2p).
    """

    if not 0.0 <= ready_prob <= 1.0:
        raise ValueError("ready_prob must be in [0, 1]")
    if ready_prob == 0.0:
        return 0.0
    return ready_prob / (1.0 + 2.0 * ready_prob)


def weighted_score(option: Option, weights: dict[str, float]) -> float:
    """Weighted score; weights are expected to sum to 1.0."""

    return sum(
        weights[key] * getattr(option, field)
        for key, field in SCORE_FIELD.items()
    )


def option_scores(weights: dict[str, float] | None = None) -> dict[str, float]:
    active = WEIGHTS if weights is None else weights
    return {key: weighted_score(opt, active) for key, opt in OPTIONS.items()}


def area_overhead(option_key: str, baseline_key: str = "A") -> float:
    base = OPTIONS[baseline_key]
    opt = OPTIONS[option_key]
    return opt.lut4 / base.lut4 - 1.0


class PerfModelTest(unittest.TestCase):
    def test_timing_constants(self) -> None:
        self.assertEqual(WRITE_LATENCY, 2)
        self.assertEqual(READ_LATENCY, 2)
        self.assertEqual(TXN_CYCLES, 3)
        self.assertAlmostEqual(AGGREGATE_THROUGHPUT, 2.0 / 3.0, places=6)

    def test_write_throughput(self) -> None:
        result = simulate_write_channel(1000, bready_prob=1.0, seed=1)
        self.assertEqual(result.completed, 1000)
        self.assertAlmostEqual(result.throughput, 1.0 / 3.0, delta=0.01)
        self.assertEqual(result.latency_min, 2)
        self.assertEqual(result.latency_max, 2)
        self.assertLessEqual(result.max_aw_pending, 1)
        self.assertLessEqual(result.max_w_pending, 1)

    def test_read_throughput(self) -> None:
        result = simulate_read_channel(1000, rready_prob=1.0, seed=1)
        self.assertEqual(result.completed, 1000)
        self.assertAlmostEqual(result.throughput, 1.0 / 3.0, delta=0.01)
        self.assertEqual(result.latency_min, 2)
        self.assertEqual(result.latency_max, 2)

    def test_combined_throughput(self) -> None:
        write = simulate_write_channel(1000, bready_prob=1.0, seed=1)
        read = simulate_read_channel(1000, rready_prob=1.0, seed=2)
        total_cycles = max(write.cycles, read.cycles)
        aggregate = (write.completed + read.completed) / total_cycles
        self.assertAlmostEqual(aggregate, 2.0 / 3.0, delta=0.02)

    def test_backpressure_matches_hand_calculation(self) -> None:
        for prob in (0.2, 0.5, 0.8):
            write = simulate_write_channel(2000, bready_prob=prob, seed=42)
            expected = expected_backpressure_throughput(prob)
            self.assertAlmostEqual(write.throughput, expected, delta=0.02)
            read = simulate_read_channel(2000, rready_prob=prob, seed=43)
            self.assertAlmostEqual(read.throughput, expected, delta=0.02)

    def test_aw_w_skew_is_master_limited(self) -> None:
        self.assertAlmostEqual(write_skew_throughput(0), 1.0 / 3.0, places=6)
        self.assertAlmostEqual(write_skew_throughput(1), 1.0 / 4.0, places=6)
        self.assertAlmostEqual(write_skew_throughput(4), 1.0 / 7.0, places=6)

    def test_area_order_and_overhead(self) -> None:
        self.assertLess(OPTIONS["A"].ff, OPTIONS["B"].ff)
        self.assertLess(OPTIONS["B"].ff, OPTIONS["C"].ff)
        self.assertLess(OPTIONS["A"].lut4, OPTIONS["B"].lut4)
        self.assertLess(OPTIONS["B"].lut4, OPTIONS["C"].lut4)
        self.assertLess(area_overhead("B"), 0.15)
        self.assertGreater(area_overhead("C"), 0.15)

    def test_score_condition(self) -> None:
        baseline = option_scores()
        self.assertEqual(max(baseline, key=baseline.get), "B")

        area_only = option_scores(
            {"verif": 0.0, "cdc": 0.0, "area": 1.0, "reuse": 0.0, "risk": 0.0}
        )
        self.assertEqual(max(area_only, key=area_only.get), "A")

        reuse_only = option_scores(
            {"verif": 0.0, "cdc": 0.0, "area": 0.0, "reuse": 1.0, "risk": 0.0}
        )
        self.assertEqual(max(reuse_only, key=reuse_only.get), "C")


def selftest() -> None:
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(PerfModelTest)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful():
        raise SystemExit(1)
    print("PASS")


if __name__ == "__main__":
    selftest()
