"""Build the SPI_MASTER_VLG delivery view and verify byte identity.

Copies the signed-off S5 RTL and S6 TB tree into deliver/SPI_MASTER_VLG/,
preserving the relative layout the unmodified harness Makefile expects. Every
copy is verified by SHA-256 against the source; SHA256SUMS covers every
delivered file except itself.

Only writes under deliver/SPI_MASTER_VLG/ and S8_signoff/evidence/. Source
stages are opened read-only.

Run from the repository root:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence \
    -p 'build_delivery_test.py' -v
"""

from __future__ import annotations

import hashlib
import shutil
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
TASK = ROOT / "flow" / "tasks" / "SPI_MASTER_VLG"
DELIVER = ROOT / "deliver" / "SPI_MASTER_VLG"
EVID = TASK / "S8_signoff" / "evidence"

RTL_FILES = [
    "spi_master_top.v",
    "spi_apb_regs.v",
    "spi_fifo.v",
    "spi_engine.v",
    "spi_reset_sync.v",
]
TB_FILES = [
    "__init__.py",
    "apb_driver.py",
    "coverage_model.py",
    "scoreboard.py",
    "spi_monitor.py",
    "spi_slave.py",
    "tb_env.py",
    "test_spi_coverage.py",
    "test_spi_smoke.py",
    "test_spi_full.py",
]
SIM_FILES = ["Makefile", "seeds_smoke.txt", "seeds_full.txt", "summarize.py"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def copy_verified(src: Path, dst: Path) -> tuple[str, str]:
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    src_hash, dst_hash = sha256(src), sha256(dst)
    if src_hash != dst_hash:
        raise AssertionError(f"copy mismatch: {src} -> {dst}")
    return src_hash, dst_hash


class Delivery(unittest.TestCase):
    def test_build_and_verify(self) -> None:
        copies: list[tuple[Path, Path]] = []
        for name in RTL_FILES:
            copies.append((TASK / "S5_rtl" / "rtl" / "core" / name, DELIVER / "rtl" / name))
            copies.append(
                (
                    TASK / "S5_rtl" / "rtl" / "core" / name,
                    DELIVER / "S5_rtl" / "rtl" / "core" / name,
                )
            )
        for name in TB_FILES:
            copies.append((TASK / "S6_tb" / "tb" / name, DELIVER / "tb" / name))
            copies.append((TASK / "S6_tb" / "tb" / name, DELIVER / "S6_tb" / "tb" / name))
        for name in SIM_FILES:
            copies.append((TASK / "S6_tb" / "sim" / name, DELIVER / "tb" / name))
            copies.append((TASK / "S6_tb" / "sim" / name, DELIVER / "S6_tb" / "sim" / name))
        copies.append((TASK / "S1_spec" / "model.py", DELIVER / "S1_spec" / "model.py"))
        copies.append((TASK / "S1_spec" / "regmap.yaml", DELIVER / "regmap.yaml"))

        print(f"\n== copying {len(copies)} files into {DELIVER.relative_to(ROOT)} ==")
        for src, dst in copies:
            src_hash, _ = copy_verified(src, dst)
            print(f"OK {src.relative_to(ROOT)} -> {dst.relative_to(ROOT)} {src_hash}")

        # Python imports from a delivery smoke run can leave __pycache__ behind.
        # Remove it so the delivery view contains sources only.
        for cache in DELIVER.rglob("__pycache__"):
            if cache.is_dir():
                shutil.rmtree(cache)
                print(f"removed {cache.relative_to(ROOT)}")

        # SHA256SUMS over every delivered file except SHA256SUMS itself.
        files = sorted(
            path for path in DELIVER.rglob("*") if path.is_file() and path.name != "SHA256SUMS"
        )
        lines = [f"{sha256(path)}  {path.relative_to(DELIVER).as_posix()}" for path in files]
        (DELIVER / "SHA256SUMS").write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nSHA256SUMS: {len(lines)} entries")

        # Re-verify SHA256SUMS exactly as a consumer would.
        parsed = {}
        for line in (DELIVER / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            digest, rel = line.split("  ", 1)
            parsed[rel] = digest
        problems = []
        for rel, expected in parsed.items():
            target = DELIVER / rel
            if not target.is_file():
                problems.append(f"missing {rel}")
            elif sha256(target) != expected:
                problems.append(f"hash mismatch {rel}")
        expected_files = {path.relative_to(DELIVER).as_posix(): sha256(path) for path in files}
        if parsed != expected_files:
            problems.append("SHA256SUMS does not cover the delivered file set exactly")

        # Durable record of which sources the S8 re-runs compiled.
        profile_src = TASK / "S6_tb" / "sim" / "sim_build_vlg" / "Vtop__verFiles.dat"
        profile_cov = TASK / "S6_tb" / "sim" / "sim_build_cov_vlg" / "Vtop__verFiles.dat"
        for src, name in (
            (profile_src, "profile_vlg_sources_s8.txt"),
            (profile_cov, "profile_vlg_sources_s8_coverage.txt"),
        ):
            if src.is_file():
                first = src.read_text(encoding="utf-8").splitlines()[1]
                (EVID / name).write_text(
                    f"# source: {src.relative_to(ROOT)}\n# S8 re-run Verilator command line\n{first}\n",
                    encoding="utf-8",
                )
                print(f"wrote {name}")

        print("\n== delivery problems ==")
        if problems:
            for problem in problems:
                print(problem)
        else:
            print("none")
        self.assertEqual(problems, [], "delivery verification found problems")


if __name__ == "__main__":
    unittest.main(verbosity=2)
