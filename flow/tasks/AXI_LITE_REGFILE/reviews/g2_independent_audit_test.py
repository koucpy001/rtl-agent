#!/usr/bin/env python3
"""Independent G2 audit for AXI_LITE_REGFILE.

Reviewer-owned checks, run with:

    python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews \
        -p 'g2_independent_audit_test.py' -v

The tests do not edit S0-S3 artifacts. They:
  * verify S3/input hashes against the S3 manifest;
  * verify F-001..F-057 traceability and hook definitions;
  * verify the exact 2-cycle equations, pulse/no-alias, busy coverage;
  * run an independent cycle/control model of the S3 equations to check the
    T/T+1/T+2/T+3 timing, read-after-write T/T+1, W1C set-wins, one-outstanding
    and throughput.
"""

from __future__ import annotations

import hashlib
import re
import unittest
from dataclasses import dataclass
from pathlib import Path

TASK = Path(__file__).resolve().parents[1]
S3 = TASK / "S3_microarch"

MICROARCH = S3 / "microarch.md"
FSM = S3 / "fsm.md"
TIMING = S3 / "timing.md"
CODING = S3 / "coding_plan.md"
GRILL = S3 / "grill.md"
MANIFEST = S3 / "manifest.yaml"

SPEC = TASK / "S1_spec" / "spec.md"
REGMAP = TASK / "S1_spec" / "regmap.yaml"
MODEL = TASK / "S1_spec" / "model.py"
OPENQ = TASK / "S1_spec" / "open_questions.md"
ARCH = TASK / "S2_arch" / "architecture.md"
DECISION = TASK / "S2_arch" / "decision.md"
GATES = TASK / "gates.yaml"
TASK_YAML = TASK / "task.yaml"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


class TestHashesAndManifest(unittest.TestCase):
    def test_manifest_hashes_match(self) -> None:
        # Manifest is authoritative for the reviewed revision.
        m = text(MANIFEST)
        # grill.md is an evidence entry, not an output; the manifest records
        # only its existence. Hash the 6 inputs and 4 outputs here.
        paths = {
            "microarch.md": MICROARCH,
            "fsm.md": FSM,
            "timing.md": TIMING,
            "coding_plan.md": CODING,
            "../S1_spec/spec.md": SPEC,
            "../S1_spec/regmap.yaml": REGMAP,
            "../S1_spec/model.py": MODEL,
            "../S1_spec/open_questions.md": OPENQ,
            "../S2_arch/architecture.md": ARCH,
            "../S2_arch/decision.md": DECISION,
        }
        self.assertTrue(GRILL.exists(), "grill.md evidence missing")
        for rel, path in paths.items():
            # Find the hash line that is associated with this path in the
            # manifest. The YAML is simple enough for a line-oriented scan.
            lines = m.splitlines()
            found = None
            for i, line in enumerate(lines):
                if line.strip() == f"- path: {rel}":
                    for follow in lines[i + 1 : i + 4]:
                        mt = re.search(r"sha256:\s*([0-9a-f]{64})", follow)
                        if mt:
                            found = mt.group(1)
                            break
                    break
            self.assertIsNotNone(found, f"manifest hash missing for {rel}")
            self.assertEqual(found, sha256(path), f"hash mismatch for {rel}")

    def test_manifest_status_and_no_blockers(self) -> None:
        m = text(MANIFEST)
        self.assertRegex(m, r"(?m)^status:\s*ready_for_review\s*$", "S3 not ready_for_review")
        self.assertRegex(m, r"(?m)^open_questions:\s*\[\]\s*$", "open questions not empty")
        self.assertRegex(m, r"(?m)^blockers:\s*\[\]\s*$", "blockers not empty")
        self.assertRegex(m, r"(?m)^gate:\s*G2\s*$", "S3 gate is not G2")

    def test_g2_pending_and_g1_two_cycle_note(self) -> None:
        g = text(GATES)
        self.assertRegex(g, r"G2:\s*\n\s*status:\s*pending", "G2 must remain pending")
        self.assertIn("2-cycle", g)
        self.assertIn("read-after-write", g)

    def test_no_rtl_or_tb_in_s3(self) -> None:
        files = sorted(p.name for p in S3.iterdir() if p.is_file())
        self.assertEqual(
            files,
            ["coding_plan.md", "fsm.md", "grill.md", "manifest.yaml", "microarch.md", "timing.md"],
            "unexpected file in S3_microarch",
        )
        # No RTL/TB anywhere under the task directory before S5/S6.
        for pattern in ("*.sv", "*.v", "*.svh", "*.vh"):
            self.assertEqual(list(TASK.rglob(pattern)), [], f"unexpected {pattern} under task")
        for stage in ("S5_rtl", "S6_tb"):
            d = TASK / stage
            if d.exists():
                extra = [p.name for p in d.iterdir() if p.name != "manifest.yaml"]
                self.assertEqual(extra, [], f"{stage} has pre-G2 content: {extra}")


class TestTraceability(unittest.TestCase):
    def test_all_f_requirements_once(self) -> None:
        m = text(MICROARCH)
        section = m.split("## 13.", 1)[1].split("## 14.", 1)[0]
        # Count only actual table rows (`| \`F-xxx\` |`), not references in
        # prose such as "F-001…F-057".
        ids = re.findall(r"(?m)^\|\s*`F-(\d{3})`", section)
        self.assertEqual(len(ids), 57, f"expected 57 F rows, found {len(ids)}")
        self.assertEqual(ids, [f"{i:03d}" for i in range(1, 58)], "F rows not 001..057 in order")

    def test_hooks_defined(self) -> None:
        m = text(MICROARCH)
        section = m.split("## 13.", 1)[1].split("## 14.", 1)[0]
        hooks = set(re.findall(r"VH-[A-Z0-9-]+", section))
        self.assertTrue(hooks, "no VH hooks in traceability table")
        coding = text(CODING)
        coding_hooks = set(re.findall(r"VH-[A-Z0-9-]+", coding))
        missing = hooks - coding_hooks
        self.assertEqual(missing, set(), f"traceability hooks not defined in coding_plan: {missing}")

    def test_grill_has_required_topics(self) -> None:
        g = text(GRILL)
        for needle in (
            "W_IDLE",
            "W_AW_PENDING",
            "W_W_PENDING",
            "W_B_DELAY",
            "W_B_PENDING",
            "R_IDLE",
            "R_SAMPLE",
            "R_PENDING",
            "0.333",
            "0.667",
            "one-cycle",
            "alias",
            "set-wins",
            "read-after-write",
            "T+3",
        ):
            self.assertIn(needle, g, f"grill missing {needle}")
        # 24 questions, all resolved.
        qids = re.findall(r"GQ-S3-(\d{2})", g)
        self.assertGreaterEqual(len(set(qids)), 24)
        self.assertEqual(g.count("| resolved |"), 24)


class TestEquations(unittest.TestCase):
    def test_ready_equations_are_per_channel(self) -> None:
        m = text(MICROARCH)
        self.assertIn("awready = rst_ni & ~aw_pending_q & ~wr_busy_q", m)
        self.assertIn("wready  = rst_ni & ~w_pending_q  & ~wr_busy_q", m)
        self.assertIn("arready = rst_ni & ~rd_busy_q", m)
        # The task-summary shorthand must not be implemented literally.
        self.assertIn("任务摘要用 `~aw_pending & ~w_pending` 简写", m)
        self.assertIn("`awready` 只看 `aw_pending_q`", m)
        self.assertIn("`wready` 只看 `w_pending_q`", m)

    def test_pulse_and_no_alias(self) -> None:
        m = text(MICROARCH)
        c = text(CODING)
        for needle in (
            "bvalid_d1_q <= wr_valid",
            "rvalid_s1_q <= ar_hs",
            "bvalid` 只能来自 `bvalid_q`",
            "rvalid` 只能来自 `rvalid_q`",
            "bvalid_d1_q`/`rvalid_s1_q` 是内部 stage-1",
        ):
            self.assertIn(needle, m, f"microarch missing: {needle}")
        for needle in (
            "assign bvalid  = bvalid_q;",
            "assign rvalid  = rvalid_q;",
            "assign bresp   = bresp_q;",
            "assign rdata   = rdata_q;",
            "assign rresp   = rresp_q;",
            "assign rd_valid = rvalid_s1_q;",
        ):
            self.assertIn(needle, c, f"coding plan missing: {needle}")
        self.assertNotIn("assign bvalid  = bvalid_d1_q", c)
        self.assertNotIn("assign rvalid  = rvalid_s1_q", c)

    def test_busy_equations(self) -> None:
        m = text(MICROARCH)
        self.assertIn("wr_busy_q   <= wr_valid | (wr_busy_q & ~b_hs)", m)
        self.assertIn("rd_busy_q   <= ar_hs | (rd_busy_q & ~r_hs)", m)
        # T+3 claim.
        self.assertIn("下一请求不早于 T+3", m)
        self.assertIn("T+1、T+2 为 0", m)

    def test_w1c_set_wins_expression(self) -> None:
        m = text(MICROARCH)
        self.assertIn("irq_status_q <= (irq_status_q & ~irq_clear) | irq_rising", m)
        self.assertIn("set=1、clear=1 时 next=1", m)
        self.assertIn("clear-priority", m)
        # Ensure the wrong clear-priority order is explicitly rejected.
        self.assertIn("不得使用", m)

    def test_read_mux_independent_of_write(self) -> None:
        m = text(MICROARCH)
        section = m.split("## 10.", 1)[1].split("## 11.", 1)[0]
        self.assertIn("不引用 `wr_valid`、`wr_addr`、`wr_data`、`wr_strb`", section)
        self.assertIn("T 的写", section)
        self.assertIn("T+1 的写", section)

    def test_fsm_transition_coverage(self) -> None:
        f = text(FSM)
        for needle in (
            "| `W_IDLE` | `~aw_hs & ~w_hs` | `W_IDLE` |",
            "| `W_IDLE` | `aw_hs & ~w_hs` | `W_AW_PENDING` |",
            "| `W_IDLE` | `~aw_hs & w_hs` | `W_W_PENDING` |",
            "| `W_IDLE` | `aw_hs & w_hs` | `W_B_DELAY` |",
            "| `W_AW_PENDING` | `w_hs` | `W_B_DELAY` |",
            "| `W_W_PENDING` | `aw_hs` | `W_B_DELAY` |",
            "| `W_B_PENDING` | `~bready` | `W_B_PENDING` |",
            "| `W_B_PENDING` | `bready` | `W_IDLE` |",
            "| `R_IDLE` | `ar_hs` | `R_SAMPLE` |",
            "| `R_SAMPLE` | 无条件（T+1 沿） | `R_PENDING` |",
            "| `R_PENDING` | `~rready` | `R_PENDING` |",
            "| `R_PENDING` | `rready` | `R_IDLE` |",
            "| 任意非法 | `rst_ni=0` | `W_IDLE` |",
            "| 任意非法 | `rst_ni=1` | 见 §7 |",
        ):
            self.assertIn(needle, f, f"FSM transition missing: {needle}")
        self.assertIn("### 4.4 B 反压", f)
        self.assertIn("## 7. 非法状态与恢复", f)
        self.assertIn("## 8. 复位行为", f)
        self.assertIn("## 9. 活性与死锁检查", f)

    def test_read_stage1_details(self) -> None:
        m = text(MICROARCH)
        for needle in (
            "rdata_s1 = rd_data",
            "rresp_s1 = rd_resp",
            "是 T+1 stage-1 组合 sample",
            "不是 flop",
            "rd_valid = rvalid_s1_q",
            "rdata_q  <= rdata_s1",
            "rresp_q  <= rresp_s1",
            "rvalid_q <= rvalid_s1_q",
            "one-cycle pulse",
        ):
            self.assertIn(needle, m, f"read stage-1 detail missing: {needle}")
        self.assertIn("只宽 1 拍", text(CODING))
        self.assertIn("只宽 1 拍", text(FSM))

    def test_timing_numbers(self) -> None:
        t = text(TIMING)
        for needle in ("0.333", "0.667", "T+2", "T+3", "2.3", "5.0", "100 MHz", "LUT4"):
            self.assertIn(needle, t, f"timing missing {needle}")
        self.assertIn("不是 STA", t)
        m = text(MICROARCH) + text(CODING)
        self.assertIn("201 FF", m)
        self.assertIn("340 LUT4", m)


# ---------------------------------------------------------------------------
# Independent cycle/control model of the S3 equations
# ---------------------------------------------------------------------------

OKAY, SLVERR, DECERR = 0, 2, 3

ADDR_ID = 0x000
ADDR_SCRATCH = 0x004
ADDR_CTRL = 0x008
ADDR_STATUS = 0x00C
ADDR_IRQ_STATUS = 0x010
ADDR_IRQ_ENABLE = 0x014
ADDR_SCRATCH2 = 0x018
ADDR_VERSION = 0x01C


def merge_bytes(old: int, new: int, strb: int) -> int:
    result = 0
    for lane in range(4):
        mask = 0xFF << (8 * lane)
        result |= (new if (strb >> lane) & 1 else old) & mask
    return result & 0xFFFF_FFFF


@dataclass
class In:
    awvalid: int = 0
    awaddr: int = 0
    wvalid: int = 0
    wdata: int = 0
    wstrb: int = 0
    arvalid: int = 0
    araddr: int = 0
    bready: int = 0
    rready: int = 0
    irq_raw: int = 0
    rst_ni: int = 1


class Dut:
    """Cycle-level model of the S3 microarchitecture equations.

    This is a white-box independent implementation; it intentionally uses the
    equations in microarch.md/fsm.md, not the RTL (none exists yet).
    """

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        # Write channel
        self.aw_pending = 0
        self.w_pending = 0
        self.wr_busy = 0
        self.awaddr_q = 0
        self.wdata_q = 0
        self.wstrb_q = 0
        self.bresp_d1 = 0
        self.bvalid_d1 = 0
        self.bresp = 0
        self.bvalid = 0
        # Read channel
        self.rd_busy = 0
        self.araddr_q = 0
        self.rvalid_s1 = 0
        self.rdata = 0
        self.rresp = 0
        self.rvalid = 0
        # Registers / IRQ
        self.scratch = 0
        self.scratch2 = 0
        self.ctrl_enable = 0
        self.irq_enable = 0
        self.irq_status = 0
        self.ff1 = 0
        self.irq_sync = 0
        self.ff2_q = 0
        self.armed = 0
        self.arm_count = 0
        # Counters for assertions
        self.write_fires = 0
        self.read_fires = 0
        self.b_hs_count = 0
        self.r_hs_count = 0

    # -- combinational -----------------------------------------------------
    def read_mux(self, addr: int) -> int:
        word = (addr >> 2) & 0x7
        mapped = ((addr >> 5) == 0) and ((addr & 3) == 0)
        if not mapped:
            return 0
        if word == 0:
            return 0x4158_494C
        if word == 1:
            return self.scratch
        if word == 2:
            return self.ctrl_enable & 0x1
        if word == 3:
            return ((self.irq_status & self.irq_enable) != 0) << 1 | (self.ctrl_enable & 0x1)
        if word == 4:
            return self.irq_status & 0xF
        if word == 5:
            return self.irq_enable & 0xF
        if word == 6:
            return self.scratch2
        if word == 7:
            return 0x0001_0000
        return 0

    def read_resp(self, addr: int) -> int:
        mapped = ((addr >> 5) == 0) and ((addr & 3) == 0)
        return OKAY if mapped else DECERR

    def comb(self, inp: In) -> dict:
        rst = inp.rst_ni
        awready = int(rst and not self.aw_pending and not self.wr_busy)
        wready = int(rst and not self.w_pending and not self.wr_busy)
        arready = int(rst and not self.rd_busy)
        aw_hs = int(inp.awvalid and awready)
        w_hs = int(inp.wvalid and wready)
        ar_hs = int(inp.arvalid and arready)
        b_hs = int(self.bvalid and inp.bready)
        r_hs = int(self.rvalid and inp.rready)
        aw_present = self.aw_pending | aw_hs
        w_present = self.w_pending | w_hs
        wr_valid = int(aw_present and w_present and not self.wr_busy and rst)
        wr_addr = self.awaddr_q if self.aw_pending else inp.awaddr
        wr_data = self.wdata_q if self.w_pending else inp.wdata
        wr_strb = self.wstrb_q if self.w_pending else inp.wstrb

        wr_word = (wr_addr >> 2) & 0x7
        wr_mapped = ((wr_addr >> 5) == 0) and ((wr_addr & 3) == 0)
        wr_ro = wr_word in (0, 3, 7)
        wr_resp = DECERR if not wr_mapped else (SLVERR if wr_ro else OKAY)
        wr_ok = int(bool(wr_valid and rst and wr_mapped and not wr_ro))

        rd_mapped = ((self.araddr_q >> 5) == 0) and ((self.araddr_q & 3) == 0)
        rd_resp = OKAY if rd_mapped else DECERR
        rd_data = self.read_mux(self.araddr_q)

        irq_o = int(bool(rst and (self.irq_status & self.irq_enable)))
        status = (self.ctrl_enable & 1) | (irq_o << 1)

        irq_rising = self.irq_sync & (~self.ff2_q) & self.armed & 0xF
        irq_clear = (wr_data & 0xF) if (wr_ok and wr_word == 4 and (wr_strb & 1)) else 0

        return {
            "awready": awready,
            "wready": wready,
            "arready": arready,
            "aw_hs": aw_hs,
            "w_hs": w_hs,
            "ar_hs": ar_hs,
            "b_hs": b_hs,
            "r_hs": r_hs,
            "aw_present": aw_present,
            "w_present": w_present,
            "wr_valid": wr_valid,
            "wr_addr": wr_addr,
            "wr_data": wr_data,
            "wr_strb": wr_strb,
            "wr_word": wr_word,
            "wr_mapped": int(wr_mapped),
            "wr_ro": int(wr_ro),
            "wr_resp": wr_resp,
            "wr_ok": wr_ok,
            "rd_data": rd_data,
            "rd_resp": rd_resp,
            "irq_o": irq_o,
            "status": status,
            "irq_rising": irq_rising,
            "irq_clear": irq_clear,
        }

    # -- sequential --------------------------------------------------------
    def edge(self, inp: In) -> dict:
        if not inp.rst_ni:
            self.reset()
            return self.comb(inp)

        c = self.comb(inp)

        # Next-state values (all RHS use old state, matching nonblocking RTL).
        n_aw_pending = (self.aw_pending | c["aw_hs"]) & (1 - c["wr_valid"])
        n_w_pending = (self.w_pending | c["w_hs"]) & (1 - c["wr_valid"])
        n_awaddr = inp.awaddr if (c["aw_hs"] and not c["wr_valid"]) else self.awaddr_q
        n_wdata = inp.wdata if (c["w_hs"] and not c["wr_valid"]) else self.wdata_q
        n_wstrb = inp.wstrb if (c["w_hs"] and not c["wr_valid"]) else self.wstrb_q

        n_bresp_d1 = c["wr_resp"] if c["wr_valid"] else self.bresp_d1
        n_bvalid_d1 = c["wr_valid"]
        n_wr_busy = int(bool(c["wr_valid"] or (self.wr_busy and not c["b_hs"])))
        if self.bvalid_d1:
            n_bresp, n_bvalid = self.bresp_d1, 1
        elif c["b_hs"]:
            n_bresp, n_bvalid = self.bresp, 0
        else:
            n_bresp, n_bvalid = self.bresp, self.bvalid

        n_araddr = inp.araddr if c["ar_hs"] else self.araddr_q
        n_rvalid_s1 = c["ar_hs"]
        n_rd_busy = int(bool(c["ar_hs"] or (self.rd_busy and not c["r_hs"])))
        if self.rvalid_s1:
            n_rdata, n_rresp, n_rvalid = c["rd_data"], c["rd_resp"], 1
        elif c["r_hs"]:
            n_rdata, n_rresp, n_rvalid = self.rdata, self.rresp, 0
        else:
            n_rdata, n_rresp, n_rvalid = self.rdata, self.rresp, self.rvalid

        n_scratch = self.scratch
        n_scratch2 = self.scratch2
        n_ctrl_enable = self.ctrl_enable
        n_irq_enable = self.irq_enable
        if c["wr_ok"]:
            word = c["wr_word"]
            if word == 1:
                n_scratch = merge_bytes(self.scratch, c["wr_data"], c["wr_strb"])
            elif word == 2 and (c["wr_strb"] & 1):
                n_ctrl_enable = c["wr_data"] & 0x1
            elif word == 5 and (c["wr_strb"] & 1):
                n_irq_enable = c["wr_data"] & 0xF
            elif word == 6:
                n_scratch2 = merge_bytes(self.scratch2, c["wr_data"], c["wr_strb"])
            # word 4 clear is applied in the IRQ_STATUS next-state below.

        n_irq_status = (self.irq_status & (~c["irq_clear"] & 0xF)) | c["irq_rising"]
        n_ff2_q = self.irq_sync
        n_ff1 = inp.irq_raw & 0xF
        n_irq_sync = self.ff1
        if self.arm_count < 2:
            n_arm_count = self.arm_count + 1
            n_armed = self.armed
        else:
            n_arm_count = self.arm_count
            n_armed = self.armed | ((~self.irq_sync) & 0xF)

        # Count events.
        if c["wr_valid"]:
            self.write_fires += 1
        if c["ar_hs"]:
            self.read_fires += 1
        if c["b_hs"]:
            self.b_hs_count += 1
        if c["r_hs"]:
            self.r_hs_count += 1

        # Commit.
        self.aw_pending = n_aw_pending
        self.w_pending = n_w_pending
        self.awaddr_q = n_awaddr
        self.wdata_q = n_wdata
        self.wstrb_q = n_wstrb
        self.bresp_d1 = n_bresp_d1
        self.bvalid_d1 = n_bvalid_d1
        self.wr_busy = n_wr_busy
        self.bresp = n_bresp
        self.bvalid = n_bvalid
        self.araddr_q = n_araddr
        self.rvalid_s1 = n_rvalid_s1
        self.rd_busy = n_rd_busy
        self.rdata = n_rdata
        self.rresp = n_rresp
        self.rvalid = n_rvalid
        self.scratch = n_scratch
        self.scratch2 = n_scratch2
        self.ctrl_enable = n_ctrl_enable
        self.irq_enable = n_irq_enable
        self.irq_status = n_irq_status
        self.ff2_q = n_ff2_q
        self.ff1 = n_ff1
        self.irq_sync = n_irq_sync
        self.arm_count = n_arm_count
        self.armed = n_armed
        return c


def drive_write(d: Dut, addr: int, data: int, strb: int = 0xF) -> None:
    """Drive one write to completion (AXI-compliant valid-hold)."""
    for _ in range(20):
        c = d.comb(In(awvalid=1, awaddr=addr, wvalid=1, wdata=data, wstrb=strb, bready=1))
        if c["awready"] and c["wready"]:
            d.edge(In(awvalid=1, awaddr=addr, wvalid=1, wdata=data, wstrb=strb, bready=1))
            break
        d.edge(In(bready=1))
    else:
        raise AssertionError("write not accepted")
    for _ in range(10):
        if d.bvalid:
            d.edge(In(bready=1))
            return
        d.edge(In(bready=1))
    raise AssertionError("BVALID not seen")


def drive_read(d: Dut, addr: int) -> tuple:
    """Drive one read to completion and return (rdata, rresp)."""
    for _ in range(20):
        c = d.comb(In(arvalid=1, araddr=addr, rready=1))
        if c["arready"]:
            d.edge(In(arvalid=1, araddr=addr, rready=1))
            break
        d.edge(In(rready=1))
    else:
        raise AssertionError("read not accepted")
    for _ in range(10):
        if d.rvalid:
            data, resp = d.rdata, d.rresp
            d.edge(In(rready=1))
            return data, resp
        d.edge(In(rready=1))
    raise AssertionError("RVALID not seen")


class TestCycleModel(unittest.TestCase):
    def setUp(self) -> None:
        self.dut = Dut()

    def test_write_timing_same_cycle_aw_w(self) -> None:
        d = self.dut
        # Cycle 0: AW+W handshake, bready=1. T = edge at end of cycle 0.
        c0 = d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=0x1234_5678, wstrb=0xF, bready=1))
        self.assertEqual(c0["wr_valid"], 1)
        self.assertEqual(d.scratch, 0x1234_5678, "side effect not at T")
        # Cycle 1: stage-1 pulse, no BVALID yet.
        self.assertEqual(d.bvalid_d1, 1)
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.wr_busy, 1)
        self.assertEqual(d.comb(In())["awready"], 0)
        self.assertEqual(d.comb(In())["wready"], 0)
        d.edge(In(bready=1))
        # Cycle 2: BVALID, B handshake if bready=1.
        self.assertEqual(d.bvalid, 1)
        self.assertEqual(d.bvalid_d1, 0)
        self.assertEqual(d.comb(In(bready=1))["b_hs"], 1)
        d.edge(In(bready=1))
        # Cycle 3: BVALID cleared, busy cleared, READY back.
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.wr_busy, 0)
        self.assertEqual(d.comb(In())["awready"], 1)
        self.assertEqual(d.comb(In())["wready"], 1)
        self.assertEqual(d.b_hs_count, 1, "exactly one B")

    def test_write_timing_aw_first(self) -> None:
        d = self.dut
        d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, wstrb=0xF))
        self.assertEqual(d.aw_pending, 1)
        self.assertEqual(d.comb(In())["awready"], 0)
        self.assertEqual(d.comb(In())["wready"], 1)
        # W arrives at T+2 (cycle 2).
        d.edge(In())
        c2 = d.edge(In(wvalid=1, wdata=0xAAAA_5555, wstrb=0xF, bready=1))
        self.assertEqual(c2["wr_valid"], 1)
        self.assertEqual(d.scratch, 0xAAAA_5555)
        # T+1 (cycle 3): stage-1 pulse, BVALID still 0.
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.bvalid_d1, 1)
        d.edge(In(bready=1))  # edge 3 -> cycle 4
        # T+2 (cycle 4): BVALID high, B handshake at this edge.
        self.assertEqual(d.bvalid, 1)
        d.edge(In(bready=1))  # edge 4 -> cycle 5
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.b_hs_count, 1)

    def test_write_timing_w_first(self) -> None:
        d = self.dut
        d.edge(In(wvalid=1, wdata=0x0BAD_F00D, wstrb=0xF))
        self.assertEqual(d.w_pending, 1)
        self.assertEqual(d.comb(In())["wready"], 0)
        self.assertEqual(d.comb(In())["awready"], 1)
        d.edge(In())
        c2 = d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, bready=1))
        self.assertEqual(c2["wr_valid"], 1)
        self.assertEqual(d.scratch, 0x0BAD_F00D)
        # T+1: stage-1 pulse, BVALID still 0.
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.bvalid_d1, 1)
        d.edge(In(bready=1))
        # T+2: BVALID high, B handshake at this edge.
        self.assertEqual(d.bvalid, 1)
        d.edge(In(bready=1))
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.b_hs_count, 1)

    def test_write_b_backpressure(self) -> None:
        d = self.dut
        d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=0x1111_1111, wstrb=0xF))
        d.edge(In(bready=0))
        self.assertEqual(d.bvalid, 1)
        d.edge(In(bready=0))
        self.assertEqual(d.bvalid, 1)
        self.assertEqual(d.wr_busy, 1)
        self.assertEqual(d.comb(In())["awready"], 0)
        # Release at cycle 4; B handshake at the edge, ready at cycle 5.
        d.edge(In(bready=1))
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.wr_busy, 0)
        self.assertEqual(d.comb(In())["awready"], 1)
        self.assertEqual(d.b_hs_count, 1)

    def test_read_timing(self) -> None:
        d = self.dut
        d.scratch = 0xDEAD_BEEF
        d.edge(In(arvalid=1, araddr=ADDR_SCRATCH, rready=1))
        self.assertEqual(d.araddr_q, ADDR_SCRATCH)
        self.assertEqual(d.rd_busy, 1)
        self.assertEqual(d.rvalid_s1, 1)
        # Cycle 1: rd_valid=1, no RVALID.
        c1 = d.comb(In(rready=1))
        self.assertEqual(c1["arready"], 0)
        self.assertEqual(d.rvalid, 0)
        self.assertEqual(c1["rd_data"], 0xDEAD_BEEF)
        d.edge(In(rready=1))
        # Cycle 2: RVALID, data, R handshake.
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata, 0xDEAD_BEEF)
        self.assertEqual(d.comb(In(rready=1))["r_hs"], 1)
        d.edge(In(rready=1))
        # Cycle 3: RVALID cleared, ARREADY back.
        self.assertEqual(d.rvalid, 0)
        self.assertEqual(d.rd_busy, 0)
        self.assertEqual(d.comb(In())["arready"], 1)
        self.assertEqual(d.r_hs_count, 1)

    def test_read_backpressure(self) -> None:
        d = self.dut
        d.scratch = 0xCAFE_BABE
        d.edge(In(arvalid=1, araddr=ADDR_SCRATCH))
        d.edge(In(rready=0))
        self.assertEqual(d.rvalid, 1)
        d.edge(In(rready=0))
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata, 0xCAFE_BABE)
        self.assertEqual(d.comb(In())["arready"], 0)
        d.edge(In(rready=1))
        self.assertEqual(d.rvalid, 0)
        self.assertEqual(d.rd_busy, 0)
        self.assertEqual(d.comb(In())["arready"], 1)

    def test_read_after_write_at_T(self) -> None:
        d = self.dut
        d.scratch = 0x1111_1111
        # Cycle 0: write and AR at the same edge.
        c0 = d.edge(
            In(
                awvalid=1,
                awaddr=ADDR_SCRATCH,
                wvalid=1,
                wdata=0x2222_2222,
                wstrb=0xF,
                arvalid=1,
                araddr=ADDR_SCRATCH,
                rready=1,
                bready=1,
            )
        )
        self.assertEqual(c0["wr_valid"], 1)
        self.assertEqual(d.scratch, 0x2222_2222)
        # Cycle 1: T+1 sample sees the T write.
        c1 = d.comb(In(rready=1))
        self.assertEqual(c1["rd_data"], 0x2222_2222)
        d.edge(In(rready=1))
        # Cycle 2: RVALID with new data.
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata, 0x2222_2222)

    def test_read_after_write_at_T_plus_1(self) -> None:
        d = self.dut
        d.scratch = 0x1111_1111
        # Cycle 0: AR only.
        d.edge(In(arvalid=1, araddr=ADDR_SCRATCH, rready=1))
        # Cycle 1: write at the sample edge; read must see pre-edge old value.
        c1 = d.comb(In(rready=1, awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=0x3333_3333, wstrb=0xF, bready=1))
        self.assertEqual(c1["rd_data"], 0x1111_1111)
        d.edge(In(rready=1, awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=0x3333_3333, wstrb=0xF, bready=1))
        self.assertEqual(d.scratch, 0x3333_3333)
        # Cycle 2: RVALID returns the old value.
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata, 0x1111_1111)

    def test_irq_w1c_set_wins(self) -> None:
        d = self.dut
        # Arm all bits: three low samples after reset.
        for _ in range(3):
            d.edge(In(irq_raw=0))
        self.assertEqual(d.armed, 0xF)
        # Two high samples put irq_sync=1; ff2_q is still 0.
        d.edge(In(irq_raw=1))
        d.edge(In(irq_raw=1))
        self.assertEqual(d.irq_sync, 1)
        self.assertEqual(d.ff2_q, 0)
        # Third high sample: synchronized set and W1C clear at the same edge.
        d.irq_status = 0
        d.irq_enable = 0xF
        c = d.edge(
            In(
                irq_raw=1,
                awvalid=1,
                awaddr=ADDR_IRQ_STATUS,
                wvalid=1,
                wdata=0x1,
                wstrb=0x1,
                bready=1,
            )
        )
        self.assertEqual(c["irq_rising"] & 0x1, 1)
        self.assertEqual(c["irq_clear"] & 0x1, 1)
        self.assertEqual(d.irq_status & 0x1, 1, "set must win over clear")

    def test_pulse_width_and_no_t3_reassert(self) -> None:
        d = self.dut
        d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=1, wstrb=0xF, bready=1))
        # T+1: pulse high, output low.
        self.assertEqual(d.bvalid_d1, 1)
        self.assertEqual(d.bvalid, 0)
        d.edge(In(bready=1))
        # T+2: output high, pulse low.
        self.assertEqual(d.bvalid_d1, 0)
        self.assertEqual(d.bvalid, 1)
        d.edge(In(bready=1))
        # T+3: no re-assert.
        self.assertEqual(d.bvalid_d1, 0)
        self.assertEqual(d.bvalid, 0)
        d.edge(In())
        self.assertEqual(d.bvalid_d1, 0)
        self.assertEqual(d.bvalid, 0)

        d.edge(In(arvalid=1, araddr=ADDR_SCRATCH, rready=1))
        self.assertEqual(d.rvalid_s1, 1)
        self.assertEqual(d.rvalid, 0)
        d.edge(In(rready=1))
        self.assertEqual(d.rvalid_s1, 0)
        self.assertEqual(d.rvalid, 1)
        d.edge(In(rready=1))
        self.assertEqual(d.rvalid_s1, 0)
        self.assertEqual(d.rvalid, 0)

    def test_no_second_same_channel_request(self) -> None:
        d = self.dut
        d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=1, wstrb=0xF, bready=0))
        # T+1 and T+2: READY must be 0; a second AW/W is not accepted.
        for _ in range(2):
            c = d.comb(In(awvalid=1, awaddr=ADDR_SCRATCH + 4, wvalid=1, wdata=2, wstrb=0xF))
            self.assertEqual(c["awready"], 0)
            self.assertEqual(c["wready"], 0)
            self.assertEqual(c["aw_hs"], 0)
            self.assertEqual(c["w_hs"], 0)
            d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH + 4, wvalid=1, wdata=2, wstrb=0xF))
        # Release B; next request can be accepted at T+3.
        d.edge(In(bready=1))
        c = d.comb(In(awvalid=1, awaddr=ADDR_SCRATCH + 4, wvalid=1, wdata=2, wstrb=0xF))
        self.assertEqual(c["awready"], 1)
        self.assertEqual(c["wready"], 1)
        self.assertEqual(c["aw_hs"], 1)
        self.assertEqual(c["w_hs"], 1)

        # Same for read.
        d2 = Dut()
        d2.edge(In(arvalid=1, araddr=ADDR_SCRATCH, rready=0))
        for _ in range(2):
            c = d2.comb(In(arvalid=1, araddr=ADDR_SCRATCH + 4))
            self.assertEqual(c["arready"], 0)
            self.assertEqual(c["ar_hs"], 0)
            d2.edge(In(arvalid=1, araddr=ADDR_SCRATCH + 4))
        d2.edge(In(rready=1))
        self.assertEqual(d2.comb(In(arvalid=1, araddr=ADDR_SCRATCH + 4))["arready"], 1)

    def test_throughput(self) -> None:
        d = self.dut
        # Back-to-back writes: hold AW/W valid until accepted; bready=1.
        aw_pending = True
        for _ in range(300):
            inp = In(
                awvalid=1,
                awaddr=ADDR_SCRATCH,
                wvalid=1,
                wdata=1,
                wstrb=0xF,
                bready=1,
            )
            d.edge(inp)
        # 300 cycles at 3 cycles/write -> about 100 writes.
        self.assertGreaterEqual(d.write_fires, 95)
        self.assertLessEqual(d.write_fires, 101)
        # Reads, independent channel.
        d2 = Dut()
        for _ in range(300):
            d2.edge(In(arvalid=1, araddr=ADDR_SCRATCH, rready=1))
        self.assertGreaterEqual(d2.read_fires, 95)
        self.assertLessEqual(d2.read_fires, 101)
        # Combined 1W+1R.
        d3 = Dut()
        for _ in range(300):
            d3.edge(
                In(
                    awvalid=1,
                    awaddr=ADDR_SCRATCH,
                    wvalid=1,
                    wdata=1,
                    wstrb=0xF,
                    bready=1,
                    arvalid=1,
                    araddr=ADDR_SCRATCH,
                    rready=1,
                )
            )
        self.assertGreaterEqual(d3.write_fires, 95)
        self.assertLessEqual(d3.write_fires, 101)
        self.assertGreaterEqual(d3.read_fires, 95)
        self.assertLessEqual(d3.read_fires, 101)

    def test_reset_mid_transaction(self) -> None:
        d = self.dut
        d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=0x1234, wstrb=0xF, bready=1))
        self.assertEqual(d.wr_busy, 1)
        d.edge(In(rst_ni=0))
        self.assertEqual(d.wr_busy, 0)
        self.assertEqual(d.bvalid, 0)
        self.assertEqual(d.bvalid_d1, 0)
        self.assertEqual(d.aw_pending, 0)
        self.assertEqual(d.w_pending, 0)
        self.assertEqual(d.scratch, 0)
        # Retry after reset.
        d.edge(In(awvalid=1, awaddr=ADDR_SCRATCH, wvalid=1, wdata=0xABCD, wstrb=0xF, bready=1))
        self.assertEqual(d.scratch, 0xABCD)

    def test_error_responses_no_side_effect(self) -> None:
        d = self.dut
        d.scratch = 0x1234_5678
        # Write RO: SLVERR, no effect.
        c = d.edge(In(awvalid=1, awaddr=ADDR_ID, wvalid=1, wdata=0xFFFF_FFFF, wstrb=0xF, bready=1))
        self.assertEqual(c["wr_resp"], SLVERR)
        self.assertEqual(d.scratch, 0x1234_5678)
        # Unaligned write: DECERR, no effect.
        d.edge(In(awvalid=1, awaddr=0x005, wvalid=1, wdata=0xFFFF_FFFF, wstrb=0xF, bready=1))
        self.assertEqual(d.scratch, 0x1234_5678)
        # Unmapped read: DECERR, data 0.
        d.edge(In(arvalid=1, araddr=0x020, rready=1))
        d.edge(In(rready=1))
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rresp, DECERR)
        self.assertEqual(d.rdata, 0)

    def test_read_after_write_w1c_and_irq(self) -> None:
        # W1C at T: the T+1 sample sees the cleared value.
        d = self.dut
        d.irq_status = 0x1
        d.irq_enable = 0xF
        d.edge(
            In(
                arvalid=1,
                araddr=ADDR_IRQ_STATUS,
                rready=1,
                awvalid=1,
                awaddr=ADDR_IRQ_STATUS,
                wvalid=1,
                wdata=0x1,
                wstrb=0x1,
                bready=1,
            )
        )
        self.assertEqual(d.irq_status & 0x1, 0)
        c1 = d.comb(In(rready=1))
        self.assertEqual(c1["rd_data"] & 0x1, 0, "T W1C must be visible at T+1")
        d.edge(In(rready=1))
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata & 0x1, 0)

        # W1C at T+1: the sample is pre-edge old value.
        d = Dut()
        d.irq_status = 0x1
        d.irq_enable = 0xF
        d.edge(In(arvalid=1, araddr=ADDR_IRQ_STATUS, rready=1))
        c1 = d.comb(
            In(
                rready=1,
                awvalid=1,
                awaddr=ADDR_IRQ_STATUS,
                wvalid=1,
                wdata=0x1,
                wstrb=0x1,
                bready=1,
            )
        )
        self.assertEqual(c1["rd_data"] & 0x1, 1, "T+1 W1C must be pre-edge")
        self.assertEqual(d.wr_busy, 0, "write channel unexpectedly busy")
        self.assertEqual(d.aw_pending, 0, "AW unexpectedly pending")
        self.assertEqual(d.w_pending, 0, "W unexpectedly pending")
        self.assertEqual(c1["awready"], 1, "AWREADY must be high")
        self.assertEqual(c1["wready"], 1, "WREADY must be high")
        self.assertEqual(c1["wr_valid"], 1, "T+1 W1C write must be accepted")
        self.assertEqual(c1["irq_clear"] & 0x1, 1, "T+1 W1C clear must be active")
        d.edge(
            In(
                rready=1,
                awvalid=1,
                awaddr=ADDR_IRQ_STATUS,
                wvalid=1,
                wdata=0x1,
                wstrb=0x1,
                bready=1,
            )
        )
        self.assertEqual(d.irq_status & 0x1, 0)
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata & 0x1, 1, "RVAlID must return the pre-edge value")

        # Synchronized IRQ set at T: the T+1 sample sees the set bit.
        d = Dut()
        d.irq_sync = 0x2
        d.ff2_q = 0
        d.armed = 0x2
        d.edge(In(arvalid=1, araddr=ADDR_IRQ_STATUS, rready=1))
        self.assertEqual(d.irq_status & 0x2, 0x2)
        c1 = d.comb(In(rready=1))
        self.assertEqual(c1["rd_data"] & 0x2, 0x2, "T IRQ set must be visible at T+1")
        d.edge(In(rready=1))
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata & 0x2, 0x2)

    def test_status_read_after_write(self) -> None:
        # T CTRL.ENABLE write is visible to a T AR / T+1 STATUS sample.
        d = self.dut
        d.edge(
            In(
                arvalid=1,
                araddr=ADDR_STATUS,
                rready=1,
                awvalid=1,
                awaddr=ADDR_CTRL,
                wvalid=1,
                wdata=1,
                wstrb=0x1,
                bready=1,
            )
        )
        c1 = d.comb(In(rready=1))
        self.assertEqual(c1["rd_data"] & 0x1, 1, "T CTRL write must be visible at T+1")
        d.edge(In(rready=1))
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata & 0x1, 1)

        # T+1 CTRL write is pre-edge for the T read.
        d = Dut()
        d.ctrl_enable = 1
        d.edge(In(arvalid=1, araddr=ADDR_STATUS, rready=1))
        c1 = d.comb(
            In(
                rready=1,
                awvalid=1,
                awaddr=ADDR_CTRL,
                wvalid=1,
                wdata=0,
                wstrb=0x1,
                bready=1,
            )
        )
        self.assertEqual(c1["rd_data"] & 0x1, 1, "T+1 CTRL write must be pre-edge")
        self.assertEqual(c1["wr_valid"], 1, "T+1 CTRL write must be accepted")
        self.assertEqual(c1["wr_ok"], 1, "T+1 CTRL write must be a valid write")
        d.edge(
            In(
                rready=1,
                awvalid=1,
                awaddr=ADDR_CTRL,
                wvalid=1,
                wdata=0,
                wstrb=0x1,
                bready=1,
            )
        )
        self.assertEqual(d.ctrl_enable, 0)
        self.assertEqual(d.rvalid, 1)
        self.assertEqual(d.rdata & 0x1, 1)

    def test_per_bit_arming(self) -> None:
        d = self.dut
        # Simulate bit3 held high through reset: ff1/ff2 observed high.
        d.ff1 = 0x8
        d.irq_sync = 0x8
        for _ in range(3):
            d.edge(In(irq_raw=0x8))
        self.assertEqual(d.armed, 0x7, "bit3 high must block only bit3")
        # Drop bit3 low; it must arm independently.
        for _ in range(3):
            d.edge(In(irq_raw=0x7))
        self.assertEqual(d.armed, 0xF, "bit3 must arm after current ff2 low")
        # A new bit3 high edge must set status.
        for _ in range(3):
            d.edge(In(irq_raw=0xF))
        self.assertEqual(d.irq_status & 0x8, 0x8, "bit3 must set after arm + rise")

    def test_register_semantics_smoke(self) -> None:
        d = self.dut
        # SCRATCH byte strobes; wait for B between writes.
        drive_write(d, ADDR_SCRATCH, 0xAABB_CCDD, 0xF)
        drive_write(d, ADDR_SCRATCH, 0x1122_3344, 0x2)
        self.assertEqual(d.scratch, 0xAABB_33DD)
        # CTRL lane 0 only.
        drive_write(d, ADDR_CTRL, 0xFFFF_FFFF, 0xE)
        self.assertEqual(d.ctrl_enable, 0)
        drive_write(d, ADDR_CTRL, 1, 0x1)
        self.assertEqual(d.ctrl_enable, 1)
        # IRQ_ENABLE lane 0 only.
        drive_write(d, ADDR_IRQ_ENABLE, 0xFFFF_FFFF, 0xF)
        self.assertEqual(d.irq_enable, 0xF)
        # ID/VERSION constants.
        data, resp = drive_read(d, ADDR_ID)
        self.assertEqual((data, resp), (0x4158_494C, OKAY))
        data, resp = drive_read(d, ADDR_VERSION)
        self.assertEqual((data, resp), (0x0001_0000, OKAY))


if __name__ == "__main__":
    unittest.main(verbosity=2)
