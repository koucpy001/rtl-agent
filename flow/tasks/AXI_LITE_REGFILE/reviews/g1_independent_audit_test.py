#!/usr/bin/env python3
"""Independent G1 audit for AXI_LITE_REGFILE.

Reviewer-owned read-only audit helper.  It does not modify S0/S1 artifacts
except that the model self-test is executed exactly as documented, which
rewrites its own evidence log (S1_spec/evidence/model_selftest.log).

Run:
    python3 -m unittest discover -s flow/tasks/AXI_LITE_REGFILE/reviews \
        -p 'g1_independent_audit_test.py' -v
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
    "spec.md": "0f8d7ca4d58fa71e3f77d3ec5179886dd4ac109d93fb0813a91b305a3deb9f82",
    "regmap.yaml": "388033a0867a7e401f5e7f9589a0119ddac4dc2a2817649d1dd08254399ba195",
    "model.py": "c6509126bf1d2a0f006e88a7b805c81a429c8dafb7ad8232c0e6c2112dccdbee",
    "open_questions.md": "f5b5e6ed083404548c7de5b63c115d722068e5683b4dd1b42bf0881a5399c2f9",
    "model_selftest.log": "00cf879c4e791ac362850f88770852e77df1b0410b35c950edda158dc3099a9c",
}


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
        self.assertEqual(self.manifest["version"], 5)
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

        # S0 artifacts that S1 records as inputs.
        self.assertEqual(
            sha256(S0_BRIEF), "334950000f2739819659f016b9a68134175084eb3359a49f5c5e513c44c4dcdf"
        )
        self.assertEqual(
            sha256(S0_MANIFEST),
            "3f2417d5dde02bd0af46108e0cb18480496f753d92888f0021421597df1f9e1b",
        )

    def test_02_gate_state_and_task_policy(self):
        task = load_yaml(TASK_YAML_PATH)
        gates = load_yaml(GATES_PATH)
        self.assertEqual(task["doc_language"]["design"], "zh-CN")
        self.assertEqual(task["doc_language"]["review"], "en")
        self.assertEqual(task["review_policy"]["design_grilling"], True)
        self.assertEqual(task["review_policy"]["strict_evidence"], True)
        self.assertEqual(task["inherits"], [])
        for gate in ("G1", "G2", "G3", "ACCEPT"):
            self.assertEqual(gates["gates"][gate]["status"], "pending", gate)
            self.assertIsNone(gates["gates"][gate]["approved_by"], gate)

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
        ids = re.findall(r"\*\*(F-\d{3})\*\*[：:]", self.spec)
        expected = [f"F-{i:03d}" for i in range(1, 51)]
        self.assertEqual(sorted(ids), expected)
        self.assertEqual(len(ids), len(set(ids)), "duplicate requirement ID")

        rows = []
        for line in self.spec.splitlines():
            if line.startswith("| F-"):
                cells = [c.strip() for c in line.strip().strip("|").split("|")]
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

        # Every requirement definition is followed by substantive text.
        defs = re.findall(r"\*\*(F-\d{3})\*\*[：:]\s*(.+)", self.spec)
        self.assertEqual(len(defs), 50)
        for req_id, text in defs:
            self.assertGreater(len(text.strip()), 10, f"{req_id}: empty requirement")

        # Section group counts: 9 + 10 + 8 + 13 + 5 + 5 = 50.
        groups = [
            ("4.1", 1, 9),
            ("4.2", 10, 19),
            ("4.3", 20, 27),
            ("4.4", 28, 40),
            ("4.5", 41, 45),
            ("4.6", 46, 50),
        ]
        for _, lo, hi in groups:
            for num in range(lo, hi + 1):
                self.assertIn(f"F-{num:03d}", ids)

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

        reset_expected = {
            "awready": "1",
            "wready": "1",
            "arready": "1",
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

        # F-001 must mention every port name.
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
            "ID": ("0x000", "RO", 0x4158_4C52),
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

        # Model address/access/constant tables.
        self.assertEqual(
            set(self.model.REG_OFFSETS), set(expected)
        )
        for name, (offset, access, _) in expected.items():
            self.assertEqual(self.model.REG_OFFSETS[name], int(offset, 16), name)
            self.assertEqual(self.model.REG_ACCESS[int(offset, 16)], access, name)
        self.assertEqual(self.model.ID_VALUE, 0x4158_4C52)
        self.assertEqual(self.model.VERSION_VALUE, 0x0001_0000)
        self.assertEqual(
            (self.model.OKAY, self.model.SLVERR, self.model.DECERR), (0, 2, 3)
        )

        # Address decode and response encoding.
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
        self.assertEqual(
            self.regmap["response_encoding"]["OKAY"], "2'b00"
        )
        self.assertEqual(
            self.regmap["response_encoding"]["SLVERR"], "2'b10"
        )
        self.assertEqual(
            self.regmap["response_encoding"]["DECERR"], "2'b11"
        )
        self.assertIn("2'b01", self.regmap["response_encoding"]["reserved"])
        self.assertIn("DECERR", self.regmap["address_decode"]["priority"])
        self.assertIn("SLVERR", self.regmap["address_decode"]["priority"])
        self.assertEqual(
            self.regmap["address_decode"]["read_data_on_error"], "0x0000_0000"
        )
        self.assertEqual(self.regmap["address_decode"]["side_effects_on_error"], "none")
        self.assertEqual(self.regmap["address_decode"]["aliasing"], "none")

        # Field layout / reserved bits.
        self.assertEqual(regs["CTRL"]["fields"][0]["name"], "ENABLE")
        self.assertEqual(regs["CTRL"]["fields"][0]["bits"], "0")
        self.assertEqual(regs["CTRL"]["reserved"], "31:1")
        self.assertEqual(regs["STATUS"]["fields"][0]["name"], "ENABLE")
        self.assertEqual(regs["STATUS"]["fields"][0]["bits"], "0")
        self.assertEqual(regs["STATUS"]["fields"][1]["name"], "IRQ")
        self.assertEqual(regs["STATUS"]["fields"][1]["bits"], "1")
        self.assertEqual(regs["STATUS"]["reserved"], "31:2")
        self.assertEqual(regs["IRQ_STATUS"]["fields"][0]["bits"], "3:0")
        self.assertEqual(regs["IRQ_STATUS"]["reserved"], "31:4")
        self.assertEqual(regs["IRQ_ENABLE"]["fields"][0]["bits"], "3:0")
        self.assertEqual(regs["IRQ_ENABLE"]["reserved"], "31:4")
        for name in ("SCRATCH", "SCRATCH2", "ID", "VERSION"):
            self.assertIn("31:0", regs[name]["fields"][0]["bits"], name)

        # Interrupt definition consistency.
        intr = self.regmap["interrupt"]
        self.assertEqual(intr["source"]["signal"], "irq_src_i")
        self.assertEqual(intr["source"]["width"], 4)
        self.assertEqual(intr["source"]["reset_previous"], "0x0")
        self.assertIn("every rising aclk edge", intr["source"]["sampling"])
        self.assertEqual(intr["status"]["register"], "IRQ_STATUS")
        self.assertEqual(intr["status"]["bits"], "3:0")
        self.assertIn("0-to-1", intr["status"]["set"])
        self.assertIn("wstrb[0]=1", intr["status"]["clear"])
        self.assertIn("WDATA[i]=1", intr["status"]["clear"])
        self.assertIn("set event wins", intr["status"]["race"])
        self.assertEqual(intr["status"]["read_effect"], "none")
        self.assertEqual(intr["enable"]["register"], "IRQ_ENABLE")
        self.assertEqual(intr["enable"]["bits"], "3:0")
        self.assertEqual(intr["output"]["signal"], "irq_o")
        self.assertEqual(intr["output"]["type"], "combinational")
        self.assertEqual(intr["output"]["polarity"], "active_high")
        self.assertEqual(
            intr["output"]["equation"],
            "irq_o = |(IRQ_STATUS[3:0] & IRQ_ENABLE[3:0])",
        )
        self.assertEqual(intr["output"]["reset"], 0)

        # Access-rule statements.
        rules = self.regmap["access_rules"]
        self.assertIn("SLVERR", rules["RO"])
        self.assertIn("cannot set", rules["W1C"])
        self.assertIn("Read as 0", rules["reserved_bits"])
        self.assertIn("DECERR", rules["reserved_addresses"])
        self.assertEqual(rules["read_side_effects"], "none")
        self.assertIn("wstrb[i]=1", rules["byte_strobes"])
        self.assertIn("OKAY", rules["zero_strobe_write"])
        self.assertIn("SLVERR", rules["zero_strobe_write"])
        self.assertIn("do not modify", rules["error_effect"])
        self.assertIn("read-before-write", self.regmap["write_timing"]["same_edge_read_write"])
        self.assertEqual(self.regmap["outstanding_transactions"]["write"], 1)
        self.assertEqual(self.regmap["outstanding_transactions"]["read"], 1)

        # Spec requirement text key constants.
        for needle in (
            "OKAY=2'b00",
            "SLVERR=2'b10",
            "DECERR=2'b11",
            "0x4158_4C52",
            "0x0001_0000",
        ):
            self.assertIn(needle, self.spec, needle)
        for offset in self.regmap["address_decode"]["mapped_offsets"]:
            self.assertIn(offset, self.spec)
        self.assertIn("12 位字节地址", self.spec)
        self.assertIn("4 KB", self.spec)
        self.assertIn("一个写事务和一个读事务", self.spec)

    # ------------------------------------------------------------------
    # Model behavior: reset, constants, decode
    # ------------------------------------------------------------------
    def test_07_model_reset_and_readonly(self):
        m = self.model.RegFileModel()
        expected = {
            "ID": (0x4158_4C52, self.model.OKAY),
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
            # Snapshot architectural state.
            snap = (
                m.scratch,
                m.scratch2,
                m.ctrl_enable,
                m.irq_status,
                m.irq_enable,
                m.prev_irq_src,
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
                        m.prev_irq_src,
                    ),
                    snap,
                    f"state changed on error/RO write at {addr:#05x}",
                )
            if not is_mapped:
                self.assertNotEqual(resp, 1, "reserved response code driven")

        # No alias: every aligned address outside the map is DECERR.
        for addr in range(0x020, 0x1000, 4):
            self.assertEqual(m.read(addr), (0, self.model.DECERR), hex(addr))
            self.assertEqual(m.write(addr, 0, 0xF), self.model.DECERR, hex(addr))
        # Every misaligned address is DECERR and cannot change state.
        for addr in range(0x001, 0x1000, 4):
            self.assertEqual(m.read(addr), (0, self.model.DECERR), hex(addr))
            self.assertEqual(m.write(addr, 0, 0xF), self.model.DECERR, hex(addr))
        for addr in range(0x002, 0x1000, 4):
            self.assertEqual(m.read(addr), (0, self.model.DECERR), hex(addr))
        for addr in range(0x003, 0x1000, 4):
            self.assertEqual(m.read(addr), (0, self.model.DECERR), hex(addr))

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
                self.assertEqual(m.read_reg(name), (expected, self.model.OKAY), (name, strb))
            # every lane individually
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
            m.set_irq_sources(0xF)
            self.assertEqual(
                m.write_reg("IRQ_STATUS", 0xFFFF_FFFF, strb), self.model.OKAY
            )
            expected_status = 0 if (strb & 1) else 0xF
            self.assertEqual(
                m.read_reg("IRQ_STATUS"), (expected_status, self.model.OKAY)
            )

        # W1C clear cannot set a bit.
        m.reset()
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xF, 0xF), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))
        # W1C write 0 keeps bits; upper bits ignore writes.
        m.reset()
        m.set_irq_sources(0xF)
        self.assertEqual(m.write_reg("IRQ_STATUS", 0x0, 0xF), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0xF, self.model.OKAY))
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xFFFF_FFF0, 0xF), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0xF, self.model.OKAY))
        # W1C preserves unselected bits: 0xF clear bits 1 and 3 -> 0b0101.
        self.assertEqual(m.write_reg("IRQ_STATUS", 0xA, 0x1), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0b0101, self.model.OKAY))

    # ------------------------------------------------------------------
    # Interrupt model
    # ------------------------------------------------------------------
    def test_11_model_irq_bits_and_sticky(self):
        m = self.model.RegFileModel()
        for bit in range(4):
            mask = 1 << bit
            m.reset()
            self.assertEqual(m.set_irq_sources(mask), mask)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (mask, self.model.OKAY))
            self.assertEqual(m.irq_o(), 0)  # masked by default
            self.assertEqual(m.set_irq_sources(mask), 0)  # no new edge
            self.assertEqual(m.read_reg("IRQ_STATUS"), (mask, self.model.OKAY))
            self.assertEqual(m.write_reg("IRQ_ENABLE", mask, 0x1), self.model.OKAY)
            self.assertEqual(m.irq_o(), 1)
            self.assertEqual(m.write_reg("IRQ_STATUS", mask, 0x1), self.model.OKAY)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))
            self.assertEqual(m.irq_o(), 0)
            # Clear while source stays high: no re-assert.
            self.assertEqual(m.set_irq_sources(mask), 0)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))
            # Source low, then rise again.
            self.assertEqual(m.set_irq_sources(0), 0)
            self.assertEqual(m.set_irq_sources(mask), mask)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (mask, self.model.OKAY))
            # Sticky across a falling edge.
            self.assertEqual(m.set_irq_sources(0), 0)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (mask, self.model.OKAY))

        # All 16 source patterns: the first sample after reset sets exactly it.
        for pattern in range(16):
            m.reset()
            self.assertEqual(m.set_irq_sources(pattern), pattern)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (pattern, self.model.OKAY))
            self.assertEqual(m.set_irq_sources(pattern), 0)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (pattern, self.model.OKAY))

    def test_12_model_irq_output_equation_and_status(self):
        m = self.model.RegFileModel()
        for pattern in range(16):
            for enable in range(16):
                m.reset()
                if pattern:
                    self.assertEqual(m.set_irq_sources(pattern), pattern)
                self.assertEqual(
                    m.write_reg("IRQ_ENABLE", enable, 0x1), self.model.OKAY
                )
                expected = 1 if (pattern & enable) else 0
                self.assertEqual(m.irq_o(), expected, (pattern, enable))
                self.assertEqual(
                    m.read_reg("IRQ_ENABLE"), (enable, self.model.OKAY)
                )
                self.assertEqual(
                    m.read_reg("IRQ_STATUS"), (pattern, self.model.OKAY)
                )

        for ctrl in (0, 1):
            for pattern in range(16):
                for enable in range(16):
                    m.reset()
                    m.write_reg("CTRL", ctrl, 0x1)
                    if pattern:
                        m.set_irq_sources(pattern)
                    m.write_reg("IRQ_ENABLE", enable, 0x1)
                    irq = 1 if (pattern & enable) else 0
                    expected_status = ctrl | (irq << 1)
                    self.assertEqual(m.status(), expected_status, (ctrl, pattern, enable))
                    self.assertEqual(
                        m.read_reg("STATUS"),
                        (expected_status, self.model.OKAY),
                        (ctrl, pattern, enable),
                    )

    def test_13_model_ctrl_enable_does_not_gate(self):
        m = self.model.RegFileModel()
        for ctrl in (0, 1):
            m.reset()
            m.write_reg("CTRL", ctrl, 0x1)
            # Scratch read/write still works with ENABLE=0.
            self.assertEqual(m.write_reg("SCRATCH", 0x1234_5678, 0xF), self.model.OKAY)
            self.assertEqual(m.read_reg("SCRATCH"), (0x1234_5678, self.model.OKAY))
            # Interrupt set/enable/clear still works with ENABLE=0.
            self.assertEqual(m.set_irq_sources(0x5), 0x5)
            self.assertEqual(m.write_reg("IRQ_ENABLE", 0x5, 0x1), self.model.OKAY)
            self.assertEqual(m.irq_o(), 1)
            self.assertEqual(m.read_reg("STATUS"), (ctrl | 0b10, self.model.OKAY))
            self.assertEqual(m.write_reg("IRQ_STATUS", 0x5, 0x1), self.model.OKAY)
            self.assertEqual(m.irq_o(), 0)
            self.assertEqual(m.read_reg("STATUS"), (ctrl, self.model.OKAY))

    def test_14_model_same_edge_conventions(self):
        m = self.model.RegFileModel()
        # Read-before-write for SCRATCH.
        m.reset()
        m.write_reg("SCRATCH", 0x1111_1111)
        old = m.read_reg("SCRATCH")
        same_edge_write = 0x2222_2222
        # Documented convention: read first, then write.
        observed = m.read_reg("SCRATCH")
        m.write_reg("SCRATCH", same_edge_write)
        self.assertEqual(observed, old)
        self.assertEqual(m.read_reg("SCRATCH"), (same_edge_write, self.model.OKAY))

        # Read-before-write for STATUS/CTRL (same-edge).
        m.reset()
        m.write_reg("CTRL", 1, 0x1)
        observed = m.read_reg("STATUS")
        m.write_reg("CTRL", 0, 0x1)
        self.assertEqual(observed, (1, self.model.OKAY))
        self.assertEqual(m.read_reg("STATUS"), (0, self.model.OKAY))

        # Read-before-event for STATUS/IRQ (same-edge).
        m.reset()
        m.set_irq_sources(0x1)
        m.write_reg("IRQ_ENABLE", 0x1, 0x1)
        observed = m.read_reg("STATUS")
        m.set_irq_sources(0x0)
        m.write_reg("IRQ_ENABLE", 0x0, 0x1)
        self.assertEqual(observed, (0b10, self.model.OKAY))
        self.assertEqual(m.read_reg("STATUS"), (0, self.model.OKAY))

        # Set-wins convention: clear first, then apply the rising edge.
        for bit in range(4):
            mask = 1 << bit
            m.reset()
            self.assertEqual(m.set_irq_sources(0), 0)
            self.assertEqual(m.write_reg("IRQ_STATUS", mask, 0x1), self.model.OKAY)
            self.assertEqual(m.set_irq_sources(mask), mask)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (mask, self.model.OKAY))

        # Reverse call order is clear-wins, which is why the convention matters.
        m.reset()
        self.assertEqual(m.set_irq_sources(0x1), 0x1)
        self.assertEqual(m.write_reg("IRQ_STATUS", 0x1, 0x1), self.model.OKAY)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))

        # Clear while source is already high: no new edge, clear sticks.
        m.reset()
        m.set_irq_sources(0x1)
        self.assertEqual(m.write_reg("IRQ_STATUS", 0x1, 0x1), self.model.OKAY)
        self.assertEqual(m.set_irq_sources(0x1), 0)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))
        m.set_irq_sources(0)
        self.assertEqual(m.set_irq_sources(0x1), 0x1)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0x1, self.model.OKAY))

    def test_15_model_reset_release_and_reset_restore(self):
        m = self.model.RegFileModel()
        for bit in range(4):
            m.reset()
            self.assertEqual(m.set_irq_sources(1 << bit), 1 << bit)
            self.assertEqual(m.read_reg("IRQ_STATUS"), (1 << bit, self.model.OKAY))
        m.reset()
        self.assertEqual(m.set_irq_sources(0), 0)
        self.assertEqual(m.set_irq_sources(0xF), 0xF)
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0xF, self.model.OKAY))
        m.reset()
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))
        self.assertEqual(m.irq_o(), 0)
        self.assertEqual(m.status(), 0)
        # Reset restores every documented value and clears the edge history.
        m.write_reg("SCRATCH", 0xFFFF_FFFF)
        m.write_reg("SCRATCH2", 0xFFFF_FFFF)
        m.write_reg("CTRL", 1, 0x1)
        m.write_reg("IRQ_ENABLE", 0xF, 0x1)
        m.set_irq_sources(0xF)
        m.reset()
        self.assertEqual(m.read_reg("SCRATCH"), (0, self.model.OKAY))
        self.assertEqual(m.read_reg("SCRATCH2"), (0, self.model.OKAY))
        self.assertEqual(m.read_reg("CTRL"), (0, self.model.OKAY))
        self.assertEqual(m.read_reg("IRQ_ENABLE"), (0, self.model.OKAY))
        self.assertEqual(m.read_reg("IRQ_STATUS"), (0, self.model.OKAY))
        self.assertEqual(m.irq_o(), 0)

    def test_16_model_error_isolation_and_no_read_side_effects(self):
        m = self.model.RegFileModel()
        m.set_irq_sources(0xF)
        m.write_reg("IRQ_ENABLE", 0xF, 0x1)
        m.write_reg("SCRATCH", 0xCAFE_BABE)
        m.write_reg("SCRATCH2", 0x1234_5678)
        m.write_reg("CTRL", 1, 0x1)
        m.write_reg("IRQ_STATUS", 0x1, 0x1)  # status 0xE, irq still 1

        def snap():
            return (
                m.scratch,
                m.scratch2,
                m.ctrl_enable,
                m.irq_status,
                m.irq_enable,
                m.prev_irq_src,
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

        # Reading every mapped register does not change any architectural state.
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

    # ------------------------------------------------------------------
    # Open questions / grilling / traceability records
    # ------------------------------------------------------------------
    def test_17_open_questions_and_grill(self):
        oq = OQ_PATH.read_text(encoding="utf-8")
        grill = GRILL_PATH.read_text(encoding="utf-8")
        self.assertIn("未决问题：0", oq)
        self.assertIn("无。", oq)
        self.assertIn("无。", grill)

        decisions = sorted(set(re.findall(r"\bD-\d{2}\b", oq)))
        self.assertEqual(decisions, [f"D-{i:02d}" for i in range(1, 21)])
        for line in oq.splitlines():
            if line.startswith("| `D-"):
                cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
                self.assertEqual(len(cells), 5, line)
                self.assertEqual(cells[4], "resolved", line)

        gqs = sorted(set(re.findall(r"GQ-S1-\d{2}", grill)))
        self.assertEqual(gqs, [f"GQ-S1-{i:02d}" for i in range(1, 19)])
        for line in grill.splitlines():
            if line.startswith("| GQ-S1-"):
                cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
                self.assertEqual(len(cells), 6, line)
                self.assertEqual(cells[4], "resolved", line)
                self.assertGreater(len(cells[1]), 20, line)
                self.assertGreater(len(cells[2]), 40, line)
                self.assertGreater(len(cells[3]), 10, line)
                self.assertTrue(
                    any(tag in cells[2] for tag in ("F-", "D-", "regmap", "spec")),
                    line,
                )

        # All F references in the decision records exist.
        req_ids = {f"F-{i:03d}" for i in range(1, 51)}
        for doc, text in (("open_questions", oq), ("grill", grill)):
            refs = set(re.findall(r"\bF-\d{3}\b", text))
            self.assertTrue(refs <= req_ids, f"{doc}: unknown requirements {refs - req_ids}")

        self.assertEqual(self.manifest["open_questions"], [])
        self.assertEqual(self.manifest["blockers"], [])

        # The grill record must mention the material decisions it claims to have made.
        for needle in (
            "set wins",
            "read-before-write",
            "DECERR",
            "SLVERR",
            "一个写事务 + 一个读事务",
            "复位释放",
            "CTRL.ENABLE",
        ):
            self.assertIn(needle, grill)

    # ------------------------------------------------------------------
    # Spec structure and stated performance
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

        self.assertIn("Spec version | 1", self.spec)
        self.assertIn("Ready for G1 review", self.spec)
        self.assertIn("1 个 `aclk` 周期", self.spec)
        self.assertIn("每 2 个 `aclk` 周期 1 次写", self.spec)
        self.assertIn("每 2 个 `aclk` 周期 1 次读", self.spec)
        self.assertIn("峰值每 `aclk` 周期 1 次事务", self.spec)
        self.assertIn("| 等待状态 | 0 |", self.spec)
        self.assertIn("固定 1 周期响应", self.spec)
        self.assertIn("复位恢复", self.spec)

        # Assumptions A1..A14 in spec and manifest.
        spec_a = re.findall(r"^\| (A\d+) \|", self.spec, flags=re.MULTILINE)
        self.assertEqual(spec_a, [f"A{i}" for i in range(1, 15)])
        man_a = [a.split(":", 1)[0] for a in self.manifest["assumptions"]]
        self.assertEqual(man_a, [f"A{i}" for i in range(1, 15)])
        for text in self.manifest["assumptions"]:
            self.assertGreater(len(text), 40, text)

        # Model API and cycle-accuracy limitations are declared.
        instance = self.model.RegFileModel()
        for api in (
            "reset",
            "read",
            "write",
            "set_irq_sources",
            "irq_o",
            "status",
            "read_reg",
            "write_reg",
        ):
            self.assertTrue(callable(getattr(instance, api, None)), api)
        self.assertIn("transaction-level", self.model.__doc__.lower())
        self.assertIn("cycle-approximate", self.model.__doc__.lower())
        self.assertIn("read-before-write", self.spec)
        self.assertIn("置位优先", self.spec)

    def test_20_report_self_hash(self):
        report_path = Path(__file__).resolve().parent / "G1-review.md"
        text = report_path.read_text(encoding="utf-8")
        marker = "\n\n**Final report SHA-256**"
        self.assertIn(marker, text)
        prefix, tail = text.split(marker, 1)
        match = re.search(r"`([0-9a-f]{64})`", tail)
        self.assertIsNotNone(match)
        stated = match.group(1)
        # The hash covers the report bytes before the final hash line; the
        # reviewed file ended with one trailing newline after the last sentence.
        self.assertEqual(
            hashlib.sha256((prefix + "\n").encode("utf-8")).hexdigest(), stated
        )

    def test_19_manifest_evidence_and_metadata(self):
        evidence = {item["path"]: item for item in self.manifest["evidence"]}
        self.assertEqual(set(evidence), {"grill.md", "evidence/model_selftest.log"})
        self.assertIn("18", evidence["grill.md"]["note"])
        self.assertIn("resolved", evidence["grill.md"]["note"].lower())
        self.assertIn("PASS", evidence["evidence/model_selftest.log"]["note"])
        self.assertIn("exit", evidence["evidence/model_selftest.log"]["note"])

        # S0 approved; S1 is the only ready stage.
        gates = load_yaml(GATES_PATH)
        self.assertEqual(gates["gates"]["G1"]["status"], "pending")
        self.assertIsNone(gates["gates"]["G1"]["review_report"])

        # Context files exist.
        for item in self.manifest["context"]:
            self.assertTrue((S1_DIR / item["path"]).exists(), item["path"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
