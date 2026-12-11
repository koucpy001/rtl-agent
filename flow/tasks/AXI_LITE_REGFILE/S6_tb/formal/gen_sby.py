#!/usr/bin/env python3
"""Generate one SymbiYosys config per formal property.

Modes and depths are taken verbatim from S4_vplan/formal.yaml.  The 120 s
per-proof timeout is enforced by run_formal.py (this sby version has no timeout
option in the config).
"""

from __future__ import annotations

import argparse
from pathlib import Path

# id: (mode, depth)
CONFIGS = {
    "FP-001": ("prove", 12),
    "FP-002": ("prove", 6),
    "FP-003": ("prove", 6),
    "FP-004": ("prove", 12),
    "FP-005": ("prove", 12),
    "FP-006": ("prove", 12),
    "FP-007": ("prove", 12),
    "FP-008": ("prove", 12),
    "FP-009": ("prove", 16),
    "FP-010": ("prove", 8),
    "FP-011": ("prove", 8),
    "FP-012": ("prove", 8),
    "FP-013": ("prove", 6),
    "FP-014": ("prove", 12),
    "FP-015": ("prove", 10),
    "FP-016": ("bmc", 12),
    "FP-017": ("bmc", 12),
    "FP-018": ("prove", 12),
    "FP-019": ("prove", 12),
    "FP-020": ("prove", 16),
    "FP-021": ("prove", 12),
    "FP-022": ("prove", 8),
    "FP-023": ("prove", 8),
    "FP-024": ("prove", 8),
    "FP-025": ("prove", 8),
    "FP-026": ("prove", 8),
    "FP-027": ("prove", 6),
    "FP-028": ("prove", 12),
    "FP-029": ("bmc", 12),
    "FP-030": ("prove", 8),
}

FILES = [
    "../../S5_rtl/rtl/core/sync2_ff.sv",
    "../../S5_rtl/rtl/core/reset_sync.sv",
    "../../S5_rtl/rtl/core/axi_lite_slave.sv",
    "../../S5_rtl/rtl/core/reg_block.sv",
    "../../S5_rtl/rtl/core/axi_lite_regfile.sv",
    "gen_top.ys",
    "formal_axi_lite_regfile_top.sv",
    "axi_lite_regfile_props.sv",
    "axi_lite_regfile_cover.sv",
]


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    for fp, (mode, depth) in CONFIGS.items():
        top = fp.replace("-", "_").lower()
        engine = "smtbmc"
        text = "\n".join(
            [
                "[options]",
                f"mode {mode}",
                f"depth {depth}",
                "",
                "[engines]",
                engine,
                "",
                "[script]",
                "script gen_top.ys",
                "design -reset",
                "read_json formal_dut.json",
                "read -formal -sv formal_axi_lite_regfile_top.sv "
                "axi_lite_regfile_props.sv axi_lite_regfile_cover.sv",
                f"prep -top {top}",
                "",
                "[files]",
                *FILES,
                "",
            ]
        )
        (args.out / f"{fp}.sby").write_text(text, encoding="utf-8")
    print(f"wrote {len(CONFIGS)} sby configs to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
