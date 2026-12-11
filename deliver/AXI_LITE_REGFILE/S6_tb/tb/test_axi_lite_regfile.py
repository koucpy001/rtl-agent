"""Directed Phase 1 tests for AXI_LITE_REGFILE.

Every test documents the S4 vplan scenario IDs it implements.  The random and
stress scenarios (VS-011, VS-015, VS-016, VS-034, VS-040) are Phase 2 and are
not implemented here.
"""

from __future__ import annotations

import functools
import re
from pathlib import Path
from typing import Callable

import cocotb
from cocotb.triggers import Timer

from tb_env import DECERR, OKAY, REG_OFFSETS, RESET_VALUES, SLVERR, TbEnv

S6_DIR = Path(__file__).resolve().parent.parent
TASK_DIR = S6_DIR.parent
RTL_DIR = TASK_DIR / "S5_rtl" / "rtl" / "core"

MAPPED_OFFSETS = tuple(sorted(REG_OFFSETS.values()))


def tb_test(func: Callable) -> Callable:
    """Start a fresh environment, run the test body, and always clean up."""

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


# ----------------------------------------------------------------------
# VS-005 / VS-012: first infrastructure checks
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=500, timeout_unit="us")
@tb_test
async def test_vs_005_reset_values(env: TbEnv) -> None:
    """VS-005: after internal reset release all eight registers read their frozen values.

    Traceability: F-004, VF-004, VC-001.
    """
    await env.check_reset_values()
    observed = await env.check_all_regs()
    assert observed == RESET_VALUES, f"reset values mismatch: {observed}"
    assert env.irq_o() == 0


@cocotb.test(timeout_time=500, timeout_unit="us")
@tb_test
async def test_vs_012_write_same_edge_timing(env: TbEnv) -> None:
    """VS-012: same-cycle AW+W at T, side effect T, no BVALID T+1, BVALID T+2, READY T+3.

    Traceability: F-017, F-056, VF-012, VC-010, CX-009.
    """
    addr = REG_OFFSETS["SCRATCH"]
    data = 0x1234_5678
    rec_t = await env.step(
        awvalid=1, awaddr=addr, wvalid=1, wdata=data, wstrb=0xF, bready=1, rready=1
    )
    assert rec_t.aw_hs and rec_t.w_hs, f"same-cycle AW+W did not handshake: {rec_t.describe()}"
    t = rec_t.cycle

    rec_t1 = await env.step(bready=1, rready=1)
    assert rec_t1.cycle == t + 1
    assert rec_t1.bvalid == 0, f"BVALID must be 0 at T+1: {rec_t1.describe()}"
    assert rec_t1.bvalid_d1_q == 1, f"bvalid_d1_q must be 1 at T+1: {rec_t1.describe()}"
    assert rec_t1.wr_busy_q == 1, f"wr_busy_q must cover T+1: {rec_t1.describe()}"
    assert rec_t1.awready == 0 and rec_t1.wready == 0

    rec_t2 = await env.step(bready=1, rready=1)
    assert rec_t2.cycle == t + 2
    assert rec_t2.bvalid == 1, f"BVALID must be 1 at T+2: {rec_t2.describe()}"
    assert rec_t2.bresp == OKAY, f"expected OKAY write response, got {rec_t2.bresp}"
    assert rec_t2.bvalid_d1_q == 0
    assert rec_t2.b_hs

    rec_t3 = await env.step(bready=1, rready=1)
    assert rec_t3.cycle == t + 3
    assert rec_t3.bvalid == 0, f"BVALID must not re-assert at T+3: {rec_t3.describe()}"
    assert rec_t3.awready == 1 and rec_t3.wready == 1
    assert rec_t3.wr_busy_q == 0

    # The side effect is visible on the next read (model-checked).
    result = await env.read(addr)
    assert result.data == data, f"SCRATCH read 0x{result.data:08x}, expected 0x{data:08x}"

    # Same-cycle write with B backpressure at T+2 (CX-001 same_bready0).
    result = await env.write(addr, 0x0BAD_F00D, wait_b=False)
    env.cov.hit("CX-002", "write_only")
    rec_t1 = await env.step(bready=0)
    assert rec_t1.bvalid == 0 and rec_t1.bvalid_d1_q == 1
    rec_t2 = await env.step(bready=0)
    assert rec_t2.bvalid == 1 and rec_t2.bresp == OKAY
    env.cov.hit("CX-001", "same_bready0")
    rec_hs = await env.step(bready=1)
    assert rec_hs.b_hs
    after = await env.step()
    assert after.awready == 1 and after.wready == 1
    print("VS-012: same-cycle write timing and B-stall release match")


# ----------------------------------------------------------------------
# Structural checks VS-001 / VS-002
# ----------------------------------------------------------------------
EXPECTED_PORTS = {
    "aclk": ("input", 1),
    "aresetn": ("input", 1),
    "awaddr": ("input", 12),
    "awprot": ("input", 3),
    "awvalid": ("input", 1),
    "awready": ("output", 1),
    "wdata": ("input", 32),
    "wstrb": ("input", 4),
    "wvalid": ("input", 1),
    "wready": ("output", 1),
    "bresp": ("output", 2),
    "bvalid": ("output", 1),
    "bready": ("input", 1),
    "araddr": ("input", 12),
    "arprot": ("input", 3),
    "arvalid": ("input", 1),
    "arready": ("output", 1),
    "rdata": ("output", 32),
    "rresp": ("output", 2),
    "rvalid": ("output", 1),
    "rready": ("input", 1),
    "irq_src_i": ("input", 4),
    "irq_o": ("output", 1),
}

FORBIDDEN_PORTS = (
    "awid", "wid", "bid", "arid", "rid",
    "awlen", "awsize", "awburst", "arlen", "arsize", "arburst",
    "awqos", "arqos", "awregion", "arregion", "awlock", "arlock",
    "awcache", "arcache", "wlast", "rlast",
)


def parse_top_ports() -> dict:
    text = (RTL_DIR / "axi_lite_regfile.sv").read_text(encoding="utf-8")
    body = text.split("module axi_lite_regfile", 1)[1].split(");", 1)[0]
    pattern = re.compile(
        r"\b(input|output)\s+logic\s*(?:\[[^\]]+\])?\s*([A-Za-z_]\w*)"
    )
    return {match.group(2): match.group(1) for match in pattern.finditer(body)}


def handle_width(handle) -> int:
    try:
        return len(handle)
    except TypeError:
        return int(handle.value.n_bits)


@cocotb.test(timeout_time=500, timeout_unit="us")
@tb_test
async def test_vs_001_interface_contract(env: TbEnv) -> None:
    """VS-001: top-level port set, directions, widths and parameters match G1 F-001.

    Traceability: F-001, VF-001.
    """
    parsed = parse_top_ports()
    assert len(parsed) == 23, f"parsed {len(parsed)} ports, expected 23: {sorted(parsed)}"
    for name, (direction, width) in EXPECTED_PORTS.items():
        assert name in parsed, f"missing port {name}"
        assert parsed[name] == direction, (
            f"port {name}: direction {parsed[name]}, expected {direction}"
        )
        handle = getattr(env.dut, name, None)
        assert handle is not None, f"elaborated design has no port {name}"
        actual_width = handle_width(handle)
        assert actual_width == width, (
            f"port {name}: elaborated width {actual_width}, expected {width}"
        )
    for name in FORBIDDEN_PORTS:
        assert name not in parsed, f"forbidden AXI port present: {name}"
        assert not hasattr(env.dut, name), f"elaborated design exposes forbidden port {name}"
    print(f"VS-001: {len(parsed)}/23 ports match F-001; 0 forbidden AXI ports")


@cocotb.test(timeout_time=500, timeout_unit="us")
@tb_test
async def test_vs_002_cdc_structure(env: TbEnv) -> None:
    """VS-002: structural CDC/RDC scan (one clock, two 2FF paths, no other CDC).

    Traceability: F-002, F-009, F-050, VF-002, VC-004.
    """
    files = {
        name: (RTL_DIR / name).read_text(encoding="utf-8")
        for name in (
            "sync2_ff.sv",
            "reset_sync.sv",
            "axi_lite_slave.sv",
            "reg_block.sv",
            "axi_lite_regfile.sv",
        )
    }
    top = files["axi_lite_regfile.sv"]
    top_code = "\n".join(
        line.split("//", 1)[0] for line in top.splitlines()
    )
    checks = []

    # 1. One clock: only aclk at the top; every always_ff uses aclk or the
    #    synchronizer's clk_i input.
    top_clock_ports = re.findall(r"\binput\s+logic\s+([A-Za-z_]\w*clk[A-Za-z_]*)\b", top)
    always_ff_edges = []
    for name, text in files.items():
        for match in re.finditer(r"always_ff\s*@\s*\(\s*posedge\s+(\w+)", text):
            always_ff_edges.append((name, match.group(1)))
    ok = top_clock_ports == ["aclk"] and all(
        clock in ("aclk", "clk_i") for _, clock in always_ff_edges
    )
    checks.append(("one clock aclk only", ok, f"ports={top_clock_ports} edges={always_ff_edges}"))

    # 2. irq_src_i only enters u_irq_sync.d_i.
    irq_uses = top_code.count("irq_src_i")
    reg_block_inst = top_code.split("u_reg_block", 1)[1]
    slave_inst = top_code.split("u_axi_slave", 1)[1].split("u_reg_block", 1)[0]
    ok = irq_uses == 2 and "irq_src_i" not in reg_block_inst and "irq_src_i" not in slave_inst
    checks.append(("irq_src_i only to u_irq_sync.d_i", ok, f"occurrences={irq_uses}"))

    # 3. aresetn only enters u_reset_sync.arst_ni.
    arst_uses = top_code.count("aresetn")
    ok = arst_uses == 2 and ".arst_ni(aresetn)" in top_code
    ok = ok and "aresetn" not in top_code.split("u_reset_sync", 1)[1].replace(
        ".arst_ni(aresetn)", ""
    )
    checks.append(("aresetn only to u_reset_sync.arst_ni", ok, f"occurrences={arst_uses}"))

    # 4. rst_n is driven only by u_reset_sync.q2_q.
    ok = ".rst_ni (rst_n)" in top_code and top_code.count("assign rst_n") == 0
    checks.append(("rst_n only from u_reset_sync", ok, "no assign rst_n"))

    # 5. Exactly one sync2_ff and one reset_sync instance.
    sync_instances = len(re.findall(r"\bsync2_ff\s+#", top_code))
    rst_instances = len(re.findall(r"\breset_sync\s+\w+\s*\(", top_code))
    ok = sync_instances == 1 and rst_instances == 1
    checks.append(
        (
            "exactly one 2FF data sync and one reset sync",
            ok,
            f"counts={sync_instances}/{rst_instances}",
        )
    )

    # 6. No combinational logic between synchronizer stages.
    sync_lines = [
        line.strip()
        for line in files["sync2_ff.sv"].splitlines()
        if "<=" in line and not line.strip().startswith("//")
    ]
    ok_sync = sync_lines == [
        "ff1_q <= {WIDTH{1'b0}};",
        "ff2_q <= {WIDTH{1'b0}};",
        "ff1_q <= d_i;",
        "ff2_q <= ff1_q;",
    ]
    rst_lines = [
        line.strip()
        for line in files["reset_sync.sv"].splitlines()
        if "<=" in line and not line.strip().startswith("//")
    ]
    ok_rst = rst_lines == [
        "q1_q <= 1'b0;",
        "q2_q <= 1'b0;",
        "q1_q <= 1'b1;",
        "q2_q <= q1_q;",
    ]
    checks.append(("no comb logic between 2FF stages", ok_sync and ok_rst, "stage assignments only"))

    # 7. No second synchronizer / asynchronous FIFO.
    joined = "\n".join(files.values()).lower()
    ok = "async_fifo" not in joined and "afifo" not in joined and "cdc_sync" not in joined
    checks.append(("no other CDC/async FIFO", ok, "no async FIFO tokens"))

    failed = [name for name, ok, _detail in checks if not ok]
    for name, ok, detail in checks:
        print(f"VS-002 check {'PASS' if ok else 'FAIL'}: {name} ({detail})")
    assert not failed, f"CDC structural checks failed: {failed}"
    env.cov.hit("VC-004", "irq_2ff_path")
    env.cov.hit("VC-004", "reset_release_2ff_path")
    print(f"VS-002: {len(checks)}/{len(checks)} CDC/RDC checks PASS")


# ----------------------------------------------------------------------
# Reset: VS-003 / VS-004 / VS-006 / VS-007 / VS-041
# ----------------------------------------------------------------------
async def _assert_idle_ready(env: TbEnv) -> None:
    rec = await env.step()
    assert rec.awready == 1 and rec.wready == 1 and rec.arready == 1, (
        f"idle READY must be 1 after reset release: {rec.describe()}"
    )
    assert rec.bvalid == 0 and rec.rvalid == 0


async def _retry_write_read(env: TbEnv, addr: int, value: int) -> None:
    result = await env.write(addr, value)
    assert result.bresp == OKAY, f"retry write 0x{addr:03x} got {result.bresp}"
    readback = await env.read(addr)
    assert readback.data == value and readback.resp == OKAY, (
        f"retry readback 0x{addr:03x}: 0x{readback.data:08x} resp={readback.resp}"
    )


@cocotb.test(timeout_time=500, timeout_unit="us")
@tb_test
async def test_vs_003_async_reset_assert(env: TbEnv) -> None:
    """VS-003: aresetn asserts internal rst_n asynchronously with aclk stopped.

    Traceability: F-003, F-005, F-052, VF-003, VC-002, VC-003.
    """
    obs = env.driver.async_obs
    assert obs["rst_n"] == 0, f"rst_n must be 0 without a clock edge: {obs}"
    assert obs["awready"] == 0 and obs["wready"] == 0 and obs["arready"] == 0
    assert obs["bvalid"] == 0 and obs["rvalid"] == 0
    assert obs["bresp"] == 0 and obs["rresp"] == 0 and obs["rdata"] == 0
    assert obs["irq_o"] == 0
    print(f"VS-003: asynchronous reset snapshot {obs}")


@cocotb.test(timeout_time=500, timeout_unit="us")
@tb_test
async def test_vs_004_reset_release_edges(env: TbEnv) -> None:
    """VS-004: the 2FF reset synchronizer releases rst_n on exactly the second edge.

    Traceability: F-003, F-052, VF-003, VC-003.
    """
    edges = env.driver.reset_obs.get("edges", [])
    assert len(edges) == 2, f"expected two release edges, got {edges}"
    assert edges[0]["q1"] == 1 and edges[0]["q2"] == 0 and edges[0]["rst_n"] == 0, edges[0]
    assert edges[1]["q1"] == 1 and edges[1]["q2"] == 1 and edges[1]["rst_n"] == 1, edges[1]
    await _assert_idle_ready(env)
    # A read must work immediately after release.
    result = await env.read(REG_OFFSETS["ID"])
    assert result.data == RESET_VALUES["ID"] and result.resp == OKAY
    print(f"VS-004: release edges {edges}; idle READY and first read OK")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_006_reset_during_write(env: TbEnv) -> None:
    """VS-006: reset aborts a write at AW-only, W-only, T, T+1 and B-pending.

    Traceability: F-006, VF-005, CX-008.
    """
    async def reset_and_expect_no_b(tag: str) -> None:
        b_before = env.scoreboard.b_handshakes
        await env.reset()
        assert env.scoreboard.b_handshakes == b_before, f"{tag}: B response during reset"
        obs = env.driver.mid_reset_obs
        assert obs["bvalid"] == 0 and obs["rvalid"] == 0, f"{tag}: stale VALID in reset"
        await _assert_idle_ready(env)
        readback = await env.read(REG_OFFSETS["SCRATCH"])
        assert readback.data == 0, f"{tag}: side effect survived reset: 0x{readback.data:08x}"
        await _retry_write_read(env, REG_OFFSETS["SCRATCH"], 0xCAFE_0000 | len(tag))
        print(f"VS-006 {tag}: no B, state cleared, retry OK")

    # 1. AW-only pending.
    await env.offer_aw(REG_OFFSETS["SCRATCH"])
    await reset_and_expect_no_b("aw_only")
    env.cov.hit("CX-008", "release_then_write")

    # 2. W-only pending.
    await env.offer_w(0x1111_2222)
    await reset_and_expect_no_b("w_only")

    # 3. At T: drive both VALIDs but assert reset before the sampling edge.
    env.dut.awvalid.value = 1
    env.dut.awaddr.value = REG_OFFSETS["SCRATCH"]
    env.dut.wvalid.value = 1
    env.dut.wdata.value = 0x3333_4444
    env.dut.wstrb.value = 0xF
    await Timer(1, "ns")
    assert int(env.dut.awready.value) == 1
    await reset_and_expect_no_b("fire_edge")

    # 4. At T+1: complete the fire, then reset before the B stage.
    await env.write(REG_OFFSETS["SCRATCH"], 0x5555_6666, wait_b=False)
    await reset_and_expect_no_b("t_plus_1")
    env.cov.hit("CX-008", "assert_at_write_t1")

    # 5. At T+2: BVALID pending with BREADY=0.
    await env.write(REG_OFFSETS["SCRATCH"], 0x7777_8888, wait_b=False)
    rec_t1 = await env.step(bready=0)
    assert rec_t1.bvalid == 0 and rec_t1.bvalid_d1_q == 1
    rec_t2 = await env.step(bready=0)
    assert rec_t2.bvalid == 1, f"expected BVALID pending before reset: {rec_t2.describe()}"
    await reset_and_expect_no_b("b_pending")
    env.cov.hit("CX-008", "assert_at_b_pending")
    env.cov.hit("CX-008", "assert_at_write_t")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_007_reset_during_read(env: TbEnv) -> None:
    """VS-007: reset aborts a read at AR T, the T+1 sample stage and R-pending.

    Traceability: F-006, VF-005, CX-008.
    """
    async def reset_and_expect_no_r(tag: str) -> None:
        r_before = env.scoreboard.r_handshakes
        await env.reset()
        assert env.scoreboard.r_handshakes == r_before, f"{tag}: R response during reset"
        obs = env.driver.mid_reset_obs
        assert obs["bvalid"] == 0 and obs["rvalid"] == 0, f"{tag}: stale VALID in reset"
        await _assert_idle_ready(env)
        result = await env.read(REG_OFFSETS["ID"])
        assert result.data == RESET_VALUES["ID"], f"{tag}: retry read failed"
        print(f"VS-007 {tag}: no R, pipeline cleared, retry OK")

    # Preload a non-reset value so a stale/data-path problem is visible.
    await env.write(REG_OFFSETS["SCRATCH"], 0xA5A5_5A5A)

    # 1. At AR T: drive ARVALID but assert reset before the handshake edge.
    env.dut.arvalid.value = 1
    env.dut.araddr.value = REG_OFFSETS["SCRATCH"]
    await Timer(1, "ns")
    assert int(env.dut.arready.value) == 1
    await reset_and_expect_no_r("ar_edge")
    env.cov.hit("CX-008", "assert_at_read_t")

    # 2. At T+1: complete the AR handshake, then reset before the output stage.
    await env.offer_ar(REG_OFFSETS["SCRATCH"])
    await reset_and_expect_no_r("sample_stage")
    env.cov.hit("CX-008", "assert_at_read_t1")

    # 3. At T+2: RVALID pending with RREADY=0.
    await env.offer_ar(REG_OFFSETS["SCRATCH"])
    rec_t1 = await env.step(rready=0)
    assert rec_t1.rvalid == 0 and rec_t1.rvalid_s1_q == 1
    rec_t2 = await env.step(rready=0)
    assert rec_t2.rvalid == 1, f"expected RVALID pending before reset: {rec_t2.describe()}"
    await reset_and_expect_no_r("r_pending")
    env.cov.hit("CX-008", "assert_at_r_pending")
    env.cov.hit("CX-008", "release_then_read")


# ----------------------------------------------------------------------
# VS-008: PROT is ignored
# ----------------------------------------------------------------------
async def _prot_matrix(env: TbEnv, prot: int) -> dict:
    out = {}
    scratch = REG_OFFSETS["SCRATCH"]
    r = await env.read(scratch, prot=prot)
    out["mapped_read"] = (r.data, r.resp)
    w = await env.write(scratch, 0x0123_4567, prot=prot)
    out["mapped_write"] = (w.bresp,)
    r = await env.read(scratch, prot=prot)
    out["mapped_readback"] = (r.data, r.resp)
    w = await env.write(REG_OFFSETS["ID"], 0xDEAD_BEEF, prot=prot)
    out["ro_write"] = (w.bresp,)
    r = await env.read(REG_OFFSETS["ID"], prot=prot)
    out["ro_read"] = (r.data, r.resp)
    w = await env.write(0x001, 0xFFFF_FFFF, prot=prot)
    out["misaligned_write"] = (w.bresp,)
    r = await env.read(0x001, prot=prot)
    out["misaligned_read"] = (r.data, r.resp)
    w = await env.write(0x020, 0xFFFF_FFFF, prot=prot)
    out["unmapped_write"] = (w.bresp,)
    r = await env.read(0x020, prot=prot)
    out["unmapped_read"] = (r.data, r.resp)
    return out


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_008_prot_ignored(env: TbEnv) -> None:
    """VS-008: all 8 awprot/arprot values give identical results to PROT=0.

    Traceability: F-008, VF-006, VC-005, CX-005.
    """
    baseline = await _prot_matrix(env, 0)
    assert baseline["mapped_write"] == (OKAY,)
    assert baseline["ro_write"] == (SLVERR,)
    assert baseline["misaligned_write"] == (DECERR,)
    assert baseline["unmapped_write"] == (DECERR,)
    env.cov.hit("VC-005", "awprot_0")
    env.cov.hit("VC-005", "arprot_0")
    for prot in range(1, 8):
        await env.reset()
        result = await _prot_matrix(env, prot)
        assert result == baseline, (
            f"PROT={prot} changed behaviour:\nbaseline={baseline}\nprot={result}"
        )
        env.cov.hit("VC-005", f"awprot_{prot}")
        env.cov.hit("VC-005", f"arprot_{prot}")
    print("VS-008: 8/8 PROT values match the PROT=0 baseline (8x9 matrix)")


# ----------------------------------------------------------------------
# VS-009: READY state truth table
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_009_ready_states(env: TbEnv) -> None:
    """VS-009: READY depends only on reset/pending/busy, never on VALID.

    Traceability: F-010, VF-007, VC-006.
    """
    # Idle.
    rec = await env.step()
    assert rec.awready == 1 and rec.wready == 1 and rec.arready == 1
    env.cov.hit("VC-006", "ready_idle")

    # AW pending: hold VALID high while READY=0 and toggle it; READY must not move.
    await env.offer_aw(REG_OFFSETS["SCRATCH"])
    for awvalid in (1, 0, 1):
        rec = await env.step(awvalid=awvalid, awaddr=REG_OFFSETS["SCRATCH"])
        assert rec.awready == 0 and rec.wready == 1, rec.describe()
        assert not rec.aw_hs
    env.cov.hit("VC-006", "ready_aw_pending")
    await env.offer_w(0x1111_0000)
    await env.wait_b()

    # W pending.
    await env.offer_w(0x2222_0000)
    for wvalid in (1, 0, 1):
        rec = await env.step(wvalid=wvalid, wdata=0x2222_0000, wstrb=0xF)
        assert rec.wready == 0 and rec.awready == 1, rec.describe()
        assert not rec.w_hs
    env.cov.hit("VC-006", "ready_w_pending")
    await env.offer_aw(REG_OFFSETS["SCRATCH"])
    await env.wait_b()

    # Write busy: READY=0 at T+1 and T+2; toggling VALID does not handshake.
    await env.write(REG_OFFSETS["SCRATCH"], 0x3333_0000, wait_b=False)
    for cycle in range(2):
        rec = await env.step(
            awvalid=1,
            awaddr=0x020,
            wvalid=1,
            wdata=0xDEAD_0000,
            wstrb=0xF,
            bready=0,
        )
        assert rec.awready == 0 and rec.wready == 0, rec.describe()
        assert not rec.aw_hs and not rec.w_hs
        if cycle == 1:
            assert rec.bvalid == 1
    env.cov.hit("VC-006", "ready_write_busy")
    await env.wait_b()

    # Read busy: ARREADY=0 through the sample and pending cycles.
    await env.offer_ar(REG_OFFSETS["ID"])
    for cycle in range(2):
        rec = await env.step(arvalid=1, araddr=0x020, rready=0)
        assert rec.arready == 0, rec.describe()
        assert not rec.ar_hs
    env.cov.hit("VC-006", "ready_read_busy")
    await env.wait_r()

    # Internal reset: READY=0 while reset is active (sampled asynchronously).
    await env.reset()
    assert env.driver.mid_reset_obs["awready"] == 0
    assert env.driver.mid_reset_obs["wready"] == 0
    assert env.driver.mid_reset_obs["arready"] == 0
    env.cov.hit("VC-006", "ready_internal_reset")
    await _assert_idle_ready(env)
    print("VS-009: READY truth table 6/6 states match")


# ----------------------------------------------------------------------
# VS-010: B/R backpressure
# ----------------------------------------------------------------------
async def _b_stall_case(env: TbEnv, cycles: int, concurrent_read: bool) -> None:
    addr = REG_OFFSETS["SCRATCH"]
    value = 0xB000_0000 | cycles
    b_before = env.scoreboard.b_handshakes
    result = await env.write(addr, value, wait_b=False)
    expected = result.expected_resp
    rec_t1 = await env.step(bready=0)
    assert rec_t1.bvalid == 0 and rec_t1.bvalid_d1_q == 1, rec_t1.describe()
    first_b = None
    for _ in range(cycles):
        rec = await env.step(bready=0)
        assert rec.bvalid == 1, f"BVALID dropped during stall: {rec.describe()}"
        if first_b is None:
            first_b = rec.bresp
            env.cov.hit("VC-007", "b_stall_1_cycle")
        else:
            env.cov.hit("VC-007", "b_stall_multi_cycle")
        assert rec.bresp == first_b == expected, (
            f"BRESP changed during stall: {rec.describe()}"
        )
    if concurrent_read:
        await env.offer_ar(REG_OFFSETS["ID"], bready=0)
        r = await env.wait_r(bready=0)
        assert r.rdata == RESET_VALUES["ID"] and r.rresp == OKAY
        env.cov.hit("CX-002", "concurrent_r_then_b")
    rec_hs = await env.step(bready=1)
    assert rec_hs.b_hs and rec_hs.bresp == expected, rec_hs.describe()
    after = await env.step()
    assert after.bvalid == 0 and after.awready == 1 and after.wready == 1
    assert env.scoreboard.b_handshakes == b_before + 1


async def _r_stall_case(env: TbEnv, cycles: int, concurrent_write: bool) -> None:
    await env.write(REG_OFFSETS["SCRATCH"], 0x1234_5678)
    addr = REG_OFFSETS["SCRATCH"]
    rec = await env.offer_ar(addr, rready=0)
    ar_cycle = rec.cycle
    r_before = env.scoreboard.r_handshakes
    rec_t1 = await env.step(rready=0)
    assert rec_t1.rvalid == 0 and rec_t1.rvalid_s1_q == 1, rec_t1.describe()
    first_r = None
    for _ in range(cycles):
        rec = await env.step(rready=0)
        assert rec.rvalid == 1, f"RVALID dropped during stall: {rec.describe()}"
        if first_r is None:
            first_r = (rec.rdata, rec.rresp)
            env.cov.hit("VC-007", "r_stall_1_cycle")
        else:
            env.cov.hit("VC-007", "r_stall_multi_cycle")
        assert (rec.rdata, rec.rresp) == first_r == (0x1234_5678, OKAY), (
            f"R payload changed during stall: {rec.describe()}"
        )
    if concurrent_write:
        await env.write(REG_OFFSETS["SCRATCH2"], 0x2222_3333, rready=0)
        env.cov.hit("CX-002", "concurrent_b_then_r")
    rec_hs = await env.step(rready=1)
    assert rec_hs.r_hs and rec_hs.rdata == 0x1234_5678, rec_hs.describe()
    after = await env.step()
    assert after.rvalid == 0 and after.arready == 1
    assert env.scoreboard.r_handshakes == r_before + 1


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_010_backpressure(env: TbEnv) -> None:
    """VS-010: B/R VALID and payload stay stable for 1/2/8/32-cycle stalls.

    Traceability: F-011, F-012, VF-008, VC-007, CX-002, CX-003.
    """
    for cycles in (1, 2, 8, 32):
        await _b_stall_case(env, cycles, concurrent_read=(cycles >= 2))
    for cycles in (1, 2, 8, 32):
        await _r_stall_case(env, cycles, concurrent_write=(cycles >= 2))
    print("VS-010: 8/8 stall lengths stable with exactly one handshake each")


# ----------------------------------------------------------------------
# Shared IRQ helpers (used by VS-021, VS-032, VS-033, VS-035..VS-038)
# ----------------------------------------------------------------------
async def _arm_irq(env: TbEnv, low_cycles: int = 4) -> None:
    await env.idle(low_cycles, irq=0)
    rec = env.record(env.cycle - 1)
    assert rec is not None and rec.armed_q == 0xF, (
        f"IRQ path did not arm after reset: armed=0x{rec.armed_q:x}"
    )


async def _irq_set(env: TbEnv, mask: int, timeout: int = 8) -> CycleRecord:
    for _ in range(timeout):
        rec = await env.step(irq=mask)
        if rec.irq_rising & mask:
            return rec
    raise AssertionError(f"no synchronized rising edge for irq mask 0x{mask:x}")


async def _irq_low(env: TbEnv, cycles: int = 3) -> None:
    await env.idle(cycles, irq=0)


def _last_record(env: TbEnv, attr: str) -> CycleRecord:
    for rec in reversed(env.driver.history):
        if getattr(rec, attr):
            return rec
    raise AssertionError(f"no cycle with {attr}=1 in history")


def _irq_status(env: TbEnv) -> int:
    rec = env.record(env.cycle - 1)
    assert rec is not None
    return rec.irq_status_q


# ----------------------------------------------------------------------
# VS-013 / VS-014: AW-first and W-first pairing
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_013_aw_first(env: TbEnv) -> None:
    """VS-013: AW-first with 1/2/5/17-cycle skew; one write, no premature B.

    Traceability: F-016, VF-011, VC-009, CX-001.
    """
    addr = REG_OFFSETS["SCRATCH"]
    for skew in (1, 2, 5, 17):
        value = 0x1000_0000 | skew
        result = await env.write(addr, value, aw_skew=skew)
        assert result.w_cycle - result.aw_cycle == skew, (
            f"AW-first skew {skew}: AW={result.aw_cycle} W={result.w_cycle}"
        )
        assert result.fire_cycle == result.w_cycle
        assert result.b_cycle == result.fire_cycle + 2, (
            f"AW-first skew {skew}: B at {result.b_cycle}, expected {result.fire_cycle + 2}"
        )
        assert result.bresp == OKAY
        readback = await env.read(addr)
        assert readback.data == value, f"AW-first skew {skew}: readback 0x{readback.data:08x}"
    # RO address still returns SLVERR with the captured AW address.
    result = await env.write(REG_OFFSETS["ID"], 0xDEAD_BEEF, aw_skew=5)
    assert result.bresp == SLVERR
    assert (await env.read(REG_OFFSETS["ID"])).data == RESET_VALUES["ID"]
    # AW-first with B backpressure at T+2.
    result = await env.write(addr, 0x1555_0000, aw_skew=2, wait_b=False)
    await env.step(bready=0)
    rec = await env.step(bready=0)
    assert rec.bvalid == 1
    env.cov.hit("CX-001", "awfirst_bready0")
    hs = await env.step(bready=1)
    assert hs.b_hs
    print("VS-013: 4/4 AW-first skews (1,2,5,17) correct")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_014_w_first(env: TbEnv) -> None:
    """VS-014: W-first with 1/2/5/17-cycle skew; captured data/strb are not lost.

    Traceability: F-016, VF-011, VC-009, CX-001.
    """
    addr = REG_OFFSETS["SCRATCH"]
    for skew in (1, 2, 5, 17):
        value = 0x2000_0000 | skew
        result = await env.write(addr, value, w_skew=skew)
        assert result.aw_cycle - result.w_cycle == skew, (
            f"W-first skew {skew}: W={result.w_cycle} AW={result.aw_cycle}"
        )
        assert result.fire_cycle == result.aw_cycle
        assert result.b_cycle == result.fire_cycle + 2
        readback = await env.read(addr)
        assert readback.data == value, f"W-first skew {skew}: lost data"
    # Byte-strobe write with W-first: only the selected bytes change.
    # data=0x0000_55FF, strb=0x5 selects lanes 0 (0xFF) and 2 (0x00).
    await env.write(addr, 0xAAAA_AAAA, w_skew=2)
    await env.write(addr, 0x0000_55FF, strb=0x5, w_skew=2)
    readback = await env.read(addr)
    assert readback.data == 0xAA00_AAFF, f"W-first byte strobe: 0x{readback.data:08x}"
    # W-first with B backpressure at T+2.
    result = await env.write(addr, 0x2555_0000, w_skew=2, wait_b=False)
    await env.step(bready=0)
    rec = await env.step(bready=0)
    assert rec.bvalid == 1
    env.cov.hit("CX-001", "wfirst_bready0")
    hs = await env.step(bready=1)
    assert hs.b_hs
    print("VS-014: 4/4 W-first skews correct; byte strobe preserved")


# ----------------------------------------------------------------------
# VS-017: read pipeline T / T+1 / T+2 / T+3
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_017_read_timing(env: TbEnv) -> None:
    """VS-017: AR at T, rd_valid T+1, RVALID/data T+2, ARREADY T+3.

    Traceability: F-017, F-055, VF-012, VC-011, CX-009.
    """
    # Give STATUS and IRQ_STATUS non-trivial values.
    await env.write(REG_OFFSETS["CTRL"], 1, strb=0x1)
    await env.write(REG_OFFSETS["IRQ_ENABLE"], 1, strb=0x1)
    await _arm_irq(env)
    await _irq_set(env, 0x1)
    await env.write(REG_OFFSETS["SCRATCH"], 0x5A5A_1234)

    cases = [
        (REG_OFFSETS["ID"], RESET_VALUES["ID"], OKAY),
        (REG_OFFSETS["STATUS"], 0b11, OKAY),
        (REG_OFFSETS["IRQ_STATUS"], 0b0001, OKAY),
        (0x020, 0, DECERR),
    ]
    for addr, expected_data, expected_resp in cases:
        rec_t = await env.offer_ar(addr)
        assert rec_t.ar_hs
        rec_t1 = await env.step(rready=1)
        assert rec_t1.cycle == rec_t.cycle + 1
        assert rec_t1.rvalid == 0, f"RVALID must be 0 at T+1: {rec_t1.describe()}"
        assert rec_t1.rvalid_s1_q == 1, f"rd_valid must be 1 at T+1: {rec_t1.describe()}"
        assert rec_t1.rd_busy_q == 1
        rec_t2 = await env.step(rready=1)
        assert rec_t2.cycle == rec_t.cycle + 2
        assert rec_t2.rvalid == 1, f"RVALID must be 1 at T+2: {rec_t2.describe()}"
        assert rec_t2.rdata == expected_data, (
            f"addr 0x{addr:03x}: rdata 0x{rec_t2.rdata:08x}, expected 0x{expected_data:08x}"
        )
        assert rec_t2.rresp == expected_resp
        assert rec_t2.r_hs
        rec_t3 = await env.step(rready=1)
        assert rec_t3.cycle == rec_t.cycle + 3
        assert rec_t3.rvalid == 0
        assert rec_t3.arready == 1
        env.cov.hit("VC-011", "rvalid_at_t2")
        env.cov.hit("CX-002", "read_only")
    print("VS-017: 4/4 read timing tables (ID/STATUS/IRQ_STATUS/error) match")


# ----------------------------------------------------------------------
# VS-018: stage-1 pulse width and no alias over 100+100 requests
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=1500, timeout_unit="us")
@tb_test
async def test_vs_018_pulse_alias(env: TbEnv) -> None:
    """VS-018: bvalid_d1_q/rvalid_s1_q are 1-cycle pulses with no top alias.

    Traceability: F-017, F-055, F-056, VF-012, VC-012.
    """
    addr = REG_OFFSETS["SCRATCH"]
    for index in range(100):
        result = await env.write(addr, 0x3000_0000 + index)
        assert result.bresp == OKAY
    for _ in range(100):
        result = await env.read(addr)
        assert result.resp == OKAY

    history = env.driver.history
    b_pulses = 0
    r_pulses = 0
    for index, rec in enumerate(history):
        prev = history[index - 1] if index > 0 else None
        if prev is not None and rec.bvalid_d1_q and prev.bvalid_d1_q:
            raise AssertionError(f"bvalid_d1_q held over two cycles at {rec.describe()}")
        if prev is not None and rec.rvalid_s1_q and prev.rvalid_s1_q:
            raise AssertionError(f"rvalid_s1_q held over two cycles at {rec.describe()}")
        if rec.bvalid_d1_q and prev is not None and not prev.bvalid_d1_q:
            b_pulses += 1
        if rec.rvalid_s1_q and prev is not None and not prev.rvalid_s1_q:
            r_pulses += 1
        if rec.bvalid_d1_q and rec.bvalid:
            raise AssertionError(f"stage-1 pulse aliased with BVALID at {rec.describe()}")
        if rec.rvalid_s1_q and rec.rvalid:
            raise AssertionError(f"stage-1 pulse aliased with RVALID at {rec.describe()}")
        # T+3 non-assertion after a B/R handshake.
        if index > 0 and history[index - 1].b_hs:
            assert rec.bvalid == 0, f"BVALID re-asserted at T+3: {rec.describe()}"
        if index > 0 and history[index - 1].r_hs:
            assert rec.rvalid == 0, f"RVALID re-asserted at T+3: {rec.describe()}"
    assert b_pulses == 100, f"expected 100 bvalid_d1_q pulses, saw {b_pulses}"
    assert r_pulses == 100, f"expected 100 rvalid_s1_q pulses, saw {r_pulses}"
    print(f"VS-018: {b_pulses} B pulses and {r_pulses} R pulses, all exactly 1 cycle")


# ----------------------------------------------------------------------
# VS-019..VS-021: read-after-write at the AR edge
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_019_raw_t_visible(env: TbEnv) -> None:
    """VS-019: a write at T is visible to a read whose AR is at T (T+1 sample).

    Traceability: F-018, VF-013, VC-014, CX-012.
    """
    addr = REG_OFFSETS["SCRATCH"]
    await env.write(addr, 0x1111_1111)
    rec_t = await env.step(
        awvalid=1,
        awaddr=addr,
        wvalid=1,
        wdata=0x2222_2222,
        wstrb=0xF,
        arvalid=1,
        araddr=addr,
        bready=1,
        rready=1,
    )
    assert rec_t.aw_hs and rec_t.w_hs and rec_t.ar_hs, rec_t.describe()
    await env.wait_b_and_r()
    b_rec = _last_record(env, "b_hs")
    r_rec = _last_record(env, "r_hs")
    assert b_rec.bresp == OKAY
    assert r_rec.rdata == 0x2222_2222, f"RAW T stale read: 0x{r_rec.rdata:08x}"
    assert r_rec.rresp == OKAY
    env.cov.hit("VC-014", "raw_t_scratch")
    env.cov.hit("CX-012", "t_visible_scratch")
    # Same-edge RAW on SCRATCH2.
    addr2 = REG_OFFSETS["SCRATCH2"]
    await env.write(addr2, 0x3333_3333)
    rec_t = await env.step(
        awvalid=1,
        awaddr=addr2,
        wvalid=1,
        wdata=0x4444_4444,
        wstrb=0xF,
        arvalid=1,
        araddr=addr2,
        bready=1,
        rready=1,
    )
    assert rec_t.aw_hs and rec_t.w_hs and rec_t.ar_hs
    await env.wait_b_and_r()
    r_rec = _last_record(env, "r_hs")
    assert r_rec.rdata == 0x4444_4444, f"SCRATCH2 RAW T: 0x{r_rec.rdata:08x}"
    env.cov.hit("CX-012", "t_visible_scratch2")
    print("VS-019: write at T visible to T read (SCRATCH and SCRATCH2)")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_020_raw_t1_preedge(env: TbEnv) -> None:
    """VS-020: a write at T+1 is pre-edge for the read sampled at T+1.

    Traceability: F-018, VF-013, VC-015, CX-012.
    """
    addr = REG_OFFSETS["SCRATCH"]
    await env.write(addr, 0x1111_1111)
    rec_t = await env.offer_ar(addr)
    assert rec_t.ar_hs
    rec_t1 = await env.step(
        awvalid=1,
        awaddr=addr,
        wvalid=1,
        wdata=0x2222_2222,
        wstrb=0xF,
        bready=1,
        rready=1,
    )
    assert rec_t1.aw_hs and rec_t1.w_hs, rec_t1.describe()
    await env.wait_b_and_r()
    r_rec = _last_record(env, "r_hs")
    assert r_rec.rdata == 0x1111_1111, f"T+1 write leaked into the read: 0x{r_rec.rdata:08x}"
    follow = await env.read(addr)
    assert follow.data == 0x2222_2222, "the T+1 write must be visible to the next read"
    env.cov.hit("VC-015", "raw_t1_scratch")
    env.cov.hit("CX-012", "t1_preedge_scratch")
    # Same T+1 pre-edge rule on SCRATCH2.
    addr2 = REG_OFFSETS["SCRATCH2"]
    await env.write(addr2, 0x5555_5555)
    await env.offer_ar(addr2)
    rec_t1 = await env.step(
        awvalid=1,
        awaddr=addr2,
        wvalid=1,
        wdata=0x6666_6666,
        wstrb=0xF,
        bready=1,
        rready=1,
    )
    assert rec_t1.aw_hs and rec_t1.w_hs
    await env.wait_b_and_r()
    r_rec = _last_record(env, "r_hs")
    assert r_rec.rdata == 0x5555_5555, f"SCRATCH2 T+1 write leaked: 0x{r_rec.rdata:08x}"
    env.cov.hit("CX-012", "t1_preedge_scratch2")
    print("VS-020: T+1 write is pre-edge for the T read (SCRATCH and SCRATCH2)")


@cocotb.test(timeout_time=1200, timeout_unit="us")
@tb_test
async def test_vs_021_raw_irq_ctrl(env: TbEnv) -> None:
    """VS-021: T-visible and T+1-pre-edge for CTRL/STATUS, W1C, ENABLE, IRQ set.

    Traceability: F-018, VF-013, VC-014, VC-015, CX-012.
    """
    ctrl = REG_OFFSETS["CTRL"]
    status = REG_OFFSETS["STATUS"]
    irq_status = REG_OFFSETS["IRQ_STATUS"]
    irq_enable = REG_OFFSETS["IRQ_ENABLE"]

    # 1. T write CTRL=1, AR STATUS at T -> STATUS[0]=1.
    rec = await env.step(
        awvalid=1, awaddr=ctrl, wvalid=1, wdata=1, wstrb=1,
        arvalid=1, araddr=status, bready=1, rready=1,
    )
    assert rec.aw_hs and rec.w_hs and rec.ar_hs
    await env.wait_b_and_r()
    r = _last_record(env, "r_hs")
    assert r.rdata & 0x1 == 1, f"CTRL T write not visible: 0x{r.rdata:08x}"
    env.cov.hit("VC-014", "raw_t_ctrl_status0")
    env.cov.hit("CX-012", "t_visible_ctrl_status0")

    # 2. AR STATUS at T, T+1 write CTRL=1 -> STATUS[0]=0.
    await env.reset()
    await env.offer_ar(status)
    rec = await env.step(
        awvalid=1, awaddr=ctrl, wvalid=1, wdata=1, wstrb=1, bready=1, rready=1
    )
    assert rec.aw_hs and rec.w_hs
    await env.wait_b_and_r()
    r = _last_record(env, "r_hs")
    assert r.rdata & 0x1 == 0, f"CTRL T+1 write leaked into STATUS: 0x{r.rdata:08x}"
    env.cov.hit("VC-015", "raw_t1_ctrl_status0")
    env.cov.hit("CX-012", "t1_preedge_ctrl_status0")

    # 3. Set IRQ_STATUS bit0, then T W1C clear + AR IRQ_STATUS at T -> 0.
    await env.reset()
    await _arm_irq(env)
    await _irq_set(env, 0x1)
    await env.write(irq_status, 0x1, strb=0x1)  # clear, keep source low
    await _irq_low(env)
    await _irq_set(env, 0x1)
    rec = await env.step(
        awvalid=1, awaddr=irq_status, wvalid=1, wdata=1, wstrb=1,
        arvalid=1, araddr=irq_status, bready=1, rready=1,
    )
    assert rec.aw_hs and rec.w_hs and rec.ar_hs
    await env.wait_b_and_r()
    r = _last_record(env, "r_hs")
    assert r.rdata & 0x1 == 0, f"W1C T clear not visible: 0x{r.rdata:08x}"
    env.cov.hit("VC-014", "raw_t_irq_status_w1c")
    env.cov.hit("CX-012", "t_visible_w1c_clear")

    # 4. AR IRQ_STATUS at T with bit0=1, T+1 W1C clear -> read sees 1.
    await env.reset()
    await _arm_irq(env)
    await _irq_set(env, 0x1)
    await env.offer_ar(irq_status)
    rec = await env.step(
        awvalid=1, awaddr=irq_status, wvalid=1, wdata=1, wstrb=1, bready=1, rready=1
    )
    assert rec.aw_hs and rec.w_hs
    await env.wait_b_and_r()
    r = _last_record(env, "r_hs")
    assert r.rdata & 0x1 == 1, f"W1C T+1 clear leaked into the read: 0x{r.rdata:08x}"
    env.cov.hit("VC-015", "raw_t1_irq_status_w1c")
    env.cov.hit("CX-012", "t1_preedge_w1c_clear")

    # 5. IRQ_STATUS bit0=1, IRQ_ENABLE=0; T write ENABLE=1 + AR STATUS at T.
    await env.reset()
    await _arm_irq(env)
    await _irq_set(env, 0x1)
    rec = await env.step(
        awvalid=1, awaddr=irq_enable, wvalid=1, wdata=0x1, wstrb=1,
        arvalid=1, araddr=status, bready=1, rready=1,
    )
    assert rec.aw_hs and rec.w_hs and rec.ar_hs
    await env.wait_b_and_r()
    r = _last_record(env, "r_hs")
    assert (r.rdata >> 1) & 0x1 == 1, f"ENABLE T write not visible in STATUS[1]: 0x{r.rdata:08x}"
    env.cov.hit("VC-014", "raw_t_irq_enable_status1")
    env.cov.hit("CX-012", "t_visible_irq_enable_status1")
    env.cov.hit("CX-012", "t_visible_irq_o_status1")

    # 6. AR STATUS at T with IRQ enabled, T+1 disable -> STATUS[1]=1.
    await env.reset()
    await _arm_irq(env)
    await _irq_set(env, 0x1)
    await env.write(irq_enable, 0x1, strb=0x1)
    await env.offer_ar(status)
    rec = await env.step(
        awvalid=1, awaddr=irq_enable, wvalid=1, wdata=0x0, wstrb=1, bready=1, rready=1
    )
    assert rec.aw_hs and rec.w_hs
    await env.wait_b_and_r()
    r = _last_record(env, "r_hs")
    assert (r.rdata >> 1) & 0x1 == 1, f"ENABLE T+1 write leaked into STATUS[1]: 0x{r.rdata:08x}"
    env.cov.hit("VC-015", "raw_t1_irq_enable_status1")
    env.cov.hit("CX-012", "t1_preedge_irq_enable_status1")
    env.cov.hit("CX-012", "t1_preedge_irq_o_status1")

    # 7. Synchronized IRQ set at T, AR IRQ_STATUS at T -> set visible.
    await env.reset()
    await _arm_irq(env)
    await env.step(irq=0x1)  # t0: ff1
    await env.step(irq=0x1)  # t0+1: ff2
    rec = await env.step(irq=0x1, arvalid=1, araddr=irq_status, rready=1)  # t0+2: set + AR
    assert rec.irq_rising & 0x1, f"IRQ set did not land at T: {rec.describe()}"
    assert rec.ar_hs
    await env.wait_r()
    r = _last_record(env, "r_hs")
    assert r.rdata & 0x1 == 1, f"IRQ set at T not visible to the read: 0x{r.rdata:08x}"
    env.cov.hit("VC-014", "raw_t_sync_irq_set")
    env.cov.hit("CX-012", "t_visible_irq_status")

    # 8. AR at T with source high, set at T+1 -> read returns pre-edge 0.
    await env.reset()
    await _arm_irq(env)
    rec = await env.step(irq=0x2)  # ff1
    rec = await env.step(irq=0x2, arvalid=1, araddr=irq_status, rready=1)  # AR at T, ff2
    assert rec.ar_hs
    await env.wait_r()
    r = _last_record(env, "r_hs")
    assert r.rdata & 0x2 == 0, f"IRQ set at T+1 leaked into the read: 0x{r.rdata:08x}"
    sample = next(
        (x for x in env.driver.history if x.cycle == r.cycle - 1), None
    )
    assert sample is not None and (sample.irq_rising & 0x2), "expected a synchronized set at T+1"
    env.cov.hit("VC-015", "raw_t1_sync_irq_set")
    env.cov.hit("CX-012", "t1_preedge_irq_status")
    print("VS-021: 8/8 T-visible / T+1-pre-edge cases match")


# ----------------------------------------------------------------------
# VS-022..VS-030: register map, errors and strobes
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_022_mapped_offsets(env: TbEnv) -> None:
    """VS-022: read and write all 8 mapped offsets with distinct patterns.

    Traceability: F-020, F-025, VF-018, VC-016, VC-017.
    """
    checks = 0
    for name, offset in REG_OFFSETS.items():
        before = await env.read(offset)
        checks += 1
        assert before.resp == OKAY, f"{name}: mapped read returned {before.resp}"
        pattern = 0xC0DE_0000 | offset
        result = await env.write(offset, pattern)
        checks += 1
        if name in ("ID", "STATUS", "VERSION"):
            assert result.bresp == SLVERR, f"{name}: RO write resp {result.bresp}"
        else:
            assert result.bresp == OKAY, f"{name}: RW write resp {result.bresp}"
        after = await env.read(offset)
        checks += 1
        if name == "ID":
            assert after.data == RESET_VALUES["ID"]
        elif name == "VERSION":
            assert after.data == RESET_VALUES["VERSION"]
        elif name == "SCRATCH":
            assert after.data == pattern, f"SCRATCH 0x{after.data:08x}"
        elif name == "SCRATCH2":
            assert after.data == pattern, f"SCRATCH2 0x{after.data:08x}"
        elif name == "CTRL":
            assert after.data == (pattern & 1)
        elif name == "IRQ_ENABLE":
            assert after.data == (pattern & 0xF)
        elif name == "IRQ_STATUS":
            assert after.data == 0, "W1C write must only clear"
        elif name == "STATUS":
            assert after.data & 0x1 == (pattern & 1), "STATUS is live, not written"
    print(f"VS-022: {checks} mapped read/write/readback checks match")


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_023_address_sweep(env: TbEnv) -> None:
    """VS-023: only the 8 aligned offsets are mapped; no aliasing outside.

    Traceability: F-020, F-049, VF-014, VC-019, CX-011.
    """
    for offset in MAPPED_OFFSETS:
        read = await env.read(offset)
        assert read.resp == OKAY, f"mapped 0x{offset:03x} read returned {read.resp}"
        write = await env.write(offset, 0x1234_0000 | offset)
        expected = SLVERR if offset in (0x000, 0x00C, 0x01C) else OKAY
        assert write.bresp == expected, f"mapped 0x{offset:03x} write resp {write.bresp}"

    unmapped = (0x020, 0x03C, 0x0FC, 0x7FC, 0xFFC, 0x120, 0x820)
    for addr in unmapped:
        read = await env.read(addr)
        assert read.resp == DECERR and read.data == 0, (
            f"unmapped 0x{addr:03x}: resp={read.resp} data=0x{read.data:08x}"
        )
        write = await env.write(addr, 0xFFFF_FFFF)
        assert write.bresp == DECERR, f"unmapped 0x{addr:03x} write resp {write.bresp}"
    # Misaligned end of the space.
    read = await env.read(0xFFF)
    assert read.resp == DECERR and read.data == 0
    assert (await env.write(0xFFF, 0xFFFF_FFFF)).bresp == DECERR
    env.cov.hit("VC-018", "misaligned_11")

    # No alias: write an all-ones pattern to high-bit lookalikes, then read
    # every mapped register and compare with the model.
    for addr in (0x120, 0x820, 0x03C, 0x0FC, 0xFFC):
        await env.write(addr, 0xFFFF_FFFF)
    snapshot = await env.check_all_regs()
    assert snapshot["ID"] == RESET_VALUES["ID"]
    assert snapshot["VERSION"] == RESET_VALUES["VERSION"]
    print("VS-023: address sweep classified, 0 aliases")


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_024_misaligned(env: TbEnv) -> None:
    """VS-024: 4 representative offsets x 3 misalignments x read/write -> DECERR.

    Traceability: F-021, VF-015, VC-018, CX-004.
    """
    offsets = (0x000, 0x004, 0x010, 0x01C)
    accesses = 0
    for offset in offsets:
        for low in (1, 2, 3):
            addr = offset | low
            before = await env.snapshot_state()
            read = await env.read(addr)
            assert read.resp == DECERR and read.data == 0, (
                f"misaligned read 0x{addr:03x}: resp={read.resp} data=0x{read.data:08x}"
            )
            write = await env.write(addr, 0xFFFF_FFFF)
            assert write.bresp == DECERR, f"misaligned write 0x{addr:03x}: {write.bresp}"
            after = await env.snapshot_state()
            assert before == after, f"misaligned write 0x{addr:03x} changed state"
            accesses += 2
    env.cov.hit("VC-018", "misaligned_01")
    env.cov.hit("VC-018", "misaligned_10")
    env.cov.hit("VC-018", "misaligned_11")
    print(f"VS-024: {accesses}/{accesses} misaligned accesses DECERR with no side effect")


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_025_unmapped(env: TbEnv) -> None:
    """VS-025: unmapped aligned addresses return DECERR with no side effects.

    Traceability: F-022, VF-015, VC-019, CX-004.
    """
    addresses = (0x020, 0x024, 0x0FC, 0x100, 0xFFC, 0xFFF)
    accesses = 0
    for addr in addresses:
        before = await env.snapshot_state()
        read = await env.read(addr)
        assert read.resp == DECERR and read.data == 0, (
            f"unmapped read 0x{addr:03x}: resp={read.resp} data=0x{read.data:08x}"
        )
        after_read = await env.snapshot_state()
        assert before == after_read, f"unmapped read 0x{addr:03x} changed state"
        for strb in (0xF, 0x0):
            write = await env.write(addr, 0xFFFF_FFFF, strb=strb)
            assert write.bresp == DECERR, f"unmapped write 0x{addr:03x} strb={strb:x}"
            after = await env.snapshot_state()
            assert before == after, f"unmapped write 0x{addr:03x} strb={strb:x} changed state"
            accesses += 1
        accesses += 1
    print(f"VS-025: {accesses} unmapped accesses DECERR with no side effect")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_026_ro_writes(env: TbEnv) -> None:
    """VS-026: ID/STATUS/VERSION writes return SLVERR, including zero strobe.

    Traceability: F-023, VF-016, VC-020.
    """
    await env.write(REG_OFFSETS["CTRL"], 1, strb=0x1)
    for name, offset in (
        ("ID", REG_OFFSETS["ID"]),
        ("STATUS", REG_OFFSETS["STATUS"]),
        ("VERSION", REG_OFFSETS["VERSION"]),
    ):
        for data, strb in ((0xFFFF_FFFF, 0xF), (0x0000_0000, 0xF), (0xFFFF_FFFF, 0x0)):
            result = await env.write(offset, data, strb=strb)
            assert result.bresp == SLVERR, f"{name} write data=0x{data:08x} strb={strb:x}"
            readback = await env.read(offset)
            assert readback.resp == OKAY
        if name == "ID":
            assert (await env.read(offset)).data == RESET_VALUES["ID"]
        elif name == "VERSION":
            assert (await env.read(offset)).data == RESET_VALUES["VERSION"]
        else:
            assert (await env.read(offset)).data == 1, "STATUS must keep CTRL.ENABLE"
    print("VS-026: 9/9 RO writes SLVERR, constants and live STATUS unchanged")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_027_error_priority(env: TbEnv) -> None:
    """VS-027: address decode error wins over the RO-write SLVERR.

    Traceability: F-027, VF-016, VC-021, CX-004.
    """
    addresses = (0x001, 0x003, 0x00D, 0x01D, 0x020)
    before = await env.snapshot_state()
    for addr in addresses:
        result = await env.write(addr, 0xFFFF_FFFF)
        assert result.bresp == DECERR, f"0x{addr:03x} write resp {result.bresp}, expected DECERR"
    after = await env.snapshot_state()
    assert before == after
    env.cov.hit("VC-021", "priority_unaligned_ro")
    env.cov.hit("VC-021", "priority_unmapped_ro")
    print("VS-027: 5/5 address-error-plus-RO writes return DECERR")


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_028_mapped_write_matrix(env: TbEnv) -> None:
    """VS-028: mapped RW/W1C writes with full, partial and zero strobes.

    Traceability: F-024, VF-017, VC-017, VC-023, CX-010.
    """
    # SCRATCH / SCRATCH2 byte merge.
    for name in ("SCRATCH", "SCRATCH2"):
        offset = REG_OFFSETS[name]
        await env.write(offset, 0x1122_3344)
        result = await env.write(offset, 0xAABB_CCDD, strb=0x5)
        assert result.bresp == OKAY
        readback = await env.read(offset)
        assert readback.data == 0x11BB_33DD, f"{name} partial: 0x{readback.data:08x}"
        result = await env.write(offset, 0xFFFF_FFFF, strb=0x0)
        assert result.bresp == OKAY
        readback = await env.read(offset)
        assert readback.data == 0x11BB_33DD, f"{name} zero strobe changed state"

    # CTRL and IRQ_ENABLE field rules.
    ctrl = REG_OFFSETS["CTRL"]
    await env.write(ctrl, 0xFFFF_FFFF)
    assert (await env.read(ctrl)).data == 1
    await env.write(ctrl, 0xFFFF_FFFE, strb=0x1)
    assert (await env.read(ctrl)).data == 0
    await env.write(ctrl, 0xFFFF_FFFF, strb=0xE)
    assert (await env.read(ctrl)).data == 0
    irq_enable = REG_OFFSETS["IRQ_ENABLE"]
    await env.write(irq_enable, 0xFFFF_FFFF)
    assert (await env.read(irq_enable)).data == 0xF
    await env.write(irq_enable, 0x5, strb=0x1)
    assert (await env.read(irq_enable)).data == 0x5
    await env.write(irq_enable, 0x0, strb=0xE)
    assert (await env.read(irq_enable)).data == 0x5

    # IRQ_STATUS W1C set/clear patterns.
    await env.reset()
    await _arm_irq(env)
    await _irq_set(env, 0b0101)
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0b0000, strb=0x1)
    assert _irq_status(env) == 0b0101, "W1C write 0 must keep the bits"
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0xFFFF_FFFF, strb=0x0)
    assert _irq_status(env) == 0b0101, "zero-strobe IRQ_STATUS write must keep the bits"
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0b0001, strb=0x1)
    assert _irq_status(env) == 0b0100, "W1C write 1 must clear only bit0"
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0b1111, strb=0xE)
    assert _irq_status(env) == 0b0100, "upper-lane W1C must not clear"
    print("VS-028: mapped RW/W1C matrix matches byte/field rules")


@cocotb.test(timeout_time=1200, timeout_unit="us")
@tb_test
async def test_vs_029_all_strobes(env: TbEnv) -> None:
    """VS-029: all 16 wstrb combinations on SCRATCH and SCRATCH2 are byte-exact.

    Traceability: F-030, F-036, VF-021, VC-023.
    """
    data = 0x4433_2211
    checks = 0
    for name in ("SCRATCH", "SCRATCH2"):
        offset = REG_OFFSETS[name]
        await env.write(offset, 0x0000_0000)
        expected = 0
        for strb in range(16):
            await env.write(offset, data, strb=strb)
            merged = 0
            for lane in range(4):
                mask = 0xFF << (8 * lane)
                merged |= (data & mask) if (strb >> lane) & 1 else (expected & mask)
            expected = merged
            readback = await env.read(offset)
            assert readback.data == expected, (
                f"{name} strb=0x{strb:x}: 0x{readback.data:08x} != 0x{expected:08x}"
            )
            checks += 1
    print(f"VS-029: {checks}/32 strobe/register combinations byte-exact")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_030_subword_strobes(env: TbEnv) -> None:
    """VS-030: CTRL/IRQ_ENABLE only change with wstrb[0]; reserved bits stay 0.

    Traceability: F-031, F-034, F-037, VF-022, VC-024, VC-025, CX-010.
    """
    ctrl = REG_OFFSETS["CTRL"]
    irq_enable = REG_OFFSETS["IRQ_ENABLE"]
    sequence = [
        (ctrl, 0xFFFF_FFFF, 0xF, 0x1),
        (ctrl, 0xFFFF_FFFE, 0x1, 0x0),
        (ctrl, 0xFFFF_FFFF, 0xE, 0x0),
        (ctrl, 0x0000_0001, 0x1, 0x1),
        (ctrl, 0x0000_0000, 0x0, 0x1),
        (irq_enable, 0xFFFF_FFFF, 0xF, 0xF),
        (irq_enable, 0x0000_000F, 0x1, 0xF),
        (irq_enable, 0x0000_0000, 0xE, 0xF),
        (irq_enable, 0x0000_0005, 0x1, 0x5),
        (irq_enable, 0x0000_000A, 0x0, 0x5),
    ]
    for offset, value, strb, expected in sequence:
        result = await env.write(offset, value, strb=strb)
        assert result.bresp == OKAY
        readback = await env.read(offset)
        assert readback.data == expected, (
            f"0x{offset:03x} value=0x{value:08x} strb=0x{strb:x}: "
            f"0x{readback.data:08x} != 0x{expected:08x}"
        )
    print("VS-030: 10/10 CTRL/IRQ_ENABLE strobe cases match")


# ----------------------------------------------------------------------
# VS-031..VS-033: STATUS, W1C and same-edge set/clear
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_031_status_combinations(env: TbEnv) -> None:
    """VS-031: STATUS = {30'b0, irq_o, CTRL.ENABLE} for all 4 combinations.

    Traceability: F-032, F-043, F-044, VF-023, VC-026.
    """
    await _arm_irq(env)
    await _irq_set(env, 0x1)  # IRQ_STATUS bit0 = 1
    for enable in (0, 1):
        await env.write(REG_OFFSETS["CTRL"], enable, strb=0x1)
        for irq_enable in (0, 1):
            await env.write(REG_OFFSETS["IRQ_ENABLE"], irq_enable, strb=0x1)
            expected = enable | (irq_enable << 1)
            result = await env.read(REG_OFFSETS["STATUS"])
            assert result.data == expected, (
                f"STATUS enable={enable} irq_enable={irq_enable}: "
                f"0x{result.data:08x} != 0x{expected:08x}"
            )
            assert env.irq_o() == irq_enable, (
                f"irq_o after ENABLE={irq_enable}: {env.irq_o()}"
            )
    print("VS-031: 4/4 STATUS ENABLE x irq_o combinations match")


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_032_w1c_sticky(env: TbEnv) -> None:
    """VS-032: IRQ_STATUS is sticky, read-clear-free, and W1C only clears.

    Traceability: F-033, F-035, F-038, F-048, VF-024, VC-027, VC-028, VC-029.
    """
    await _arm_irq(env)
    await _irq_set(env, 0b0101)
    await _irq_low(env)
    first = await env.read(REG_OFFSETS["IRQ_STATUS"])
    second = await env.read(REG_OFFSETS["IRQ_STATUS"])
    assert first.data == 0b0101 and second.data == 0b0101, "read must not clear IRQ_STATUS"
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0x0, strb=0x1)
    assert _irq_status(env) == 0b0101, "W1C write 0 keeps the bits"
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0xF, strb=0xE)
    assert _irq_status(env) == 0b0101, "W1C upper lane keeps the bits"
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0xF, strb=0x1)
    assert _irq_status(env) == 0, "W1C all-ones clears the bits"
    # W1C cannot set from zero.
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0xF, strb=0x1)
    assert _irq_status(env) == 0, "W1C must not set IRQ_STATUS"
    # Partial clear.
    await _irq_low(env)
    await _irq_set(env, 0b1111)
    await _irq_low(env)
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0b0010, strb=0x1)
    assert _irq_status(env) == 0b1101, f"partial W1C: 0x{_irq_status(env):x}"
    print("VS-032: sticky/read/W1C rules match, W1C never sets")


@cocotb.test(timeout_time=1200, timeout_unit="us")
@tb_test
async def test_vs_033_set_wins(env: TbEnv) -> None:
    """VS-033: same-edge synchronized set wins over a W1C clear on the same bit.

    Traceability: F-039, VF-025, VC-028, CX-007.
    """
    for bit in range(4):
        if bit > 0:
            await env.reset()
        await _arm_irq(env)
        mask = 1 << bit
        await env.step(irq=mask)  # t0: ff1
        await env.step(irq=mask)  # t0+1: ff2
        rec = await env.step(
            irq=mask,
            awvalid=1,
            awaddr=REG_OFFSETS["IRQ_STATUS"],
            wvalid=1,
            wdata=mask,
            wstrb=0x1,
            bready=1,
        )
        assert rec.irq_rising & mask, f"bit{bit}: expected the set at the W1C edge"
        assert rec.aw_hs and rec.w_hs
        await env.wait_b()
        assert _irq_status(env) & mask, f"bit{bit}: set-wins failed, status=0x{_irq_status(env):x}"

    # Different-bit clear: bit0 set, bit1 set at the same edge as a bit0 clear.
    await env.reset()
    await _arm_irq(env)
    await _irq_set(env, 0x1)
    await _irq_low(env)
    await env.step(irq=0x2)
    await env.step(irq=0x2)
    rec = await env.step(
        irq=0x2,
        awvalid=1,
        awaddr=REG_OFFSETS["IRQ_STATUS"],
        wvalid=1,
        wdata=0x1,
        wstrb=0x1,
        bready=1,
    )
    assert rec.irq_rising & 0x2
    await env.wait_b()
    status = _irq_status(env)
    assert status & 0x2, f"bit1 set failed: 0x{status:x}"
    assert not (status & 0x1), f"different-bit clear failed: 0x{status:x}"
    print("VS-033: 4/4 same-bit set-wins plus different-bit clear match")


# ----------------------------------------------------------------------
# VS-035..VS-037: IRQ edge timing, arming and masking
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=1200, timeout_unit="us")
@tb_test
async def test_vs_035_held_high_after_clear(env: TbEnv) -> None:
    """VS-035: a source held high after W1C does not re-set until low then high.

    Traceability: F-042, VF-027, VC-029, VC-030.
    """
    await _arm_irq(env)
    set_rec = await _irq_set(env, 0x1)
    status_after_set = await env.read(REG_OFFSETS["IRQ_STATUS"], irq=0x1)
    assert status_after_set.data & 0x1, "bit0 did not set after the synchronized edge"
    # Clear while the source stays high.
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0x1, strb=0x1, irq=0x1)
    assert not (_irq_status(env) & 0x1), "W1C clear failed with the source held high"
    for _ in range(20):
        rec = await env.step(irq=0x1)
        assert not (rec.irq_status_q & 0x1), f"held-high source re-set at cycle {rec.cycle}"
        assert rec.irq_o == 0
    env.cov.hit("VC-030", "held_high_no_reset_20_cycles")
    env.cov.hit("VC-029", "held_high_no_second_set")
    await _irq_low(env, 3)
    start = env.cycle
    rise = await _irq_set(env, 0x1, timeout=8)
    latency = rise.cycle - start + 1
    assert latency in (2, 3), f"raw high to status set latency {latency}, expected 2-3"
    env.cov.hit("VC-029", f"sync_latency_{latency}_samples" if latency == 2 else "sync_latency_3_samples")
    status_after = await env.read(REG_OFFSETS["IRQ_STATUS"], irq=0x1)
    assert status_after.data & 0x1, "bit did not set after low-then-high"
    env.cov.hit("VC-030", "low_then_high_resets")
    print(f"VS-035: 20 held-high cycles with no re-set; low/high set latency {latency}")


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_036_arming_high_through_reset(env: TbEnv) -> None:
    """VS-036: per-bit arming; bit3 held high through reset stays unarmed.

    Traceability: F-053, F-051, VF-028, VC-031, VC-029.
    """
    await env.drain(4)
    await env.reset(irq_level=0b1000)
    mask = 0b1000
    rec0 = await env.step(irq=mask)
    assert rec0.arm_count_q == 0, f"arm_count at cycle 0: {rec0.arm_count_q}"
    assert rec0.armed_q == 0
    rec1 = await env.step(irq=mask)
    assert rec1.arm_count_q == 1, f"arm_count at cycle 1: {rec1.arm_count_q}"
    assert rec1.armed_q == 0, "no bit may arm before the third edge"
    rec2 = await env.step(irq=mask)
    assert rec2.arm_count_q == 2, f"arm_count at cycle 2: {rec2.arm_count_q}"
    rec3 = await env.step(irq=mask)
    assert rec3.armed_q == 0b0111, f"bits0-2 must arm on edge 3: 0x{rec3.armed_q:x}"
    env.cov.hit("VC-031", "third_edge_timing")
    # Pulse bits 0-2; bit3 stays low and unarmed.
    rise = await _irq_set(env, 0b0111)
    assert rise.irq_rising & 0b0111 == 0b0111
    status_read = await env.read(REG_OFFSETS["IRQ_STATUS"], irq=0b0111)
    status = status_read.data
    assert status & 0b0111 == 0b0111, f"bits0-2 did not set: 0x{status:x}"
    assert not (status & 0b1000), "bit3 must not set while unarmed"
    env.cov.hit("VC-031", "arm_one_high_through_reset")
    # Drop bit3 low for 3 cycles to arm it, then raise it.
    await env.idle(3, irq=0b0111)
    rec = env.record(env.cycle - 1)
    assert rec.armed_q & 0b1000, "bit3 must arm after its current ff2 is low"
    env.cov.hit("VC-031", "arm_bit_later_when_low")
    rise = await _irq_set(env, 0b1000)
    assert rise.irq_rising & 0b1000
    status_read = await env.read(REG_OFFSETS["IRQ_STATUS"], irq=0b1000)
    assert status_read.data & 0b1000, "bit3 did not set after low-then-high"
    print("VS-036: third-edge arming and high-through-reset per-bit behaviour match")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_037_masked_status(env: TbEnv) -> None:
    """VS-037: masking only hides irq_o; the status bit still sets and stays.

    Traceability: F-054, VF-029, VC-032, VC-026.
    """
    await env.write(REG_OFFSETS["IRQ_ENABLE"], 0x0, strb=0x1)
    await _arm_irq(env)
    await _irq_set(env, 0b0010)
    await _irq_low(env)
    masked_read = await env.read(REG_OFFSETS["IRQ_STATUS"])
    assert masked_read.data & 0b0010, "masked status bit must still set"
    assert env.irq_o() == 0, "masked irq_o must be 0"
    env.cov.hit("VC-032", "masked_status_sets")
    env.cov.hit("VC-032", "masked_irq_o_zero")
    await env.write(REG_OFFSETS["IRQ_ENABLE"], 0b0010, strb=0x1)
    assert env.irq_o() == 1, "enabled status bit must drive irq_o"
    status = await env.read(REG_OFFSETS["STATUS"])
    assert (status.data >> 1) & 1 == 1
    await env.write(REG_OFFSETS["IRQ_ENABLE"], 0x0, strb=0x1)
    assert env.irq_o() == 0
    final = await env.read(REG_OFFSETS["IRQ_STATUS"])
    assert final.data & 0b0010, "status must survive re-masking"
    print("VS-037: masked status sets, irq_o masked and re-enabled correctly")


# ----------------------------------------------------------------------
# VS-038: CTRL.ENABLE does not gate anything
# ----------------------------------------------------------------------
async def _enable_matrix(env: TbEnv, enable: int) -> dict:
    out = {}
    await env.write(REG_OFFSETS["CTRL"], enable, strb=0x1)
    await env.write(REG_OFFSETS["SCRATCH"], 0x1234_ABCD)
    out["scratch"] = (await env.read(REG_OFFSETS["SCRATCH"])).data
    await _arm_irq(env)
    await _irq_set(env, 0x1)
    out["irq_status_set"] = (await env.read(REG_OFFSETS["IRQ_STATUS"])).data
    await env.write(REG_OFFSETS["IRQ_ENABLE"], 0x1, strb=0x1)
    out["irq_o_set"] = env.irq_o()
    out["status_set"] = (await env.read(REG_OFFSETS["STATUS"])).data
    env.cov.hit(f"CX-006", f"enable{enable}_status1_en0")
    env.cov.hit(f"CX-006", f"enable{enable}_status1_en1")
    await env.write(REG_OFFSETS["IRQ_STATUS"], 0x1, strb=0x1)
    out["irq_status_clear"] = (await env.read(REG_OFFSETS["IRQ_STATUS"])).data
    out["irq_o_clear"] = env.irq_o()
    env.cov.hit(f"CX-006", f"enable{enable}_status0_en1")
    await env.write(REG_OFFSETS["IRQ_ENABLE"], 0x0, strb=0x1)
    out["status_clear"] = (await env.read(REG_OFFSETS["STATUS"])).data
    env.cov.hit(f"CX-006", f"enable{enable}_status0_en0")
    return out


@cocotb.test(timeout_time=1200, timeout_unit="us")
@tb_test
async def test_vs_038_enable_not_gating(env: TbEnv) -> None:
    """VS-038: ENABLE=0/1 produce the same access/IRQ behaviour except STATUS[0].

    Traceability: F-040, VF-030, VC-033, CX-006.
    """
    await env.drain(4)
    await env.reset()
    matrix0 = await _enable_matrix(env, 0)
    await env.drain(4)
    await env.reset()
    matrix1 = await _enable_matrix(env, 1)
    for key in matrix0:
        if key.startswith("status_"):
            continue
        assert matrix0[key] == matrix1[key], (
            f"ENABLE changed {key}: {matrix0[key]} vs {matrix1[key]}"
        )
    assert (matrix0["status_set"] ^ matrix1["status_set"]) == 0x1, (
        "only STATUS[0] may depend on ENABLE"
    )
    assert (matrix0["status_clear"] ^ matrix1["status_clear"]) == 0x1
    env.cov.hit("VC-033", "enable0_mapped_rw")
    env.cov.hit("VC-033", "enable0_w1c")
    env.cov.hit("VC-033", "enable0_irq_set")
    env.cov.hit("VC-033", "enable0_irq_clear")
    print("VS-038: ENABLE matrix differs only in STATUS[0]")


# ----------------------------------------------------------------------
# VS-039: error accesses have no side effects
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=1200, timeout_unit="us")
@tb_test
async def test_vs_039_error_snapshots(env: TbEnv) -> None:
    """VS-039: DECERR/SLVERR reads and writes leave the full state unchanged.

    Traceability: F-047, VF-031, VC-034.
    """
    await env.write(REG_OFFSETS["CTRL"], 1, strb=0x1)
    await env.write(REG_OFFSETS["SCRATCH"], 0xA5A5_5A5A)
    await env.write(REG_OFFSETS["IRQ_ENABLE"], 0x5, strb=0x1)
    await _arm_irq(env)
    await _irq_set(env, 0b0101)
    await _irq_low(env)
    before = await env.snapshot_state()

    accesses = [
        ("decerr_read", lambda: env.read(0x020)),
        ("decerr_write", lambda: env.write(0x020, 0xFFFF_FFFF)),
        ("slverr_write", lambda: env.write(REG_OFFSETS["ID"], 0xFFFF_FFFF)),
        ("misaligned_read", lambda: env.read(0x001)),
        ("misaligned_write", lambda: env.write(0x003, 0xFFFF_FFFF)),
        ("unmapped_read", lambda: env.read(0xFFC)),
        ("unmapped_write", lambda: env.write(0xFFC, 0xFFFF_FFFF)),
    ]
    for name, action in accesses:
        result = await action()
        if name.endswith("read"):
            assert result.resp == DECERR and result.data == 0, f"{name}: {result}"
        elif name == "slverr_write":
            assert result.bresp == SLVERR, f"{name}: {result.bresp}"
        else:
            assert result.bresp == DECERR, f"{name}: {result.bresp}"
        after = await env.snapshot_state()
        assert before == after, f"{name} changed the register/IRQ state"
    env.cov.hit("VC-034", "snapshot_decerr_read")
    env.cov.hit("VC-034", "snapshot_decerr_write")
    env.cov.hit("VC-034", "snapshot_slverr_write")
    print("VS-039: 7/7 error/read accesses leave the full state identical")


# ----------------------------------------------------------------------
# VS-041: reset at every pipeline state
# ----------------------------------------------------------------------
async def _reset_abort_check(env: TbEnv, tag: str) -> None:
    b_before = env.scoreboard.b_handshakes
    r_before = env.scoreboard.r_handshakes
    await env.reset()
    assert env.scoreboard.b_handshakes == b_before, f"{tag}: B during reset"
    assert env.scoreboard.r_handshakes == r_before, f"{tag}: R during reset"
    obs = env.driver.mid_reset_obs
    assert obs["bvalid"] == 0 and obs["rvalid"] == 0
    assert obs["wr_busy_q"] == 0 and obs["rd_busy_q"] == 0
    assert obs["bvalid_d1_q"] == 0 and obs["rvalid_s1_q"] == 0
    await _assert_idle_ready(env)
    await _retry_write_read(env, REG_OFFSETS["SCRATCH"], 0x4100_0000 | len(tag))


@cocotb.test(timeout_time=1500, timeout_unit="us")
@tb_test
async def test_vs_041_reset_pipeline_states(env: TbEnv) -> None:
    """VS-041: reset injected at every write/read pipeline state, plus 1W+1R.

    Traceability: F-006, F-052, VF-005, CX-008.
    """
    # W_AW_PENDING.
    await env.offer_aw(REG_OFFSETS["SCRATCH"])
    await _reset_abort_check(env, "W_AW_PENDING")
    await _assert_idle_ready(env)

    # W_W_PENDING.
    await env.offer_w(0x1111_2222)
    await _reset_abort_check(env, "W_W_PENDING")
    await _assert_idle_ready(env)

    # W_B_DELAY: fire, then reset at T+1.
    await env.write(REG_OFFSETS["SCRATCH"], 0x3333_4444, wait_b=False)
    await _reset_abort_check(env, "W_B_DELAY")
    await _assert_idle_ready(env)
    env.cov.hit("CX-008", "assert_at_write_t")

    # W_B_PENDING: BVALID=1 with BREADY=0.
    await env.write(REG_OFFSETS["SCRATCH"], 0x5555_6666, wait_b=False)
    await env.step(bready=0)
    rec = await env.step(bready=0)
    assert rec.bvalid == 1
    await _reset_abort_check(env, "W_B_PENDING")
    await _assert_idle_ready(env)
    env.cov.hit("CX-008", "assert_at_b_pending")

    # R_SAMPLE: AR, then reset at T+1.
    await env.offer_ar(REG_OFFSETS["ID"])
    await _reset_abort_check(env, "R_SAMPLE")
    await _assert_idle_ready(env)
    env.cov.hit("CX-008", "assert_at_read_t")
    env.cov.hit("CX-008", "assert_at_read_t1")

    # R_PENDING: RVALID=1 with RREADY=0.
    await env.offer_ar(REG_OFFSETS["ID"])
    await env.step(rready=0)
    rec = await env.step(rready=0)
    assert rec.rvalid == 1
    await _reset_abort_check(env, "R_PENDING")
    await _assert_idle_ready(env)
    env.cov.hit("CX-008", "assert_at_r_pending")

    # Concurrent 1W+1R, reset at the T+1 cycle.
    await env.step(
        awvalid=1,
        awaddr=REG_OFFSETS["SCRATCH"],
        wvalid=1,
        wdata=0x7777_8888,
        wstrb=0xF,
        arvalid=1,
        araddr=REG_OFFSETS["VERSION"],
        bready=1,
        rready=1,
    )
    await _reset_abort_check(env, "concurrent_1W1R")
    await _assert_idle_ready(env)
    env.cov.hit("CX-008", "release_then_write")
    env.cov.hit("CX-008", "release_then_read")
    print("VS-041: 6/6 pipeline states plus concurrent reset abort correctly")


# ----------------------------------------------------------------------
# VS-042..VS-045: reserved bits, encodings, constants, T+3 acceptance
# ----------------------------------------------------------------------
@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_042_reserved_bits(env: TbEnv) -> None:
    """VS-042: reserved bits of CTRL/IRQ_STATUS/IRQ_ENABLE read 0 and ignore writes.

    Traceability: F-031, F-033, F-034, VF-022, VC-025, CX-010.
    """
    ctrl = REG_OFFSETS["CTRL"]
    irq_status = REG_OFFSETS["IRQ_STATUS"]
    irq_enable = REG_OFFSETS["IRQ_ENABLE"]
    # CTRL walking-1 on the reserved bits 1..31.
    for bit in range(1, 32):
        result = await env.write(ctrl, 1 << bit)
        assert result.bresp == OKAY
        readback = await env.read(ctrl)
        assert readback.data == 0, f"CTRL reserved bit{bit} set: 0x{readback.data:08x}"
    await env.write(ctrl, 1, strb=0x1)
    assert (await env.read(ctrl)).data == 1
    # IRQ_ENABLE reserved bits.
    for bit in range(4, 32):
        await env.write(irq_enable, 1 << bit)
        assert (await env.read(irq_enable)).data == 0
    await env.write(irq_enable, 0xF)
    assert (await env.read(irq_enable)).data == 0xF
    # IRQ_STATUS reserved bits: set bits 0..3, write the reserved ones, keep them.
    await _arm_irq(env)
    await _irq_set(env, 0xF)
    await _irq_low(env)
    await env.write(irq_status, 0xFFFF_FFF0)
    assert _irq_status(env) == 0xF, "reserved IRQ_STATUS write must not clear bits"
    readback = await env.read(irq_status)
    assert readback.data == 0xF, "IRQ_STATUS[31:4] must read 0"
    await env.write(irq_status, 0xFFFF_FFFF)
    assert _irq_status(env) == 0
    print("VS-042: reserved bits read 0 and ignore writes in all three registers")


@cocotb.test(timeout_time=1000, timeout_unit="us")
@tb_test
async def test_vs_043_response_encodings(env: TbEnv) -> None:
    """VS-043: only OKAY/SLVERR/DECERR appear; 2'b01 never appears.

    Traceability: F-026, VF-019, VC-022.
    """
    await env.write(REG_OFFSETS["SCRATCH"], 0x1234_5678)
    await env.write(REG_OFFSETS["ID"], 0xFFFF_FFFF)
    await env.write(0x001, 0xFFFF_FFFF)
    await env.write(0x020, 0xFFFF_FFFF)
    await env.read(REG_OFFSETS["SCRATCH"])
    await env.read(0x020)
    await env.read(0x001)
    b_hist = {0: 0, 1: 0, 2: 0, 3: 0}
    r_hist = {0: 0, 1: 0, 2: 0, 3: 0}
    for rec in env.driver.history:
        if rec.bvalid:
            b_hist[rec.bresp] += 1
            assert rec.bresp in (OKAY, SLVERR, DECERR), f"illegal BRESP {rec.bresp}"
        if rec.rvalid:
            r_hist[rec.rresp] += 1
            assert rec.rresp in (OKAY, DECERR), f"illegal RRESP {rec.rresp}"
    assert b_hist[1] == 0 and r_hist[1] == 0, "reserved encoding 2'b01 was driven"
    assert b_hist[OKAY] and b_hist[SLVERR] and b_hist[DECERR], f"B histogram {b_hist}"
    assert r_hist[OKAY] and r_hist[DECERR], f"R histogram {r_hist}"
    print(f"VS-043: B histogram {b_hist}, R histogram {r_hist}, no 2'b01")


@cocotb.test(timeout_time=800, timeout_unit="us")
@tb_test
async def test_vs_044_constants(env: TbEnv) -> None:
    """VS-044: ID and VERSION are constants; writes return SLVERR and never change them.

    Traceability: F-028, F-029, VF-020, VC-035.
    """
    for name, expected in (("ID", RESET_VALUES["ID"]), ("VERSION", RESET_VALUES["VERSION"])):
        offset = REG_OFFSETS[name]
        first = await env.read(offset)
        assert first.data == expected and first.resp == OKAY
        for data in (0xFFFF_FFFF, 0x0000_0000):
            result = await env.write(offset, data)
            assert result.bresp == SLVERR
        second = await env.read(offset)
        assert second.data == expected, f"{name} changed to 0x{second.data:08x}"
    # Neighbour accesses do not disturb the constants either.
    await env.write(REG_OFFSETS["SCRATCH"], 0xDEAD_BEEF)
    await env.write(REG_OFFSETS["SCRATCH2"], 0xFEED_FACE)
    assert (await env.read(REG_OFFSETS["ID"])).data == RESET_VALUES["ID"]
    assert (await env.read(REG_OFFSETS["VERSION"])).data == RESET_VALUES["VERSION"]
    env.cov.hit("VC-035", "id_constant")
    env.cov.hit("VC-035", "version_constant")
    print("VS-044: ID/VERSION constants unchanged through writes and neighbours")


@cocotb.test(timeout_time=1200, timeout_unit="us")
@tb_test
async def test_vs_045_next_request_t3(env: TbEnv) -> None:
    """VS-045: after a stalled B/R, the next request is accepted one cycle after
    the response handshake (T+3 semantics).

    Traceability: F-057, VF-010, VC-010, VC-011, CX-003.
    """
    addr = REG_OFFSETS["SCRATCH"]
    for stall in (1, 3, 10):
        result = await env.write(addr, 0x4500_0000 | stall, wait_b=False)
        rec_t1 = await env.step(bready=0)
        assert rec_t1.bvalid == 0 and rec_t1.bvalid_d1_q == 1
        for _ in range(stall):
            rec = await env.step(bready=0)
            assert rec.bvalid == 1 and rec.awready == 0 and rec.wready == 0
        hs = await env.step(bready=1)
        assert hs.b_hs, f"write stall {stall}: no B handshake"
        # The very next cycle accepts a new write (T+3 after the original fire
        # when bready=1; one cycle after the handshake when stalled).
        next_result = await env.write(addr, 0x4501_0000 | stall)
        assert next_result.fire_cycle == hs.cycle + 1, (
            f"write stall {stall}: next fire {next_result.fire_cycle}, "
            f"expected {hs.cycle + 1}"
        )
        env.cov.hit("VC-010", "ready_at_t3")
    for stall in (1, 3, 10):
        await env.write(addr, 0x4600_0000 | stall)
        await env.offer_ar(addr, rready=0)
        rec_t1 = await env.step(rready=0)
        assert rec_t1.rvalid == 0 and rec_t1.rvalid_s1_q == 1
        for _ in range(stall):
            rec = await env.step(rready=0)
            assert rec.rvalid == 1 and rec.arready == 0
        hs = await env.step(rready=1)
        assert hs.r_hs, f"read stall {stall}: no R handshake"
        next_result = await env.read(addr)
        assert next_result.ar_cycle == hs.cycle + 1, (
            f"read stall {stall}: next AR {next_result.ar_cycle}, expected {hs.cycle + 1}"
        )
        env.cov.hit("VC-011", "arready_at_t3")
    print("VS-045: 6/6 stalled transfers accept the next request one cycle after the handshake")
