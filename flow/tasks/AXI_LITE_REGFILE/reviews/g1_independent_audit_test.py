#!/usr/bin/env python3
"""Independent G1 audit for the revised AXI_LITE_REGFILE S1 contract.

Reviewer-owned read-only audit helper.  The model self-test is executed exactly
as documented, which rewrites its own evidence log.

Run:
    python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews \
        -p 'g1_independent_audit_test.py' -v

The suite deliberately keeps two documentation-consistency tests that are
expected to fail when the contract still contains stale text or a
spec/manifest assumption mismatch; those failures are review findings.
"""

from __future__ import annotations

import hashlib
import importlib.util
import re
import subprocess
import sys
import unittest
from pathlib import Path

import yaml

TASK_DIR = Path(__file__).resolve().parents[1]
S1_DIR = TASK_DIR / "S1_spec"
SPEC_PATH = S1_DIR / "spec.md"
REGMAP_PATH = S1_DIR / "regmap.yaml"
MODEL_PATH = S1_DIR / "model.py"
OQ_PATH = S1_DIR / "open_questions.md"
GRILL_PATH = S1_DIR / "grill.md"
MANIFEST_PATH = S1_DIR / "manifest.yaml"
LOG_PATH = S1_DIR / "evidence" / "model_selftest.log"
TASK_YAML_PATH = TASK_DIR / "task.yaml"
GATES_PATH = TASK_DIR / "gates.yaml"
S0_BRIEF = TASK_DIR / "S0_intake" / "task_brief.md"
S0_MANIFEST = TASK_DIR / "S0_intake" / "manifest.yaml"

KNOWN = {
    "spec.md": "2138cf589c05a3954b931e6324c68352659e68bd0bdd4d532b9bc0e3e843d4bf",
    "regmap.yaml": "e472b32db6d13bb2b7e26fd35307a65509d8dcee892a0888cdae02e1c851e27e",
    "model.py": "5701f3f30456a8de934ea576efdddbd3ca83dd506ab2a89ac13d766f6cb9b6d0",
    "open_questions.md": "98a3cc906c4d732be95d9ef80088a3bdad3dfdd0e4d10853582449d7083ba2cf",
    "model_selftest.log": "00cf879c4e791ac362850f88770852e77df1b0410b35c950edda158dc3099a9c",
}

OLD_ID_VALUES = ("4158_4C52", "41584C52", "0x4158_4C52", "0x41584C52")
NEW_ID_TEXT = "0x4158_494C"
NEW_ID_INT = 0x4158_494C


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_yaml(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def load_model():
    spec = importlib.util.spec_from_file_location(
        "axi_lite_regfile_model_under_test", MODEL_PATH
    )
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def merge_bytes(old: int, data: int, strb: int) -> int:
    out = 0
    for lane in range(4):
        mask = 0xFF << (8 * lane)
        out |= (data if strb & (1 << lane) else old) & mask
    return out & 0xFFFF_FFFF


def arm_all(model, max_samples: int = 8) -> None:
    """Drive synchronized low until all four IRQ bits are armed."""
    for _ in range(max_samples):
        if all(model.armed):
            return
        model.sample_irq_src(0)
    raise AssertionError("IRQ path did not arm")


def sample_until_rising(model, raw: int, max_samples: int = 10) -> int:
    for _ in range(max_samples):
        rising = model.sample_irq_src(raw)
        if rising:
            return rising
    raise AssertionError(f"no synchronized rising edge for raw=0x{raw:X}")


def drop_low(model, samples: int = 3) -> None:
    for _ in range(samples):
        model.sample_irq_src(0)


class G1Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.spec = SPEC_PATH.read_text(encoding="utf-8")
        cls.regmap = load_yaml(REGMAP_PATH)
        cls.manifest = load_yaml(MANIFEST_PATH)
        cls.model = load_model()

    # ------------------------------------------------------------------
    # Manifest / hash integrity
    # ------------------------------------------------------------------
    def test_01_manifest_hashes_and_state(self):
        self.assertEqual(self.manifest["task"], "AXI_LITE_REGFILE")
        self.assertEqual(self.manifest["stage"], "S1_spec")
        self.assertEqual(self.manifest["owner"], "spec-modeler")
        self.assertEqual(self.manifest["status"], "ready_for_review")
        self.assertEqual(self.manifest["gate"], "G1")
        self.assertEqual(self.manifest["version"], 20)
        self.assertEqual(self.manifest["open_questions"], [])
        self.assertEqual(self.manifest["blockers"], [])

        outputs = {item["path"]: item["sha256"] for item in self.manifest["outputs"]}
        self.assertEqual(
            set(outputs),
            {"spec.md", "regmap.yaml", "model.py", "open_questions.md"},
        )
        for rel, expected in outputs.items():
            path = S1_DIR / rel
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(sha256(path), expected, f"output hash mismatch: {rel}")
            self.assertEqual(expected, KNOWN[rel], f"unexpected reviewed hash: {rel}")

        inputs = {item["path"]: item["sha256"] for item in self.manifest["inputs"]}
        self.assertEqual(
            set(inputs), {"../S0_intake/task_brief.md", "../S0_intake/manifest.yaml"}
        )
        for rel, expected in inputs.items():
            path = (S1_DIR / rel).resolve()
            self.assertTrue(path.is_file(), rel)
            self.assertEqual(sha256(path), expected, f"input hash mismatch: {rel}")

        self.assertEqual(sha256(LOG_PATH), KNOWN["model_selftest.log"])
        for item in self.manifest["evidence"]:
            self.assertTrue((S1_DIR / item["path"]).exists(), item["path"])

        self.assertEqual(
            sha256(S0_BRIEF), "ec92b34e8fe3bb61c869b027310a8fa363a54be4c2d2f0b04e9f41bc4e18f8fd"
        )
        self.assertEqual(
            sha256(S0_MANIFEST),
            "e13ccd2fa1747783b5d32a4877ce6e922f407a924660fca9b4382226801830e4",
        )

    def test_02_gate_state_and_task_policy(self):
        task = load_yaml(TASK_YAML_PATH)
        gates = load_yaml(GATES_PATH)
        self.assertEqual(task["doc_language"]["design"], "zh-CN")
        self.assertEqual(task["doc_language"]["review"], "en")
        self.assertEqual(task["review_policy"]["design_grilling"], True)
        self.assertEqual(task["review_policy"]["strict_evidence"], True)
        self.assertEqual(task["inherits"], [])
        self.assertIn("one write and one read outstanding concurrently", " ".join(task["scope"]["in_scope"]))
        self.assertIn("2FF synchronizer", " ".join(task["scope"]["in_scope"]))
        self.assertIn("Internal 2FF reset synchronizer", " ".join(task["scope"]["in_scope"]))
        for gate in ("G1", "G2", "G3", "ACCEPT"):
            self.assertEqual(gates["gates"][gate]["status"], "pending", gate)
            self.assertIsNone(gates["gates"][gate]["approved_by"], gate)
        s0 = load_yaml(S0_MANIFEST)
        self.assertEqual(s0["status"], "approved")
        self.assertEqual(s0["version"], 6)
        self.assertTrue(any("2FF" in a for a in s0["assumptions"]))
        self.assertTrue(any("level-sensitive" in a for a in s0["assumptions"]))

    # ------------------------------------------------------------------
    # Model execution exactly as documented
    # ------------------------------------------------------------------
    def test_03_model_selftest_subprocess_and_log(self):
        before = LOG_PATH.read_text(encoding="utf-8")
        self.assertEqual(
            before,
            "AXI_LITE_REGFILE S1 reference model self-test\n"
            "AXI_LITE_REGFILE S1 model self-test: PASS\n",
        )
        proc = subprocess.run(
            [sys.executable, str(MODEL_PATH)],
            cwd=str(TASK_DIR.parents[2]),
            capture_output=True,
            text=True,
            timeout=60,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("PASS", proc.stdout)
        self.assertEqual(proc.stderr, "")
        after = LOG_PATH.read_text(encoding="utf-8")
        self.assertEqual(after, before, "model log is not deterministic")
        self.assertEqual(sha256(LOG_PATH), KNOWN["model_selftest.log"])

    # ------------------------------------------------------------------
    # Requirement IDs and traceability
    # ------------------------------------------------------------------
    def test_04_requirement_ids_and_trace(self):
        expected = [f"F-{i:03d}" for i in range(1, 58)]
        ids = re.findall(r"\*\*(F-\d{3})\*\*[：:]", self.spec)
        self.assertEqual(sorted(ids), expected)
        self.assertEqual(len(ids), len(set(ids)), "duplicate requirement ID")

        rows = []
        for line in self.spec.splitlines():
            if line.startswith("| F-"):
                cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
                self.assertEqual(len(cells), 3, line)
                rows.append(cells)
        self.assertEqual([row[0] for row in rows], expected)
        for req_id, source, observable in rows:
            self.assertRegex(req_id, r"^F-\d{3}$")
            self.assertTrue(source, f"{req_id}: empty source")
            self.assertTrue(observable, f"{req_id}: empty observable behavior")
            self.assertGreater(len(observable), 5, f"{req_id}: weak observable")

        for token in ("TBD", "TODO", "FIXME", "???", "待补充", "待定"):
            self.assertNotIn(token, self.spec, token)

        defs = re.findall(r"\*\*(F-\d{3})\*\*[：:]\s*(.+)", self.spec)
        self.assertEqual(len(defs), 57)
        for req_id, text in defs:
            self.assertGreater(len(text.strip()), 10, f"{req_id}: empty requirement")

        # Section group counts: 9 + 10 + 8 + 13 + 5 + 5 + 4 + 3 = 57.
        groups = [
            (1, 9),
            (10, 19),
            (20, 27),
            (28, 40),
            (41, 45),
            (46, 50),
            (51, 54),
            (55, 57),
        ]
        for lo, hi in groups:
            for num in range(lo, hi + 1):
                self.assertIn(f"F-{num:03d}", ids)

        # New G1-revision requirements must be present and substantive.
        for req_id, needles in {
            "F-017": ("T+2", "T+1", "副作用"),
            "F-018": ("read-after-write at the AR edge", "T+1", "pre-edge"),
            "F-044": ("T+1", "read-after-write at the AR edge", "pre-edge"),
            "F-051": ("ff1 -> ff2", "ff2", "ff2_q", "2-3"),
            "F-052": ("2FF reset synchronizer", "awready=wready=arready=0", "READY=1"),
            "F-053": ("每个 IRQ bit", "当前"),  # per-bit arming
            "F-054": ("IRQ_ENABLE", "IRQ_STATUS"),
            "F-055": ("AR", "T+1", "T+2"),
            "F-056": ("bvalid", "T+2"),
            "F-057": ("3 个 `aclk`", "写事务", "读事务"),
        }.items():
            text = self.spec.split(f"**{req_id}**", 1)[1].split("**F-", 1)[0]
            for needle in needles:
                self.assertIn(needle, text, f"{req_id}: missing {needle}")

    # ------------------------------------------------------------------
    # Interface contract
    # ------------------------------------------------------------------
    def test_05_interface_table(self):
        expected = {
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
        found = {}
        for line in self.spec.splitlines():
            m = re.match(
                r"^\| `([a-z_0-9]+)` \| (input|output) \| (\d+) \|", line.strip()
            )
            if m:
                found[m.group(1)] = (m.group(2), int(m.group(3)))
        self.assertEqual(found, expected)

        # Check the async domain declarations in the signal table.
        irq_line = next(
            line for line in self.spec.splitlines() if line.startswith("| `irq_src_i`")
        )
        self.assertIn("异步数据输入", irq_line)
        self.assertIn("2FF", irq_line)
        reset_line = next(
            line for line in self.spec.splitlines() if line.startswith("| `aresetn`")
        )
        self.assertIn("异步置位", reset_line)
        self.assertIn("2FF reset synchronizer", reset_line)

        # Reset values for AXI outputs must be the internal-reset window values.
        reset_expected = {
            "awready": "0",
            "wready": "0",
            "arready": "0",
            "bresp": "2'b00",
            "bvalid": "0",
            "rdata": "0x0000_0000",
            "rresp": "2'b00",
            "rvalid": "0",
            "irq_o": "0",
        }
        for line in self.spec.splitlines():
            m = re.match(
                r"^\| `([a-z_0-9]+)` \| (?:input|output) \| \d+ \| [^|]+ \| `([^`]+)` \|",
                line.strip(),
            )
            if m and m.group(1) in reset_expected:
                self.assertEqual(m.group(2), reset_expected[m.group(1)], line)

        f001 = self.spec.split("**F-001**", 1)[1].split("**F-002**", 1)[0]
        for name in expected:
            self.assertIn(f"`{name}", f001, name)

    # ------------------------------------------------------------------
    # Register map: spec <-> regmap <-> model
    # ------------------------------------------------------------------
    def test_06_regmap_vs_spec_vs_model(self):
        regs = {r["name"]: r for r in self.regmap["registers"]}
        self.assertEqual(
            set(regs),
            {
                "ID",
                "SCRATCH",
                "CTRL",
                "STATUS",
                "IRQ_STATUS",
                "IRQ_ENABLE",
                "SCRATCH2",
                "VERSION",
            },
        )
        expected = {
            "ID": ("0x000", "RO", NEW_ID_INT),
            "SCRATCH": ("0x004", "RW", 0),
            "CTRL": ("0x008", "RW", 0),
            "STATUS": ("0x00C", "RO", 0),
            "IRQ_STATUS": ("0x010", "W1C", 0),
            "IRQ_ENABLE": ("0x014", "RW", 0),
            "SCRATCH2": ("0x018", "RW", 0),
            "VERSION": ("0x01C", "RO", 0x0001_0000),
        }
        for name, (offset, access, reset) in expected.items():
            reg = regs[name]
            self.assertEqual(reg["offset"], offset, name)
            self.assertEqual(reg["access"], access, name)
            self.assertEqual(int(str(reg["reset"]).replace("_", ""), 16), reset, name)
            self.assertEqual(reg["width"], 32, name)

        # Spec section 3 summary table must match regmap.
        spec_rows = {}
        for line in self.spec.splitlines():
            m = re.match(
                r"^\| `(0x[0-9A-F]{3})` \| `([A-Z_0-9]+)` \| (RO|RW|W1C) \| `(0x[0-9A-F_]+)` \|",
                line.strip(),
            )
            if m:
                spec_rows[m.group(2)] = (
                    m.group(1),
                    m.group(3),
                    int(m.group(4).replace("_", ""), 16),
                )
        self.assertEqual(set(spec_rows), set(expected))
        for name, (offset, access, reset) in expected.items():
            self.assertEqual(spec_rows[name], (offset, access, reset), name)

        # Model constants and tables.
        self.assertEqual(set(self.model.REG_OFFSETS), set(expected))
        for name, (offset, access, _) in expected.items():
            self.assertEqual(self.model.REG_OFFSETS[name], int(offset, 16), name)
            self.assertEqual(self.model.REG_ACCESS[int(offset, 16)], access, name)
        self.assertEqual(self.model.ID_VALUE, NEW_ID_INT)
        self.assertEqual(self.model.VERSION_VALUE, 0x0001_0000)
        self.assertEqual(
            (self.model.OKAY, self.model.SLVERR, self.model.DECERR), (0, 2, 3)
        )

        self.assertEqual(self.regmap["address_width"], 12)
        self.assertEqual(self.regmap["data_width"], 32)
        self.assertEqual(self.regmap["address_alignment"], 4)
        self.assertEqual(self.regmap["endianness"], "little")
        self.assertEqual(self.regmap["byte_strobes"], True)
        self.assertEqual(
            self.regmap["address_decode"]["mapped_offsets"],
            ["0x000", "0x004", "0x008", "0x00C", "0x010", "0x014", "0x018", "0x01C"],
        )
        self.assertEqual(self.regmap["address_decode"]["misaligned_response"], "DECERR")
        self.assertEqual(self.regmap["address_decode"]["unmapped_response"], "DECERR")
        self.assertEqual(self.regmap["response_encoding"]["OKAY"], "2'b00")
        self.assertEqual(self.regmap["response_encoding"]["SLVERR"], "2'b10")
        self.assertEqual(self.regmap["response_encoding"]["DECERR"], "2'b11")
        self.assertIn("2'b01", self.regmap["response_encoding"]["reserved"])
        self.assertIn("DECERR", self.regmap["address_decode"]["priority"])
        self.assertIn("SLVERR", self.regmap["address_decode"]["priority"])
        self.assertEqual(self.regmap["address_decode"]["read_data_on_error"], "0x0000_0000")
        self.assertEqual(self.regmap["address_decode"]["side_effects_on_error"], "none")
        self.assertEqual(self.regmap["address_decode"]["aliasing"], "none")

        # Clock/reset contract: internal 2FF reset synchronizer, READY=0 window.
        cr = self.regmap["clock_reset"]
        self.assertEqual(cr["clock"], "aclk")
        self.assertEqual(cr["clock_domains"], 1)
        self.assertEqual(cr["asynchronous_inputs"], ["irq_src_i"])
        self.assertEqual(cr["reset"]["signal"], "aresetn")
        self.assertEqual(cr["reset"]["polarity"], "active_low")
        self.assertEqual(cr["reset"]["assertion"], "asynchronous")
        self.assertIn("2FF reset synchronizer", cr["reset"]["release"])
        self.assertIn("2 aclk edges", cr["reset"]["release"])
        self.assertEqual(cr["internal_reset_outputs"]["awready"], 0)
        self.assertEqual(cr["internal_reset_outputs"]["wready"], 0)
        self.assertEqual(cr["internal_reset_outputs"]["arready"], 0)
        self.assertEqual(cr["internal_reset_outputs"]["bvalid"], 0)
        self.assertEqual(cr["internal_reset_outputs"]["rvalid"], 0)
        self.assertEqual(cr["internal_reset_outputs"]["bresp"], "2'b00")
        self.assertEqual(cr["internal_reset_outputs"]["rresp"], "2'b00")
        self.assertEqual(cr["internal_reset_outputs"]["rdata"], "0x0000_0000")
        self.assertEqual(cr["internal_reset_outputs"]["irq_o"], 0)
        self.assertIn("READY=1", cr["after_release"])
        self.assertIn("no B/R", cr["in_flight_transaction"])
        self.assertEqual(
            cr["cdc"]["allowed"],
            ["irq_src_i 2FF synchronizer", "reset release 2FF synchronizer"],
        )
        self.assertEqual(cr["cdc"]["other_cdc"], "none")

        # Reserved bits / fields.
        self.assertEqual(regs["CTRL"]["reserved"], "31:1")
        self.assertEqual(regs["STATUS"]["reserved"], "31:2")
        self.assertEqual(regs["IRQ_STATUS"]["reserved"], "31:4")
        self.assertEqual(regs["IRQ_ENABLE"]["reserved"], "31:4")
        self.assertEqual(regs["IRQ_STATUS"]["fields"][0]["bits"], "3:0")
        self.assertEqual(regs["IRQ_ENABLE"]["fields"][0]["bits"], "3:0")
        self.assertEqual(regs["STATUS"]["fields"][1]["bits"], "1")

        # Interrupt synchronizer / arming contract.
        intr = self.regmap["interrupt"]
        self.assertEqual(intr["source"]["signal"], "irq_src_i")
        self.assertEqual(intr["source"]["width"], 4)
        self.assertEqual(intr["source"]["type"], "level_sensitive")
        self.assertEqual(intr["source"]["polarity"], "active_high")
        self.assertEqual(intr["source"]["asynchronous"], True)
        self.assertEqual(intr["source"]["min_pulse_width"], "none")
        self.assertEqual(intr["source"]["synchronizer"]["stages"], 2)
        self.assertEqual(
            intr["source"]["synchronizer"]["chain"], "irq_src_i -> ff1 -> ff2"
        )
        self.assertEqual(intr["source"]["synchronizer"]["edge_detect"], "ff2 & ~ff2_q")
        self.assertIn("two aclk samples", intr["source"]["synchronizer"]["edge_latency"])
        self.assertIn("2-3 aclk", intr["source"]["synchronizer"]["edge_latency"])
        self.assertEqual(intr["source"]["reset_arming"]["initial"], "per-bit unarmed")
        self.assertIn("Global 2-cycle", intr["source"]["reset_arming"]["startup_counter"])
        sample_point = intr["source"]["reset_arming"]["sample_point"]
        self.assertIn("starts at 0", sample_point)
        self.assertIn("first two aclk edges only increment", sample_point)
        self.assertIn("third edge", sample_point)
        self.assertIn("current ff2 low", sample_point)
        self.assertIn("later edge", sample_point)
        self.assertIn("current ff2", intr["source"]["reset_arming"]["arm_condition"])
        self.assertIn("Only the affected bit", intr["source"]["reset_arming"]["high_through_reset"])
        self.assertEqual(intr["status"]["bits"], "3:0")
        self.assertIn("ff2 vs ff2_q", intr["status"]["set"])
        self.assertIn("wstrb[0]=1", intr["status"]["clear"])
        self.assertIn("wins over", intr["status"]["race"])
        self.assertIn("Does not re-set", intr["status"]["held_high_after_clear"])
        self.assertEqual(intr["status"]["read_effect"], "none")
        self.assertIn("still sets", intr["enable"]["masked_status"])
        self.assertEqual(
            intr["output"]["equation"],
            "irq_o = |(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])",
        )
        self.assertEqual(intr["output"]["type"], "combinational")
        observation = intr["output"]["observation"]
        self.assertIn("After the aclk edge", observation)
        self.assertIn("reflects the new value", observation)
        self.assertIn("TB samples after the edge", observation)
        self.assertIn("pre-edge", observation)

        # Spec key constants / timing.
        for needle in (
            "OKAY=2'b00",
            "SLVERR=2'b10",
            "DECERR=2'b11",
            NEW_ID_TEXT,
            "0x0001_0000",
            "2FF synchronizer",
            "ff2_q",
            "每 bit",
            "startup",
        ):
            self.assertIn(needle, self.spec, needle)
        for offset in self.regmap["address_decode"]["mapped_offsets"]:
            self.assertIn(offset, self.spec)
        self.assertIn("12 位字节地址", self.spec)
        self.assertIn("4 KB", self.spec)

        # 2-cycle response / read-after-write timing contract.
        wt = self.regmap["write_timing"]
        self.assertIn("edge T", wt["side_effect"])
        self.assertIn("T+2", wt["response"])
        self.assertIn("3 aclk cycles", wt["throughput"])
        self.assertIn("T+3", wt["throughput"])
        rt = self.regmap["read_timing"]
        self.assertIn("T+1", rt["data_sample"])
        self.assertIn("T+2", rt["response"])
        self.assertIn("3 aclk cycles", rt["throughput"])
        self.assertIn("T+3", rt["throughput"])
        self.assertIn("read-after-write at the AR edge", self.regmap["same_edge_read_write"])
        self.assertIn("T+1", self.regmap["same_edge_read_write"])
        self.assertIn("pre-edge", self.regmap["same_edge_read_write"])
        self.assertIn("Fixed 2 aclk cycles", self.regmap["response_latency"])
        self.assertEqual(self.model.WRITE_LATENCY, 2)
        self.assertEqual(self.model.READ_LATENCY, 2)

        for needle in (
            "| 写响应延迟 | 2 个 `aclk` 周期",
            "| 读数据采样 | T+1",
            "| 读响应延迟 | 2 个 `aclk` 周期",
            "| 写吞吐 | 每 3 个 `aclk` 周期 1 次写",
            "| 读吞吐 | 每 3 个 `aclk` 周期 1 次读",
            "| 混合吞吐 | 1W+1R 并发；每通道约 3 周期/事务",
            "| 等待状态 | 0 |",
            "内部复位释放 | 2 个 `aclk` 边沿",
            "内部复位期间 READY=0；释放后 READY=1",
        ):
            self.assertIn(needle, self.spec, needle)
        self.assertIn("固定 2-cycle 读写响应", self.spec)
        self.assertIn("read-after-write at the AR edge", self.spec)

        # No residual 1-cycle or read-before-write timing claims in the
        # authoritative spec/regmap/model.
        for doc, text in (
            ("spec", self.spec),
            ("regmap", REGMAP_PATH.read_text(encoding="utf-8")),
            ("model", MODEL_PATH.read_text(encoding="utf-8")),
        ):
            for stale in (
                "read-before-write",
                "1 个 `aclk` 周期",
                "1 aclk cycle",
                "每 2 个 `aclk` 周期",
            ):
                if stale in text:
                    self.fail(f"stale timing text in {doc}: {stale}")

    # ------------------------------------------------------------------
    # Model behavior: reset, constants, decode, strobes
    # ------------------------------------------------------------------
    def test_07_model_reset_and_readonly(self):
        m = self.model.RegFileModel()
        expected = {
            "ID": (NEW_ID_INT, self.model.OKAY),
            "SCRATCH": (0, self.model.OKAY),
            "CTRL": (0, self.model.OKAY),
            "STATUS": (0, self.model.OKAY),
            "IRQ_STATUS": (0, self.model.OKAY),
            "IRQ_ENABLE": (0, self.model.OKAY),
            "SCRATCH2": (0, self.model.OKAY),
            "VERSION": (0x0001_0000, self.model.OKAY),
        }
        for name, value in expected.items():
            self.assertEqual(m.read_reg(name), value, name)
        self.assertEqual(m.irq_o(), 0)
        self.assertEqual(m.status(), 0)
        self.assertEqual(m.sync_ff1, 0)
        self.assertEqual(m.sync_ff2, 0)
        self.assertEqual(m.sync_q, 0)
        self.assertEqual(m.arm_count, 0)
        self.assertEqual(m.armed, [False, False, False, False])

        for name in ("ID", "STATUS", "VERSION"):
            before = m.read_reg(name)
            self.assertEqual(m.write_reg(name, 0xDEAD_BEEF), self.model.SLVERR, name)
            self.assertEqual(m.read_reg(name), before, name)
            self.assertEqual(m.write_reg(name, 0, 0x0), self.model.SLVERR, name)
            self.assertEqual(m.read_reg(name), before, name)

    def test_08_model_address_decode_exhaustive(self):
        m = self.model.RegFileModel()
        mapped = {0x000, 0x004, 0x008, 0x00C, 0x010, 0x014, 0x018, 0x01C}
        ro = {0x000, 0x00C, 0x01C}
        for addr in range(0x1000):
            is_mapped = (addr & 0x3) == 0 and addr in mapped
            data, resp = m.read(addr)
            if is_mapped:
                self.assertEqual(resp, self.model.OKAY, hex(addr))
            else:
                self.assertEqual((data, resp), (0, self.model.DECERR), hex(addr))
            snap = (
                m.scratch,
                m.scratch2,
                m.ctrl_enable,
                m.irq_status,
                m.irq_enable,
                m.sync_ff1,
                m.sync_ff2,
                m.sync_q,
                m.arm_count,
                tuple(m.armed),
            )
            resp = m.write(addr, 0xFFFF_FFFF, 0xF)
            if not is_mapped:
                self.assertEqual(resp, self.model.DECERR, hex(addr))
            elif addr in ro:
                self.assertEqual(resp, self.model.SLVERR, hex(addr))
            else:
                self.assertEqual(resp, self.model.OKAY, hex(addr))
            if not is_mapped or addr in ro:
                self.assertEqual(
                    (
                        m.scratch,
                        m.scratch2,
                        m.ctrl_enable,
                        m.irq_status,
                        m.irq_enable,
                        m.sync_ff1,
                        m.sync_ff2,
                        m.sync_q,
                        m.arm_count,
                        tuple(m.armed),
                    ),
                    snap,
                    f"state changed on error/RO write at {addr:#05x}",
                )
            self.assertNotEqual(resp, 1, "reserved response code driven")

        for addr in range(0x020, 0x1000, 4):
            self.assertEqual(m.read(addr), (0, self.model.DECERR), hex(addr))
            self.assertEqual(m.write(addr, 0, 0xF), self.model.DECERR, hex(addr))
        for addr in range(0x001, 0x1000, 4):
            self.assertEqual(m.read(addr), (0, self.model.DECERR), hex(addr))
            self.assertEqual(m.write(addr, 0, 0xF), self.model.DECERR, hex(addr))

    def test_09_model_all_wstrb_on_scratch(self):
        m = self.model.RegFileModel()
        for name in ("SCRATCH", "SCRATCH2"):
            for strb in range(16):
                m.reset()
                m.write_reg(name, 0xA5A5_5A5A)
                self.assertEqual(
                    m.write_reg(name, 0x1234_5678, strb), self.model.OKAY, name
                )
                expected = merge_bytes(0xA5A5_5A5A, 0x1234_5678, strb)
                self.assertEqual(
                    m.read_reg(name), (expected, self.model.OKAY), (name, strb)
                )
            for lane in range(4):
                m.reset()
                m.write_reg(name, 0xFFFF_FFFF)
                data = 1 << (8 * lane)
                self.assertEqual(m.write_reg(name, data, 1 << lane), self.model.OKAY)
                expected = merge_bytes(0xFFFF_FFFF, data, 1 << lane)
                self.assertEqual(m.read_reg(name), (expected, self.model.OKAY))

    def test_10_model_subword_strobes(self):
        m = self.model.RegFileModel()
        for strb in range(16):
            m.reset()
            self.assertEqual(m.write_reg("CTRL", 0xFFFF_FFFF, strb), self.model.OKAY)
            expected_ctrl = 1 if (strb & 1) else 0
            self.assertEqual(m.read_reg("CTRL"), (expected_ctrl, self.model.OKAY))
            self.assertEqual(m.read_reg("STATUS"), (expected_ctrl, self.model.OKAY))

            m.reset()
            self.assertEqual(
                m.write_reg("IRQ_ENABLE", 0xFFFF_FFFF, strb), self.model.OKAY
            )
            expected_en = 0xF if (strb & 1) else 0
            self.assertEqual(m.read_reg("IRQ_ENABLE"), (expected_en, self.model.OKAY))

            m.reset()
            arm_all(m)
            _ = sample_until_rising(m, 0x1)
            self.assertEqual(
                m.write_reg("IRQ_STATUS", 0xFFFF_FFFF, strb), self.model.OKAY
            )
            expected_status = 0 if (strb & 1) else 0x1
            self.assertEqual(
                m.read_reg("IRQ_STATUS"), (expected_status, self.model.OKAY)
            )

        # W1C clear cannot set a bit; write 0 keeps; upper lanes ignored.
        m.reset()
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xF, 0xF), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))
        m.reset()
        arm_all(m)
        _ = sample_until_rising(m, 0xF)
        self.assertEqual(m.write_reg("IRQ_STATUS", 0x0, 0xF), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0xF, self.model.OKAY))
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xFFFF_FFF0, 0xF), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0xF, self.model.OKAY))
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xA, 0x1), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0b0101, self.model.OKAY))

    # ------------------------------------------------------------------
    # IRQ 2FF / arming / W1C / masking
    # ------------------------------------------------------------------
    def test_11_model_irq_2ff_latency_and_edge_detect(self):
        m = self.model.RegFileModel()
        # Exact startup/arming sequence: two count samples, arm on the next.
        self.assertEqual(m.sample_irq_src(0), 0)
        self.assertEqual((m.arm_count, m.armed), (1, [False, False, False, False]))
        self.assertEqual(m.sample_irq_src(0), 0)
        self.assertEqual((m.arm_count, m.armed), (2, [False, False, False, False]))
        self.assertEqual(m.sample_irq_src(0), 0)
        self.assertEqual((m.arm_count, m.armed), (2, [True, True, True, True]))

        # Exact 2FF latency: ff2 rises after the second sample; edge detect on
        # the third sample; no edge on raw/ff1.
        self.assertEqual(m.sample_irq_src(0xF), 0)
        self.assertEqual((m.sync_ff1, m.sync_ff2, m.sync_q), (0xF, 0, 0))
        self.assertEqual(m.irq_status, 0)
        self.assertEqual(m.sample_irq_src(0xF), 0)
        self.assertEqual((m.sync_ff1, m.sync_ff2, m.sync_q), (0xF, 0xF, 0))
        self.assertEqual(m.irq_status, 0)
        self.assertEqual(m.sample_irq_src(0xF), 0xF)
        self.assertEqual((m.sync_ff1, m.sync_ff2, m.sync_q), (0xF, 0xF, 0xF))
        self.assertEqual(m.irq_status, 0xF)

        # High held does not retrigger; low then high does.
        self.assertEqual(m.sample_irq_src(0xF), 0)
        self.assertEqual(m.irq_status, 0xF)
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xF, 0x1), self.model.OKAY)
        self.assertEqual(m.irq_status, 0)
        for _ in range(6):
            self.assertEqual(m.sample_irq_src(0xF), 0)
        self.assertEqual(m.irq_status, 0)
        drop_low(m)
        self.assertEqual(sample_until_rising(m, 0xF), 0xF)
        self.assertEqual(m.irq_status, 0xF)

    def test_12_model_irq_high_through_reset_and_per_bit_arming(self):
        # All bits high through reset: none arm, no phantom status.
        m = self.model.RegFileModel()
        for _ in range(6):
            self.assertEqual(m.sample_irq_src(0xF), 0)
        self.assertEqual(m.armed, [False, False, False, False])
        self.assertEqual(m.irq_status, 0)
        self.assertEqual(m.irq_o(), 0)
        # After the input goes low, all bits arm; a later high sets.
        arm_all(m)
        self.assertEqual(m.armed, [True, True, True, True])
        self.assertEqual(sample_until_rising(m, 0xF), 0xF)
        self.assertEqual(m.irq_status, 0xF)

        # Per-bit: bit 3 high through reset must not block bits 0-2.
        m.reset()
        for _ in range(6):
            self.assertEqual(m.sample_irq_src(0b1000), 0)
        self.assertEqual(m.armed, [True, True, True, False])
        self.assertEqual(m.irq_status, 0)
        self.assertEqual(sample_until_rising(m, 0b1111), 0b0111)
        self.assertEqual(m.irq_status, 0b0111)
        self.assertFalse(m.armed[3])

        # Clear; keep all high: no retrigger.
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xF, 0x1), self.model.OKAY)
        for _ in range(6):
            self.assertEqual(m.sample_irq_src(0b1111), 0)
        self.assertEqual(m.irq_status, 0)

        # Drop bit 3 low while bits 0-2 stay high: bit 3 arms, then sets.
        for _ in range(3):
            m.sample_irq_src(0b0111)
        self.assertTrue(m.armed[3])
        self.assertEqual(sample_until_rising(m, 0b1111), 0b1000)
        self.assertEqual(m.irq_status, 0b1000)

    def test_13_model_w1c_same_edge_and_masked_status(self):
        m = self.model.RegFileModel()
        # Synchronized set-wins convention: write() then sample_irq_src().
        arm_all(m)
        self.assertEqual(m.sample_irq_src(0x1), 0)
        self.assertEqual(m.sample_irq_src(0x1), 0)
        self.assertEqual(m.irq_status, 0)
        self.assertEqual(m.write_reg("IRQ_STATUS", 0x1, 0x1), self.model.OKAY)
        self.assertEqual(m.sample_irq_src(0x1), 0x1)
        self.assertEqual(m.irq_status, 0x1)

        # Reverse order (set then clear) clears; this is why the convention matters.
        m.write_reg("IRQ_STATUS", 0x1, 0x1)
        self.assertEqual(m.irq_status, 0)

        # Clear while synchronized source stays high: no re-set.
        self.assertEqual(m.sample_irq_src(0x1), 0)
        self.assertEqual(m.irq_status, 0)
        drop_low(m)
        self.assertEqual(sample_until_rising(m, 0x1), 0x1)

        # Masked status still sets; only irq_o is masked.
        m.reset()
        arm_all(m)
        self.assertEqual(m.write_reg("IRQ_ENABLE", 0x0, 0x1), self.model.OKAY)
        self.assertEqual(sample_until_rising(m, 0b0010), 0b0010)
        self.assertEqual(m.irq_status, 0b0010)
        self.assertEqual(m.irq_o(), 0)
        self.assertEqual(m.write_reg("IRQ_ENABLE", 0b0010, 0x1), self.model.OKAY)
        self.assertEqual(m.irq_o(), 1)
        self.assertEqual(m.status(), 0b10)
        self.assertEqual(m.write_reg("IRQ_ENABLE", 0x0, 0x1), self.model.OKAY)
        self.assertEqual(m.irq_o(), 0)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0b0010, self.model.OKAY))

    def test_14_model_ctrl_status_no_gating(self):
        m = self.model.RegFileModel()
        for ctrl in (0, 1):
            m.reset()
            m.write_reg("CTRL", ctrl, 0x1)
            self.assertEqual(m.write_reg("SCRATCH", 0x1234_5678, 0xF), self.model.OKAY)
            self.assertEqual(m.read_reg("SCRATCH"), (0x1234_5678, self.model.OKAY))
            arm_all(m)
            self.assertEqual(sample_until_rising(m, 0x5), 0x5)
            self.assertEqual(m.write_reg("IRQ_ENABLE", 0x5, 0x1), self.model.OKAY)
            self.assertEqual(m.irq_o(), 1)
            self.assertEqual(m.read_reg("STATUS"), (ctrl | 0b10, self.model.OKAY))
            self.assertEqual(m.write_reg("IRQ_STATUS", 0x5, 0x1), self.model.OKAY)
            self.assertEqual(m.irq_o(), 0)
            self.assertEqual(m.read_reg("STATUS"), (ctrl, self.model.OKAY))

    def test_15_model_error_isolation_and_read_side_effects(self):
        m = self.model.RegFileModel()
        arm_all(m)
        _ = sample_until_rising(m, 0xF)
        m.write_reg("IRQ_ENABLE", 0xF, 0x1)
        m.write_reg("SCRATCH", 0xCAFE_BABE)
        m.write_reg("SCRATCH2", 0x1234_5678)
        m.write_reg("CTRL", 1, 0x1)
        m.write_reg("IRQ_STATUS", 0x1, 0x1)

        def snap():
            return (
                m.scratch,
                m.scratch2,
                m.ctrl_enable,
                m.irq_status,
                m.irq_enable,
                m.sync_ff1,
                m.sync_ff2,
                m.sync_q,
                m.arm_count,
                tuple(m.armed),
                m.irq_o(),
            )

        initial = snap()
        for addr in (0x001, 0x002, 0x003, 0x005, 0x007, 0xFFF, 0x020, 0x024, 0x100, 0xFFC):
            self.assertEqual(m.read(addr), (0, self.model.DECERR), hex(addr))
            self.assertEqual(m.write(addr, 0xFFFF_FFFF, 0xF), self.model.DECERR, hex(addr))
            self.assertEqual(snap(), initial, f"error access changed state: {addr:#05x}")

        for name in ("ID", "STATUS", "VERSION"):
            before = snap()
            self.assertEqual(m.write_reg(name, 0xFFFF_FFFF), self.model.SLVERR)
            self.assertEqual(m.write_reg(name, 0, 0x0), self.model.SLVERR)
            self.assertEqual(snap(), before, name)

        before = snap()
        for name in (
            "ID",
            "SCRATCH",
            "CTRL",
            "STATUS",
            "IRQ_STATUS",
            "IRQ_ENABLE",
            "SCRATCH2",
            "VERSION",
        ):
            data, resp = m.read_reg(name)
            self.assertEqual(resp, self.model.OKAY, name)
        self.assertEqual(snap(), before)

    def test_16_model_same_edge_read_conventions(self):
        """Model read-after-write at the AR edge via documented call order.

        write() then read() models a T write visible to a T read whose data is
        sampled at T+1. read() then write() models a T read followed by a T+1
        write, which is pre-edge for that read.
        """
        m = self.model.RegFileModel()
        m.write_reg("SCRATCH", 0x1111_1111)
        # T write then T read: read-after-write, new value visible.
        m.write_reg("SCRATCH", 0x2222_2222)
        self.assertEqual(m.read_reg("SCRATCH"), (0x2222_2222, self.model.OKAY))
        # T read then T+1 write: the read returns the pre-edge old value.
        observed = m.read_reg("SCRATCH")
        m.write_reg("SCRATCH", 0x3333_3333)
        self.assertEqual(observed, (0x2222_2222, self.model.OKAY))
        self.assertEqual(m.read_reg("SCRATCH"), (0x3333_3333, self.model.OKAY))

        m.reset()
        # T CTRL write then T STATUS read: new value visible.
        m.write_reg("CTRL", 1, 0x1)
        self.assertEqual(m.read_reg("STATUS"), (1, self.model.OKAY))
        # T STATUS read then T+1 CTRL write: read returns the pre-edge value.
        observed = m.read_reg("STATUS")
        m.write_reg("CTRL", 0, 0x1)
        self.assertEqual(observed, (1, self.model.OKAY))
        self.assertEqual(m.read_reg("STATUS"), (0, self.model.OKAY))

        m.reset()
        arm_all(m)
        _ = sample_until_rising(m, 0x1)
        # T IRQ_ENABLE write then T STATUS read: new irq_o visible.
        m.write_reg("IRQ_ENABLE", 0x1, 0x1)
        self.assertEqual(m.read_reg("STATUS"), (0b10, self.model.OKAY))
        # T STATUS read then T+1 IRQ_ENABLE write: pre-edge old value.
        observed = m.read_reg("STATUS")
        m.write_reg("IRQ_ENABLE", 0x0, 0x1)
        self.assertEqual(observed, (0b10, self.model.OKAY))
        self.assertEqual(m.read_reg("STATUS"), (0, self.model.OKAY))

        # T IRQ set then T IRQ_STATUS read: set visible.
        m.reset()
        arm_all(m)
        _ = sample_until_rising(m, 0x1)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0b0001, self.model.OKAY))
        # T IRQ_STATUS read then T+1 W1C clear: pre-edge old value.
        observed = m.read_reg("IRQ_STATUS")
        m.write_reg("IRQ_STATUS", 0x1, 0x1)
        self.assertEqual(observed, (0b0001, self.model.OKAY))
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))

    # ------------------------------------------------------------------
    # Open questions / grilling records
    # ------------------------------------------------------------------
    def test_17_open_questions_and_grill(self):
        oq = OQ_PATH.read_text(encoding="utf-8")
        grill = GRILL_PATH.read_text(encoding="utf-8")
        self.assertIn("未决问题：0", oq)
        self.assertIn("无。", oq)
        self.assertIn("无。", grill)

        decisions = sorted(set(re.findall(r"\bD-\d{2}\b", oq)))
        self.assertEqual(decisions, [f"D-{i:02d}" for i in range(1, 29)])
        for line in oq.splitlines():
            if line.startswith("| `D-"):
                cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
                self.assertEqual(len(cells), 5, line)
                self.assertEqual(cells[4], "resolved", line)

        gqs = sorted(set(re.findall(r"GQ-S1-\d{2}", grill)))
        self.assertEqual(gqs, [f"GQ-S1-{i:02d}" for i in range(1, 34)])
        self.assertEqual(len(gqs), 33)
        for line in grill.splitlines():
            if line.startswith("| GQ-S1-"):
                cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
                self.assertEqual(len(cells), 6, line)
                self.assertEqual(cells[4], "resolved", line)
                self.assertGreater(len(cells[1]), 20, line)
                self.assertGreater(len(cells[2]), 40, line)
                self.assertGreater(len(cells[3]), 10, line)
                self.assertTrue(
                    any(tag in cells[2] for tag in ("F-", "D-", "regmap", "spec", "model")),
                    line,
                )

        req_ids = {f"F-{i:03d}" for i in range(1, 58)}
        for doc, text in (("open_questions", oq), ("grill", grill)):
            refs = set(re.findall(r"\bF-\d{3}\b", text))
            self.assertTrue(refs <= req_ids, f"{doc}: unknown requirements {refs - req_ids}")

        self.assertEqual(self.manifest["open_questions"], [])
        self.assertEqual(self.manifest["blockers"], [])

        for needle in (
            "set wins",
            "read-after-write",
            "T+1",
            "T+2",
            "2-cycle",
            "DECERR",
            "SLVERR",
            "一个写事务 + 一个读事务",
            "2FF",
            "per-bit",
            "高穿复位",
            "CTRL.ENABLE",
        ):
            self.assertIn(needle, grill)

    # ------------------------------------------------------------------
    # Spec structure, assumptions, evidence metadata
    # ------------------------------------------------------------------
    def test_18_spec_structure_and_timing(self):
        for header in (
            "## 1. 目的与范围",
            "## 2. 接口契约",
            "## 3. 寄存器映射",
            "## 4. 功能需求",
            "## 5. 时序与性能",
            "## 6. 错误、中断与边界情况",
            "## 7. 假设",
            "## 8. 待决问题",
            "## 9. 追踪",
            "## 10. 参考模型说明",
            "## 11. 范围外",
        ):
            self.assertIn(header, self.spec, header)
        self.assertIn("Spec version | 2", self.spec)
        self.assertIn("Ready for G1 review", self.spec)
        self.assertIn("| IRQ 同步延迟 | 2FF + 第二级边沿检测", self.spec)
        self.assertIn("| 内部复位释放 | 2 个 `aclk` 边沿", self.spec)
        self.assertIn("| 复位恢复 | 内部复位期间 READY=0；释放后 READY=1", self.spec)
        self.assertIn("固定 2-cycle 读写响应", self.spec)
        self.assertIn("| 写响应延迟 | 2 个 `aclk` 周期", self.spec)
        self.assertIn("| 读数据采样 | T+1", self.spec)
        self.assertIn("| 读响应延迟 | 2 个 `aclk` 周期", self.spec)
        self.assertIn("| 写吞吐 | 每 3 个 `aclk` 周期 1 次写", self.spec)
        self.assertIn("| 读吞吐 | 每 3 个 `aclk` 周期 1 次读", self.spec)
        self.assertIn("| 等待状态 | 0 |", self.spec)

        spec_a = re.findall(r"^\| (A\d+) \|", self.spec, flags=re.MULTILINE)
        self.assertEqual(spec_a, [f"A{i}" for i in range(1, 21)])
        man_a = [a.split(":", 1)[0] for a in self.manifest["assumptions"]]
        self.assertEqual(man_a, [f"A{i}" for i in range(1, 21)])

        instance = self.model.RegFileModel()
        for api in (
            "reset",
            "read",
            "write",
            "sample_irq_src",
            "irq_o",
            "status",
            "read_reg",
            "write_reg",
        ):
            self.assertTrue(callable(getattr(instance, api, None)), api)
        self.assertIn("transaction-level", self.model.__doc__.lower())
        self.assertIn("cycle-aware", self.model.__doc__.lower())
        self.assertIn("sample_irq_src", self.spec)
        self.assertIn("ff2_q", self.spec)
        self.assertIn("每 bit", self.spec)
        self.assertIn("startup counter", self.spec)
        self.assertEqual(self.model.WRITE_LATENCY, 2)
        self.assertEqual(self.model.READ_LATENCY, 2)

    def test_19_manifest_evidence_and_metadata(self):
        evidence = {item["path"]: item for item in self.manifest["evidence"]}
        self.assertEqual(set(evidence), {"grill.md", "evidence/model_selftest.log"})
        self.assertIn("33", evidence["grill.md"]["note"])
        self.assertIn("resolved", evidence["grill.md"]["note"].lower())
        self.assertIn("PASS", evidence["evidence/model_selftest.log"]["note"])
        self.assertIn("exit", evidence["evidence/model_selftest.log"]["note"])
        self.assertEqual(len(self.manifest["assumptions"]), 20)
        for item in self.manifest["context"]:
            self.assertTrue((S1_DIR / item["path"]).exists(), item["path"])

    # ------------------------------------------------------------------
    # Deliberate documentation-consistency checks (expected findings)
    # ------------------------------------------------------------------
    def test_20_no_stale_synchronous_or_old_reset_text(self):
        # This is the central residual-contract check: the interface preamble
        # must not say that all inputs are sampled at aclk, because irq_src_i
        # is asynchronous and aresetn is an asynchronous reset.
        stale_intro = "所有输入在 `aclk` 上升沿采样"
        if stale_intro in self.spec:
            self.fail(
                f"SPEC §2.1 still says '{stale_intro}', which contradicts "
                "asynchronous irq_src_i and asynchronous aresetn"
            )
        for stale in (
            "外部保证同步",
            "不插入同步器",
            "prev_irq_src",
            "prev=0",
            "复位期间 READY 为 1",
            "复位期间 `awready=1`",
        ):
            if stale in self.spec:
                self.fail(f"stale contract text found: {stale}")
        for old in OLD_ID_VALUES:
            if old in self.spec:
                self.fail(f"old ID constant found in spec: {old}")
            if old in REGMAP_PATH.read_text(encoding="utf-8"):
                self.fail(f"old ID constant found in regmap: {old}")
            if old in MODEL_PATH.read_text(encoding="utf-8"):
                self.fail(f"old ID constant found in model: {old}")
        for doc, text in (
            ("spec", self.spec),
            ("regmap", REGMAP_PATH.read_text(encoding="utf-8")),
            ("model", MODEL_PATH.read_text(encoding="utf-8")),
        ):
            for stale in (
                "read-before-write",
                "1 个 `aclk` 周期",
                "1 aclk cycle",
                "每 2 个 `aclk` 周期",
            ):
                if stale in text:
                    self.fail(f"stale timing text in {doc}: {stale}")

    def test_21_assumption_table_mirror(self):
        # Spec §7 and manifest assumptions must agree on the full A1-A20 list.
        spec_a = re.findall(r"^\| (A\d+) \|", self.spec, flags=re.MULTILINE)
        man_a = [a.split(":", 1)[0] for a in self.manifest["assumptions"]]
        self.assertEqual(spec_a, man_a)

    def test_22_precision_clauses(self):
        oq = OQ_PATH.read_text(encoding="utf-8")

        f053 = self.spec.split("**F-053**", 1)[1].split("**F-054**", 1)[0]
        for needle in (
            "内部复位释放后",
            "`arm_count` 从 0 开始",
            "前两个 `aclk` 沿只递增",
            "从第三个 `aclk`",
            "current `ff2[i]` 为低",
            "后续某个沿",
        ):
            self.assertIn(needle, f053, f"F-053: {needle}")

        f044 = self.spec.split("**F-044**", 1)[1].split("**F-045**", 1)[0]
        for needle in (
            "沿之后",
            "立即反映新值",
            "TB 在该沿之后采样",
            "read-after-write at the AR edge",
            "T+1 为 pre-edge",
        ):
            self.assertIn(needle, f044, f"F-044: {needle}")

        for needle in (
            "Arming sample point",
            "前两个 `aclk` 沿只递增",
            "从第三个 `aclk` 沿起",
            "current `ff2[i]` 为低",
            "后续某个沿",
        ):
            self.assertIn(needle, self.spec, f"§6.3: {needle}")
        for needle in (
            "`irq_o` 观察点",
            "更新沿后立即反映新值",
            "`STATUS` 读在 T+1 采样",
            "T+1 的更新为 pre-edge",
        ):
            self.assertIn(needle, self.spec, f"§5: {needle}")

        d16 = oq.split("### D-16", 1)[1].split("### D-17", 1)[0]
        for needle in (
            "沿之后",
            "组合 `irq_o` 在同一周期",
            "TB 在沿后采样",
            "read-after-write at the",
            "T+1 的更新为 pre-edge",
        ):
            self.assertIn(needle, d16, f"D-16: {needle}")

        d23 = oq.split("### D-23", 1)[1].split("### D-24", 1)[0]
        for needle in (
            "从 0 开始",
            "前两个 `aclk` 沿只递增",
            "从第三个 `aclk` 沿起",
            "current `ff2`",
            "后续某个沿",
        ):
            self.assertIn(needle, d23, f"D-23: {needle}")

        d26 = oq.split("### D-26", 1)[1].split("---", 1)[0]
        for needle in ("D-16", "沿后立即反映新值", "T+1 的更新为 pre-edge"):
            self.assertIn(needle, d26, f"D-26: {needle}")

        man = {a.split(":", 1)[0]: a for a in self.manifest["assumptions"]}
        for needle in ("masks irq_o", "masked status bits still set"):
            self.assertIn(needle, man["A18"], f"A18: {needle}")
        for needle in ("ID=0x4158_494C", "VERSION=0x0001_0000"):
            self.assertIn(needle, man["A19"], f"A19: {needle}")
        for needle in (
            "starts at 0",
            "first two aclk edges only increment",
            "third edge",
            "current ff2",
            "later edge",
        ):
            self.assertIn(needle, man["A20"], f"A20: {needle}")

        a20_spec = self.spec.split("| A20 |", 1)[1].split("|", 1)[0]
        for needle in ("第三个沿起", "current `ff2`", "高穿复位"):
            self.assertIn(needle, a20_spec, f"spec A20: {needle}")

    def test_23_timing_contract(self):
        # F-017 defines T/T+2 write and T/T+1/T+2 read timing.
        f017 = self.spec.split("**F-017**", 1)[1].split("**F-018**", 1)[0]
        for needle in (
            "握手沿 T",
            "副作用",
            "T+2",
            "T+1",
            "rvalid",
            "bvalid",
        ):
            self.assertIn(needle, f017, f"F-017: {needle}")

        # F-018 defines read-after-write at the AR edge.
        f018 = self.spec.split("**F-018**", 1)[1].split("**F-019**", 1)[0]
        for needle in (
            "read-after-write at the AR edge",
            "T+1",
            "pre-edge",
            "W1C",
            "IRQ",
        ):
            self.assertIn(needle, f018, f"F-018: {needle}")

        # New timing requirements.
        f055 = self.spec.split("**F-055**", 1)[1].split("**F-056**", 1)[0]
        for needle in ("AR", "T+1", "T+2", "rvalid", "rdata", "rresp"):
            self.assertIn(needle, f055, f"F-055: {needle}")
        f056 = self.spec.split("**F-056**", 1)[1].split("**F-057**", 1)[0]
        for needle in ("T", "T+2", "bvalid", "bresp"):
            self.assertIn(needle, f056, f"F-056: {needle}")
        f057 = self.spec.split("**F-057**", 1)[1].split("---", 1)[0]
        for needle in ("3 个 `aclk`", "T+3", "1 个", "写事务", "读事务"):
            self.assertIn(needle, f057, f"F-057: {needle}")

        # Regmap timing fields.
        self.assertIn("T+2", self.regmap["write_timing"]["response"])
        self.assertIn("T+1", self.regmap["read_timing"]["data_sample"])
        self.assertIn("T+2", self.regmap["read_timing"]["response"])
        self.assertIn("3 aclk cycles", self.regmap["write_timing"]["throughput"])
        self.assertIn("3 aclk cycles", self.regmap["read_timing"]["throughput"])
        self.assertIn("read-after-write at the AR edge", self.regmap["same_edge_read_write"])
        self.assertIn("pre-edge", self.regmap["same_edge_read_write"])
        self.assertIn("Fixed 2 aclk cycles", self.regmap["response_latency"])

        # Model timing constants.
        self.assertEqual(self.model.WRITE_LATENCY, 2)
        self.assertEqual(self.model.READ_LATENCY, 2)

        # No residual old timing claims in the authoritative artifacts.
        for doc, text in (
            ("spec", self.spec),
            ("regmap", REGMAP_PATH.read_text(encoding="utf-8")),
            ("model", MODEL_PATH.read_text(encoding="utf-8")),
        ):
            for stale in (
                "read-before-write",
                "1 个 `aclk` 周期",
                "1 aclk cycle",
                "每 2 个 `aclk` 周期",
            ):
                if stale in text:
                    self.fail(f"stale timing text in {doc}: {stale}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
