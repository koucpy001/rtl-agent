"""S8 independent hash audit for SPI_MASTER S0..S7 manifests.

Run with:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER/S8_signoff/evidence \
      -p 'audit_hashes_test.py' -v

The test recomputes SHA-256 for every file output declared in every S0..S7
manifest, checks gate manifest/review hashes, and asserts that nothing drifted.
It only reads other stages; it never writes outside S8_signoff/evidence.
"""

from __future__ import annotations

import hashlib
import sys
import unittest
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[5]
TASK = ROOT / "flow" / "tasks" / "SPI_MASTER"
STAGES = [
    "S0_intake",
    "S1_spec",
    "S2_arch",
    "S3_microarch",
    "S4_vplan",
    "S5_rtl",
    "S6_tb",
    "S7_debug",
]


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path: Path):
    return yaml.safe_load(path.read_text(encoding="utf-8"))


class HashAudit(unittest.TestCase):
    def test_manifest_output_hashes(self) -> None:
        grand_checked = grand_pass = grand_fail = grand_missing = grand_nohash = 0
        failures: list[str] = []
        print("\n=== S0..S7 manifest output hash audit ===")
        for stage in STAGES:
            stage_dir = TASK / stage
            manifest = load(stage_dir / "manifest.yaml")
            checked = passed = failed = missing = nohash = 0
            for item in manifest.get("outputs", []):
                if isinstance(item, str):
                    rel, expected = item, None
                elif isinstance(item, dict):
                    rel, expected = item.get("path"), item.get("sha256")
                else:
                    continue
                if expected is None:
                    nohash += 1
                    continue
                target = stage_dir / rel
                checked += 1
                if not target.is_file():
                    missing += 1
                    failures.append(f"{stage}: missing output {rel}")
                    continue
                actual = sha256_file(target)
                if actual == expected:
                    passed += 1
                else:
                    failed += 1
                    failures.append(
                        f"{stage}: HASH MISMATCH {rel}: "
                        f"manifest={expected} actual={actual}"
                    )
            print(
                f"{stage:<14} checked={checked:<3} pass={passed:<3} "
                f"fail={failed:<3} missing={missing:<3} no_sha_entries={nohash}"
            )
            grand_checked += checked
            grand_pass += passed
            grand_fail += failed
            grand_missing += missing
            grand_nohash += nohash

        print(
            f"{'TOTAL':<14} checked={grand_checked:<3} pass={grand_pass:<3} "
            f"fail={grand_fail:<3} missing={grand_missing:<3} "
            f"no_sha_entries={grand_nohash}"
        )
        if failures:
            print("\nFailures:")
            for text in failures:
                print("  - " + text)
        self.assertEqual([], failures, "manifest output hash audit failed")

    def test_gate_hashes(self) -> None:
        gates = load(TASK / "gates.yaml")["gates"]
        print("\n=== Gate record hash audit ===")
        failures: list[str] = []
        for gate, stage in (("G1", "S1_spec"), ("G2", "S3_microarch"), ("G3", "S4_vplan")):
            entry = gates.get(gate, {})
            recorded = entry.get("manifest_sha256")
            actual = sha256_file(TASK / stage / "manifest.yaml")
            ok = recorded == actual
            print(
                f"{gate}: status={entry.get('status')} "
                f"manifest_sha256={recorded} actual={actual} "
                f"{'MATCH' if ok else 'MISMATCH'}"
            )
            if not ok:
                failures.append(f"{gate} manifest hash mismatch")

        review_rel = gates.get("G3", {}).get("review_report")
        review_sha = gates.get("G3", {}).get("review_sha256")
        if review_rel:
            review_path = ROOT / review_rel
            actual = sha256_file(review_path) if review_path.is_file() else "<missing>"
            ok = actual == review_sha
            print(
                f"G3 review: path={review_rel} "
                f"recorded={review_sha} actual={actual} "
                f"{'MATCH' if ok else 'MISMATCH'}"
            )
            if not ok:
                failures.append("G3 review report hash mismatch")
        else:
            failures.append("G3 review report not recorded")

        accept = gates.get("ACCEPT", {})
        print(
            f"ACCEPT: status={accept.get('status')} "
            f"approved_by={accept.get('approved_by')} "
            f"approved_at={accept.get('approved_at')}"
        )
        self.assertEqual("pending", accept.get("status"), "ACCEPT must remain pending")
        self.assertEqual([], failures, "gate hash audit failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
