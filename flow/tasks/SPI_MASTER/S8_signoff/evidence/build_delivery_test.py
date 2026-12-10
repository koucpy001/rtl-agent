"""Build the self-contained deliver/SPI_MASTER view byte-for-byte.

Run with:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
      -p 'build_delivery_test.py' -v

The test copies only manifest-approved S1/S5/S6 files, verifies every copied
file against the owning manifest SHA-256, and writes SHA256SUMS. It never edits
a source file.
"""

from __future__ import annotations

import hashlib
import shutil
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[5]
TASK = ROOT / "flow" / "tasks" / "SPI_MASTER"
DELIVER = ROOT / "deliver" / "SPI_MASTER"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def manifest_outputs(stage: str) -> dict[str, str]:
    data = load(TASK / stage / "manifest.yaml")
    result: dict[str, str] = {}
    for item in data.get("outputs", []):
        if isinstance(item, dict) and item.get("sha256"):
            result[item["path"]] = item["sha256"]
    return result


class BuildDelivery(unittest.TestCase):
    def test_build(self) -> None:
        s1 = manifest_outputs("S1_spec")
        s5 = manifest_outputs("S5_rtl")
        s6 = manifest_outputs("S6_tb")

        plan: list[tuple[Path, str, str]] = []
        # (source, destination relative to DELIVER, manifest key)
        for name in (
            "spi_master_top.sv",
            "spi_apb_regs.sv",
            "spi_fifo.sv",
            "spi_engine.sv",
            "spi_reset_sync.sv",
        ):
            src = TASK / "S5_rtl" / "rtl" / "core" / name
            key = f"rtl/core/{name}"
            plan.append((src, f"rtl/{name}", key))
            plan.append((src, f"S5_rtl/rtl/core/{name}", key))

        plan.append((TASK / "S1_spec" / "model.py", "S1_spec/model.py", "model.py"))
        plan.append((TASK / "S1_spec" / "regmap.yaml", "regmap.yaml", "regmap.yaml"))

        tb_files = sorted((TASK / "S6_tb" / "tb").glob("*.py"))
        for src in tb_files:
            rel = f"tb/{src.name}"
            plan.append((src, rel, rel))
            plan.append((src, f"S6_tb/{rel}", rel))

        for name in ("Makefile", "seeds_smoke.txt", "seeds_full.txt", "summarize.py"):
            src = TASK / "S6_tb" / "sim" / name
            rel = f"sim/{name}"
            plan.append((src, f"tb/{name}", rel))
            plan.append((src, f"S6_tb/{rel}", rel))

        expected: dict[str, str] = {}
        expected.update(s1)
        expected.update(s5)
        expected.update(s6)

        print("\n=== deliver/SPI_MASTER copy + manifest hash verification ===")
        failures: list[str] = []
        copied: list[Path] = []
        for src, dest_rel, key in plan:
            if not src.is_file():
                failures.append(f"missing source: {src}")
                continue
            dest = DELIVER / dest_rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dest)  # byte-for-byte copy
            want = expected.get(key)
            got = sha256_file(dest)
            ok = want == got
            print(f"{'PASS' if ok else 'FAIL'} {dest_rel:<42} {got}")
            if not ok:
                failures.append(f"{dest_rel}: manifest={want} copied={got}")
            copied.append(dest)

        # README.md is authored by S8 and has no source-manifest hash.
        readme = DELIVER / "README.md"
        if not readme.is_file():
            failures.append("missing deliver/SPI_MASTER/README.md")
        else:
            copied.append(readme)

        # SHA256SUMS covers every delivered file except itself.
        sums = DELIVER / "SHA256SUMS"
        entries: list[str] = []
        for path in sorted(DELIVER.rglob("*")):
            if not path.is_file() or path == sums:
                continue
            entries.append(f"{sha256_file(path)}  {path.relative_to(DELIVER).as_posix()}")
        sums.write_text("\n".join(entries) + "\n", encoding="utf-8")
        copied.append(sums)

        print(f"copied_files={len(copied)} sums_entries={len(entries)}")
        print(f"delivery_root={DELIVER}")
        self.assertEqual([], failures, "delivery copy/hash verification failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
