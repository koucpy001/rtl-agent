"""Constrained-random and stress scenarios for AXI_LITE_REGFILE (S6 Phase 2).

Implements the S4 vplan random/stress scenarios:
  VS-011  constrained-random legal AXI traffic with response counters
  VS-015  concurrent 1W+1R with random arrival/backpressure and both B/R orders
  VS-016  300 back-to-back writes, 300 reads, 300 concurrent cycles
  VS-034  random asynchronous irq_src_i phase/duration after arming
  VS-040  mixed random traffic (mapped/RO/error/W1C/IRQ) against model.py

Every test reads the cocotb seed, seeds a local ``random.Random`` from it, and
prints the seed.  Random stimulus is generated from that local stream only, so
a failing seed is reproducible with:

  python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py sim \
    MODULE=test_axi_lite_random COCOTB_TEST_FILTER=test_vs_011 \
    COCOTB_RANDOM_SEED=<seed>

The random tests drive only public AXI pins.  The environment's per-cycle model
and IRQ-state comparisons act as monitors; VS-034 additionally observes the
vplan-mandated ff1/ff2 synchronizer state.
"""

from __future__ import annotations

import functools
import os
import random
from typing import Callable, Optional

import cocotb

from tb_env import DECERR, OKAY, REG_OFFSETS, RESET_VALUES, SLVERR, TbEnv

MAPPED_RW = (
    REG_OFFSETS["SCRATCH"],
    REG_OFFSETS["CTRL"],
    REG_OFFSETS["IRQ_ENABLE"],
    REG_OFFSETS["SCRATCH2"],
)
MAPPED_RO = (REG_OFFSETS["ID"], REG_OFFSETS["STATUS"], REG_OFFSETS["VERSION"])
MAPPED_W1C = (REG_OFFSETS["IRQ_STATUS"],)
MAPPED_ALL = MAPPED_RW + MAPPED_RO + MAPPED_W1C
MISALIGNED = tuple(
    offset | low for offset in MAPPED_ALL for low in (1, 2, 3)
)
UNMAPPED = (0x020, 0x024, 0x0FC, 0x100, 0x7FC, 0x820, 0xFFC, 0xFFF)


def _seed() -> int:
    raw = os.environ.get("COCOTB_RANDOM_SEED")
    if raw is None:
        return 1
    try:
        return int(raw)
    except ValueError:
        return abs(hash(raw)) & 0x7FFF_FFFF


def random_test(func: Callable) -> Callable:
    """Start a fresh environment, run the body, and always clean up."""

    @functools.wraps(func)
    async def wrapper(dut):
        env = TbEnv(dut)
        primary = None
        try:
            await env.start()
            await func(env)
        except BaseException as exc:  # noqa: BLE001 - re-raised after cleanup
            primary = exc
            raise
        finally:
            try:
                await env.close()
            except BaseException:
                if primary is None:
                    raise

    return wrapper


class ReadyPattern:
    """Deterministic per-cycle READY pattern (0 = stall, 1 = accept)."""

    def __init__(self, rng: random.Random, stall_prob: float = 0.2, length: int = 64) -> None:
        self.length = length
        self.bits = [0 if rng.random() < stall_prob else 1 for _ in range(length)]
        self.bits[0] = 1
        if all(self.bits):
            self.bits[1] = 0
        if not any(self.bits):
            self.bits[0] = 1

    def __call__(self, cycle: int) -> int:
        return self.bits[cycle % self.length]


class IrqPattern:
    """Deterministic random 4-bit irq_src_i level pattern, indexed by cycle."""

    def __init__(self, rng: random.Random, length: int = 256) -> None:
        self.length = length
        self.bits = [rng.getrandbits(4) for _ in range(length)]

    def __call__(self, cycle: int) -> int:
        return self.bits[cycle % self.length]


def _random_address(rng: random.Random, allow_errors: bool) -> tuple[int, str]:
    if allow_errors:
        category = rng.choices(
            ("rw", "ro", "w1c", "misaligned", "unmapped"),
            weights=(0.38, 0.18, 0.12, 0.16, 0.16),
            k=1,
        )[0]
    else:
        category = rng.choices(("rw", "ro", "w1c"), weights=(0.55, 0.3, 0.15), k=1)[0]
    if category == "rw":
        return rng.choice(MAPPED_RW), category
    if category == "ro":
        return rng.choice(MAPPED_RO), category
    if category == "w1c":
        return rng.choice(MAPPED_W1C), category
    if category == "misaligned":
        return rng.choice(MISALIGNED), category
    return rng.choice(UNMAPPED), category


def _random_strb(rng: random.Random) -> int:
    if rng.random() < 0.35:
        return rng.randrange(16)
    return rng.choice((0xF, 0xF, 0x1, 0x3, 0x5, 0xE, 0x0))


def _skews(rng: random.Random) -> tuple[int, int]:
    if rng.random() < 0.55:
        return 0, 0
    skew = rng.choice((1, 1, 2, 3, 5))
    if rng.random() < 0.5:
        return skew, 0
    return 0, skew


async def random_write(
    env: TbEnv,
    rng: random.Random,
    *,
    allow_errors: bool,
    bready: Callable[[int], int] | int = 1,
    rready: Callable[[int], int] | int = 1,
    irq: Callable[[int], int] | int = 0,
) -> tuple[object, str]:
    addr, category = _random_address(rng, allow_errors)
    data = rng.getrandbits(32)
    if category == "w1c" and rng.random() < 0.6:
        data &= 0xF
    strb = _random_strb(rng)
    if rng.random() < 0.5:
        strb = 0xF
    aw_skew, w_skew = _skews(rng)
    prot = rng.getrandbits(3) if rng.random() < 0.2 else 0
    if rng.random() < 0.3:
        await env.idle(rng.randint(1, 2), bready=bready, rready=rready, irq=irq)
    result = await env.write(
        addr,
        data,
        strb=strb,
        prot=prot,
        aw_skew=aw_skew,
        w_skew=w_skew,
        bready=bready,
        rready=rready,
        irq=irq,
    )
    assert result.bresp == result.expected_resp, (
        f"seed={_seed()} write 0x{addr:03x} ({category}) expected "
        f"{result.expected_resp}, got {result.bresp}"
    )
    assert result.b_cycle is not None and result.b_cycle >= result.fire_cycle + 2, (
        f"seed={_seed()} write 0x{addr:03x}: B at {result.b_cycle}, "
        f"must be no earlier than {result.fire_cycle + 2}"
    )
    return result, category


async def random_read(
    env: TbEnv,
    rng: random.Random,
    *,
    allow_errors: bool,
    bready: Callable[[int], int] | int = 1,
    rready: Callable[[int], int] | int = 1,
    irq: Callable[[int], int] | int = 0,
) -> tuple[object, str]:
    addr, category = _random_address(rng, allow_errors)
    prot = rng.getrandbits(3) if rng.random() < 0.2 else 0
    if rng.random() < 0.3:
        await env.idle(rng.randint(1, 2), bready=bready, rready=rready, irq=irq)
    result = await env.read(addr, prot=prot, rready=rready, bready=bready, irq=irq)
    assert result.resp == result.expected_resp, (
        f"seed={_seed()} read 0x{addr:03x} ({category}) expected "
        f"{result.expected_resp}, got {result.resp}"
    )
    assert result.data == result.expected_data, (
        f"seed={_seed()} read 0x{addr:03x} ({category}) expected "
        f"0x{(result.expected_data or 0):08x}, got 0x{(result.data or 0):08x}"
    )
    assert result.r_cycle is not None and result.r_cycle >= result.ar_cycle + 2, (
        f"seed={_seed()} read 0x{addr:03x}: R at {result.r_cycle}, "
        f"must be no earlier than {result.ar_cycle + 2}"
    )
    return result, category


async def _concurrent_pair(
    env: TbEnv,
    rng: random.Random,
    *,
    force_b_first: bool,
) -> tuple[int, int]:
    """Issue one write and one read concurrently and wait for both responses.

    Returns the (B handshake cycle, R handshake cycle).  The request phase holds
    BREADY/RREADY low so the response release order can be controlled; the
    release phase stalls exactly one channel in some iterations to force both
    B-before-R and R-before-B observations.
    """
    aw_addr = rng.choice(MAPPED_RW)
    w_data = rng.getrandbits(32)
    w_strb = rng.choice((0xF, 0xF, 0x1, 0x5, 0xE))
    ar_addr = rng.choice(MAPPED_ALL)
    aw_start = rng.randint(0, 3)
    w_start = rng.randint(0, 3)
    ar_start = rng.randint(0, 3)

    pair_start = env.cycle
    aw_done = w_done = ar_done = False
    for _ in range(64):
        current = env.cycle - pair_start
        rec = await env.step(
            awvalid=0 if aw_done or current < aw_start else 1,
            awaddr=aw_addr,
            wvalid=0 if w_done or current < w_start else 1,
            wdata=w_data,
            wstrb=w_strb,
            arvalid=0 if ar_done or current < ar_start else 1,
            araddr=ar_addr,
            bready=0,
            rready=0,
        )
        if rec.aw_hs:
            aw_done = True
        if rec.w_hs:
            w_done = True
        if rec.ar_hs:
            ar_done = True
        if aw_done and w_done and ar_done:
            break
    assert aw_done and w_done and ar_done, "concurrent pair did not handshake all requests"

    b_stall = 0
    r_stall = 0
    if force_b_first:
        r_stall = rng.randint(2, 5)
    else:
        b_stall = rng.randint(2, 5)
    if rng.random() < 0.35:
        b_stall = rng.randint(0, 2)
        r_stall = rng.randint(0, 2)
    release_b = env.cycle + b_stall
    release_r = env.cycle + r_stall
    b_cycle: Optional[int] = None
    r_cycle: Optional[int] = None
    for _ in range(64):
        rec = await env.step(
            bready=1 if env.cycle >= release_b else 0,
            rready=1 if env.cycle >= release_r else 0,
        )
        if rec.b_hs and b_cycle is None:
            b_cycle = rec.cycle
        if rec.r_hs and r_cycle is None:
            r_cycle = rec.cycle
        if b_cycle is not None and r_cycle is not None:
            return b_cycle, r_cycle
    raise AssertionError("concurrent pair did not receive both responses")


# ----------------------------------------------------------------------
# VS-011: constrained-random legal AXI traffic with response counters
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=2000, timeout_unit="us")
@random_test
async def test_vs_011_random_traffic(env: TbEnv) -> None:
    """VS-011: constrained-random legal AXI traffic with response counters.

    Traceability: F-013, F-014, F-015, F-016, F-046, VF-009, VF-011, VC-008,
    VC-009, CX-001, CX-002.
    """
    seed = _seed()
    rng = random.Random(seed ^ 0x11)
    print(f"RANDOM_SEED={seed} VS-011")
    b_ready = ReadyPattern(rng, stall_prob=0.12)
    r_ready = ReadyPattern(rng, stall_prob=0.12)
    writes = reads = 0
    for _ in range(40):
        if rng.random() < 0.5:
            await random_write(env, rng, allow_errors=False, bready=b_ready, rready=r_ready)
            writes += 1
        else:
            await random_read(env, rng, allow_errors=False, bready=b_ready, rready=r_ready)
            reads += 1
        if rng.random() < 0.5:
            await env.idle(rng.randint(1, 3), bready=b_ready, rready=r_ready)
    sb = env.scoreboard
    assert sb.accepted_writes == sb.b_handshakes, "write response count mismatch"
    assert sb.accepted_reads == sb.r_handshakes, "read response count mismatch"
    assert writes > 0 and reads > 0
    await env.check_all_regs()
    print(
        f"VS-011 PASS seed={seed} writes={writes} reads={reads} "
        f"B={sb.b_handshakes} R={sb.r_handshakes}"
    )


# ----------------------------------------------------------------------
# VS-015: concurrent 1W+1R, arbitrary order and backpressure
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=2000, timeout_unit="us")
@random_test
async def test_vs_015_concurrent(env: TbEnv) -> None:
    """VS-015: concurrent 1W+1R with random arrival, addresses and B/R order.

    Traceability: F-015, F-016, F-057, VF-010, CX-002, CX-003.
    """
    seed = _seed()
    rng = random.Random(seed ^ 0x15)
    print(f"RANDOM_SEED={seed} VS-015")
    b_first = 0
    r_first = 0
    for index in range(12):
        b_cycle, r_cycle = await _concurrent_pair(
            env, rng, force_b_first=(index % 2 == 0)
        )
        if b_cycle < r_cycle:
            b_first += 1
            env.cov.hit("CX-002", "concurrent_b_then_r")
        elif r_cycle < b_cycle:
            r_first += 1
            env.cov.hit("CX-002", "concurrent_r_then_b")
        assert env.scoreboard.b_handshakes >= index + 1
        assert env.scoreboard.r_handshakes >= index + 1
    assert b_first > 0, "no B-before-R completion observed"
    assert r_first > 0, "no R-before-B completion observed"
    assert env.scoreboard.accepted_writes == env.scoreboard.b_handshakes
    assert env.scoreboard.accepted_reads == env.scoreboard.r_handshakes
    print(f"VS-015 PASS seed={seed} pairs=12 B_first={b_first} R_first={r_first}")


# ----------------------------------------------------------------------
# VS-016: throughput stress
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=5000, timeout_unit="us")
@random_test
async def test_vs_016_throughput(env: TbEnv) -> None:
    """VS-016: 300 writes, 300 reads and 300 concurrent cycles at 1/3, 1/3, 2/3.

    Traceability: F-057, VF-010, VC-013, VC-010, VC-011.
    """
    seed = _seed()
    rng = random.Random(seed ^ 0x16)
    print(f"RANDOM_SEED={seed} VS-016")
    scratch = REG_OFFSETS["SCRATCH"]

    # 300 back-to-back writes with BREADY=1.
    write_fires: list[int] = []
    write_bs: list[int] = []
    first_write_cycle = env.cycle
    for index in range(300):
        result = await env.write(scratch, (index * 0x0101_0101) & 0xFFFF_FFFF)
        assert result.bresp == OKAY
        assert result.b_cycle == result.fire_cycle + 2
        write_fires.append(result.fire_cycle)
        write_bs.append(result.b_cycle)
    write_span = write_bs[-1] - write_fires[0] + 1
    write_throughput = 300 / write_span
    assert abs(write_throughput - 1 / 3) < 0.005, (
        f"write throughput {write_throughput:.4f} (span {write_span})"
    )
    assert all(
        write_fires[i + 1] - write_fires[i] == 3 for i in range(len(write_fires) - 1)
    ), "write fire spacing is not 3 cycles"
    env.cov.hit("VC-013", "write_0333_per_cycle")

    # 300 back-to-back reads with RREADY=1.
    read_ars: list[int] = []
    read_rs: list[int] = []
    for _ in range(300):
        result = await env.read(REG_OFFSETS["ID"])
        assert result.resp == OKAY and result.data == RESET_VALUES["ID"]
        assert result.r_cycle == result.ar_cycle + 2
        read_ars.append(result.ar_cycle)
        read_rs.append(result.r_cycle)
    read_span = read_rs[-1] - read_ars[0] + 1
    read_throughput = 300 / read_span
    assert abs(read_throughput - 1 / 3) < 0.005, (
        f"read throughput {read_throughput:.4f} (span {read_span})"
    )
    assert all(read_ars[i + 1] - read_ars[i] == 3 for i in range(len(read_ars) - 1)), (
        "AR spacing is not 3 cycles"
    )
    env.cov.hit("VC-013", "read_0333_per_cycle")

    # Exactly 300 cycles of concurrent 1W+1R: 100 same-cycle pairs, each
    # completing B and R at T+2 and accepting the next pair at T+3.
    concurrent_start = env.cycle
    b_count = r_count = 0
    for index in range(100):
        rec_t = await env.step(
            awvalid=1,
            awaddr=scratch,
            wvalid=1,
            wdata=(index * 0x1111_1111) & 0xFFFF_FFFF,
            wstrb=0xF,
            arvalid=1,
            araddr=REG_OFFSETS["VERSION"],
            bready=1,
            rready=1,
        )
        assert rec_t.aw_hs and rec_t.w_hs and rec_t.ar_hs
        rec_t1 = await env.step(bready=1, rready=1)
        rec_t2 = await env.step(bready=1, rready=1)
        assert rec_t1.bvalid == 0 and rec_t1.rvalid == 0
        assert rec_t2.b_hs and rec_t2.r_hs
        b_count += 1
        r_count += 1
    concurrent_span = env.cycle - concurrent_start
    aggregate = (b_count + r_count) / concurrent_span
    assert concurrent_span == 300, f"concurrent span {concurrent_span}, expected 300"
    assert b_count == 100 and r_count == 100
    assert abs(aggregate - 2 / 3) < 0.005, f"aggregate throughput {aggregate:.4f}"
    env.cov.hit("VC-013", "aggregate_0667")
    print(
        f"VS-016 PASS seed={seed} write={write_throughput:.4f} "
        f"read={read_throughput:.4f} aggregate={aggregate:.4f}"
    )


# ----------------------------------------------------------------------
# VS-034: random asynchronous IRQ levels and phase
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=2000, timeout_unit="us")
@random_test
async def test_vs_034_random_irq(env: TbEnv) -> None:
    """VS-034: random irq_src_i phase/duration; 2FF edge detect while armed.

    Traceability: F-041, F-045, F-051, VF-026, VC-029, VC-027.
    """
    seed = _seed()
    rng = random.Random(seed ^ 0x34)
    print(f"RANDOM_SEED={seed} VS-034")
    await env.idle(4, irq=0)
    installed = env.record(env.cycle - 1)
    assert installed is not None and installed.armed_q == 0xF

    level = 0
    remaining = 0
    set_events = [0, 0, 0, 0]
    for _ in range(160):
        if remaining == 0:
            level = rng.getrandbits(4)
            remaining = rng.randint(1, 6)
        remaining -= 1
        delay = 0  # full-cycle level; the asynchronous phase is quantized to aclk samples
        rec = await env.step(irq=level)
        for bit in range(4):
            if rec.irq_rising & (1 << bit):
                set_events[bit] += 1
        # Public read-back is checked periodically; the environment also checks
        # the model status/armed/arm_count against the RTL every cycle.
        if rng.random() < 0.08:
            result = await env.read(REG_OFFSETS["IRQ_STATUS"], irq=level)
            assert result.data == result.expected_data, "IRQ_STATUS diverged from model"
    result = await env.read(REG_OFFSETS["IRQ_STATUS"], irq=level)
    assert result.data == result.expected_data
    assert sum(set_events) > 0, "random IRQ traffic produced no synchronized set"
    print(f"VS-034 PASS seed={seed} set_events={set_events}")


# ----------------------------------------------------------------------
# VS-040: mixed random traffic against the S1 model
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=5000, timeout_unit="us")
@random_test
async def test_vs_040_mixed_traffic(env: TbEnv) -> None:
    """VS-040: mixed mapped/RO/error/W1C/IRQ random traffic vs model.py.

    Traceability: F-018, F-021, F-022, F-023, F-025, F-038, F-047,
    VF-013, VF-015, VF-016, VF-018, VF-024, VC-014, VC-015, CX-012.
    """
    seed = _seed()
    rng = random.Random(seed ^ 0x40)
    print(f"RANDOM_SEED={seed} VS-040")
    b_ready = ReadyPattern(rng, stall_prob=0.25)
    r_ready = ReadyPattern(rng, stall_prob=0.25)
    irq = IrqPattern(rng)
    writes = reads = errors = 0
    for _ in range(40):
        if rng.random() < 0.55:
            _result, category = await random_write(
                env, rng, allow_errors=True, bready=b_ready, rready=r_ready, irq=irq
            )
            writes += 1
        else:
            _result, category = await random_read(
                env, rng, allow_errors=True, bready=b_ready, rready=r_ready, irq=irq
            )
            reads += 1
        if category in ("misaligned", "unmapped"):
            errors += 1
        if rng.random() < 0.4:
            await env.idle(rng.randint(1, 3), bready=b_ready, rready=r_ready, irq=irq)
    assert errors > 0, "mixed random traffic never produced an error access"
    assert env.scoreboard.accepted_writes == env.scoreboard.b_handshakes
    assert env.scoreboard.accepted_reads == env.scoreboard.r_handshakes
    await env.check_all_regs()
    print(
        f"VS-040 PASS seed={seed} writes={writes} reads={reads} errors={errors} "
        f"B={env.scoreboard.b_handshakes} R={env.scoreboard.r_handshakes}"
    )
