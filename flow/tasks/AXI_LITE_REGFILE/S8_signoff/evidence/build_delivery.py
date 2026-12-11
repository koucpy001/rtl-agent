#!/usr/bin/env python3
"""Build the self-contained delivery view for AXI_LITE_REGFILE.

Copies approved S1/S5/S6 artifacts byte-for-byte (no edits), verifies every
source/destination SHA-256, and writes SHA256SUMS over all delivered files.
The path-preserving S5_rtl/S6_tb/S1_spec tree keeps the frozen S6 Makefile
runnable; rtl/, tb/, sim/, formal/ are flat convenience copies.
"""

from __future__ import annotations

import hashlib
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
TASK = HERE.parent.parent
ROOT = TASK.parents[2]
DELIVER = ROOT / "deliver" / "AXI_LITE_REGFILE"
RTL = TASK / "S5_rtl" / "rtl" / "core"
TB = TASK / "S6_tb" / "tb"
SIM = TASK / "S6_tb" / "sim"
FORMAL = TASK / "S6_tb" / "formal"

RTL_FILES = ["sync2_ff.sv", "reset_sync.sv", "axi_lite_slave.sv",
             "reg_block.sv", "axi_lite_regfile.sv"]
TB_FILES = ["axi_lite_driver.py", "scoreboard.py", "coverage_model.py",
            "tb_env.py", "test_axi_lite_regfile.py", "test_axi_lite_random.py",
            "axi_lite_regfile_checker.sv"]
SIM_FILES = ["Makefile", "seeds_smoke.txt", "seeds_full.txt", "summarize.py",
             "summarize_full.py", "merge_coverage.py", "coverage_report.py"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_file(src: Path, dst: Path) -> None:
    if not src.is_file():
        raise FileNotFoundError(src)
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dst)
    if sha256(src) != sha256(dst):
        raise RuntimeError(f"copy hash mismatch: {src} -> {dst}")


def formal_files() -> list[Path]:
    files = []
    for path in sorted(FORMAL.glob("*")):
        if path.is_file() and path.suffix != ".log":
            files.append(path)
    return files


def main() -> int:
    DELIVER.mkdir(parents=True, exist_ok=True)
    pairs: list[tuple[Path, Path]] = []

    for name in RTL_FILES:
        pairs.append((RTL / name, DELIVER / "rtl" / name))
        pairs.append((RTL / name, DELIVER / "S5_rtl" / "rtl" / "core" / name))
    for name in TB_FILES:
        pairs.append((TB / name, DELIVER / "tb" / name))
        pairs.append((TB / name, DELIVER / "S6_tb" / "tb" / name))
    for name in SIM_FILES:
        pairs.append((SIM / name, DELIVER / "sim" / name))
        pairs.append((SIM / name, DELIVER / "S6_tb" / "sim" / name))
    pairs.append((TASK / "S6_tb" / "run_harness.py", DELIVER / "S6_tb" / "run_harness.py"))
    for path in formal_files():
        pairs.append((path, DELIVER / "formal" / path.name))
        pairs.append((path, DELIVER / "S6_tb" / "formal" / path.name))
    pairs.append((TASK / "S1_spec" / "model.py", DELIVER / "S1_spec" / "model.py"))
    pairs.append((TASK / "S1_spec" / "regmap.yaml", DELIVER / "regmap.yaml"))

    for src, dst in pairs:
        copy_file(src, dst)

    sums = []
    for path in sorted(DELIVER.rglob("*")):
        if path.is_file() and path.name != "SHA256SUMS":
            rel = path.relative_to(DELIVER).as_posix()
            sums.append(f"{sha256(path)}  {rel}")
    (DELIVER / "SHA256SUMS").write_text("\n".join(sums) + "\n", encoding="utf-8")
    print(f"copied {len(pairs)} files ({len({str(dst) for _, dst in pairs})} unique destinations)")
    print(f"wrote {DELIVER / 'SHA256SUMS'} with {len(sums)} entries")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
