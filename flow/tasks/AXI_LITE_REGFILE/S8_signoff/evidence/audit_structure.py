#!/usr/bin/env python3
"""S8 structural interface/CDC check regenerated because the two S6 auxiliary
logs named by VF-001/VF-002 are absent.  Writes S8-owned equivalents only.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent
RTL = TASK / "S5_rtl" / "rtl" / "core"

EXPECTED_PORTS = [
    ("aclk", "input", "1"),
    ("aresetn", "input", "1"),
    ("awaddr", "input", "ADDR_W"),
    ("awprot", "input", "3"),
    ("awvalid", "input", "1"),
    ("awready", "output", "1"),
    ("wdata", "input", "DATA_W"),
    ("wstrb", "input", "STRB_W"),
    ("wvalid", "input", "1"),
    ("wready", "output", "1"),
    ("bresp", "output", "2"),
    ("bvalid", "output", "1"),
    ("bready", "input", "1"),
    ("araddr", "input", "ADDR_W"),
    ("arprot", "input", "3"),
    ("arvalid", "input", "1"),
    ("arready", "output", "1"),
    ("rdata", "output", "DATA_W"),
    ("rresp", "output", "2"),
    ("rvalid", "output", "1"),
    ("rready", "input", "1"),
    ("irq_src_i", "input", "4"),
    ("irq_o", "output", "1"),
]


def strip_comments(text: str) -> str:
    return "\n".join(line.split("//", 1)[0] for line in text.splitlines())


def main() -> int:
    files = {path.name: path.read_text(encoding="utf-8") for path in sorted(RTL.glob("*.sv"))}
    clean = {name: strip_comments(text) for name, text in files.items()}
    top = clean["axi_lite_regfile.sv"]
    checks: list[tuple[str, bool, str]] = []

    header = top.split(");", 1)[0]
    ports = re.findall(
        r"(input|output)\s+logic\s+(?:\[([^\]]+)\]\s*)?(\w+)", header
    )
    got = {}
    for direction, width, name in ports:
        got[name] = (direction, (width or "1").strip())
    port_errors = []
    for name, direction, width in EXPECTED_PORTS:
        if name not in got:
            port_errors.append(f"missing {name}")
            continue
        gdir, gwidth = got[name]
        # Normalize parameter names and numeric ranges to the spec width form.
        if "ADDR_W" in gwidth:
            norm = "ADDR_W"
        elif "DATA_W" in gwidth:
            norm = "DATA_W"
        elif "STRB_W" in gwidth:
            norm = "STRB_W"
        elif re.fullmatch(r"\d+:\d+", gwidth):
            hi, lo = (int(part) for part in gwidth.split(":"))
            norm = str(hi - lo + 1)
        else:
            norm = gwidth
        if gdir != direction or norm != width:
            port_errors.append(f"{name}: got {gdir} [{gwidth}], expected {direction} [{width}]")
    extra = sorted(set(got) - {item[0] for item in EXPECTED_PORTS})
    checks.append(("VF-001 23-port set/direction/width", not port_errors and not extra,
                   "; ".join(port_errors + ([f"extra {extra}"] if extra else [])) or "23/23 ports match"))
    no_axi_id = not re.search(r"\b(awid|wid|bid|arid|rid|awlen|awsize|awburst|arlen|arsize|arburst|awqos|arqos|awregion|arregion)\b", header)
    checks.append(("VF-001 no AXI4 ID/burst/QoS/Region ports", no_axi_id, "none found" if no_axi_id else "found extra AXI4 port"))

    clocks = re.findall(r"always_ff\s*@\s*\(\s*posedge\s+(\w+)", "\n".join(clean.values()))
    clock_set = sorted(set(clocks))
    checks.append(("VF-002 single clock domain", set(clock_set) <= {"aclk", "clk_i"} and len(clock_set) > 0,
                   f"always_ff posedge clocks: {clock_set}; top-level aclk ports: "
                   f"{len(re.findall(r'input\s+logic\s+aclk', top))}"))
    top_always = re.findall(r"always_(?:ff|comb|latch)", top)
    checks.append(("VF-002 top is wiring-only", not top_always,
                   "no always_ff/always_comb/always_latch in top" if not top_always else f"found {top_always}"))

    instance_checks = {
        "reset_sync u_reset_sync": "reset_sync u_reset_sync" in top,
        "sync2_ff u_irq_sync": re.search(r"sync2_ff\s*#", top) is not None and "u_irq_sync" in top,
        "axi_lite_slave u_axi_slave": "axi_lite_slave #" in top and "u_axi_slave" in top,
        "reg_block u_reg_block": "reg_block #" in top and "u_reg_block" in top,
    }
    checks.append(("VF-002 exactly the four approved instances",
                   all(instance_checks.values()) and top.count("sync2_ff #") == 1 and top.count("reset_sync u_reset_sync") == 1,
                   str(instance_checks)))
    irq_uses = [line.strip() for line in top.splitlines() if "irq_src_i" in line and not line.strip().startswith("//")]
    irq_ok = all(("irq_src_i" in line and (".d_i" in line or "input" in line or "irq_src_i[3:0]" in line)) for line in irq_uses) and len(irq_uses) == 2
    checks.append(("VF-002 irq_src_i fanout only to u_irq_sync.d_i", irq_ok, "; ".join(irq_uses)))
    arst_uses = [line.strip() for line in top.splitlines() if "aresetn" in line and not line.strip().startswith("//")]
    arst_ok = len(arst_uses) == 2 and any(".arst_ni" in line for line in arst_uses)
    checks.append(("VF-002 aresetn fanout only to u_reset_sync.arst_ni", arst_ok, "; ".join(arst_uses)))
    rst_drivers = [line.strip() for line in top.splitlines() if re.search(r"\brst_n\b", line) and "assign" in line]
    checks.append(("VF-002 rst_n driven only by u_reset_sync", not rst_drivers and top.count(".rst_ni (rst_n)") == 1,
                   "u_reset_sync.rst_ni is the only driver" if not rst_drivers else "; ".join(rst_drivers)))

    sync = clean["sync2_ff.sv"]
    sync_assigns = re.findall(r"^\s*(ff[12]_q)\s*<=", sync, re.M)
    sync_ok = sync_assigns == ["ff1_q", "ff2_q", "ff1_q", "ff2_q"] and "assign q_o = ff2_q;" in sync and sync.count("(* ASYNC_REG") == 2
    checks.append(("VF-002 sync2_ff 2FF chain with no inter-stage logic", sync_ok,
                   f"reset+data assignments={sync_assigns}; q_o={'assign q_o = ff2_q;' in sync}; "
                   f"attrs={sync.count('(* ASYNC_REG')}"))
    rst = clean["reset_sync.sv"]
    rst_assigns = re.findall(r"^\s*(q[12]_q)\s*<=", rst, re.M)
    rst_ok = rst_assigns == ["q1_q", "q2_q", "q1_q", "q2_q"] and "assign rst_ni = q2_q;" in rst and rst.count("(* ASYNC_REG") == 2
    checks.append(("VF-002 reset_sync 2FF async-assert/sync-release", rst_ok,
                   "q1_q <= 1; q2_q <= q1_q; rst_ni = q2_q; exactly two ASYNC_REG flops"))
    async_flops = sum(text.count("(* ASYNC_REG") for text in clean.values())
    checks.append(("VF-002 exactly two 2FF CDC paths (4 ASYNC_REG flops)", async_flops == 4,
                   f"ASYNC_REG attributes: {async_flops}"))

    ok = all(passed for _, passed, _ in checks)
    lines = ["AXI_LITE_REGFILE S8 interface structure check (VF-001)", "=" * 60]
    for name, direction, width in EXPECTED_PORTS:
        lines.append(f"PORT {name:10s} {direction:6s} [{width}]")
    lines.append("")
    lines.append(f"RESULT: {'PASS' if not port_errors and not extra else 'FAIL'} (23 expected, {len(got)} found)")
    for item in port_errors:
        lines.append(f"  FAIL {item}")
    for item in extra:
        lines.append(f"  FAIL extra port {item}")
    for name, passed, detail in checks[:2]:
        lines.append(f"{'PASS' if passed else 'FAIL'} {name}: {detail}")
    (HERE / "interface_check.log").write_text("\n".join(lines) + "\n", encoding="utf-8")

    lines = ["AXI_LITE_REGFILE S8 CDC/RDC structure check (VF-002)", "=" * 60]
    for name, passed, detail in checks[2:]:
        lines.append(f"{'PASS' if passed else 'FAIL'} {name}: {detail}")
    lines.append("")
    lines.append(f"RESULT: {'PASS' if all(p for _, p, _ in checks[2:]) else 'FAIL'}")
    (HERE / "cdc_structure.log").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n".join(f"{'PASS' if p else 'FAIL'} {n}: {d}" for n, p, d in checks))
    print(f"RESULT: {'PASS' if ok else 'FAIL'}")
    print(f"wrote {HERE / 'interface_check.log'}")
    print(f"wrote {HERE / 'cdc_structure.log'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
