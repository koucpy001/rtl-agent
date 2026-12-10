"""S8 independent hash audit for SPI_MASTER_VLG.

Recomputes every hashed output declared by the S0-S7 manifests, plus the VLG
G1/G2/G3 gate manifest/review hashes and the SPI_MASTER ACCEPT record the task
depends on. Read-only: it never writes or repairs a stage artifact.

Run from the repository root:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence \
    -p 'audit_hashes_test.py' -v
"""

from __future__ import annotations

import hashlib
import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[5]
TASK = ROOT / "flow" / "tasks" / "SPI_MASTER_VLG"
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
GATE_STAGE = {"G1": "S1_spec", "G2": "S3_microarch", "G3": "S4_vplan"}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


class HashAudit(unittest.TestCase):
    def test_outputs_and_gates(self) -> None:
        total = passed = failed = missing = no_hash = dirs = 0
        problems: list[str] = []

        print("\n== S0-S7 output hash audit ==")
        print(f"{'stage':<14} {'checked':>7} {'pass':>5} {'fail':>5} {'missing':>7} {'dir':>4} {'no-hash':>7}")
        for stage in STAGES:
            manifest = TASK / stage / "manifest.yaml"
            data = yaml.safe_load(manifest.read_text(encoding="utf-8"))
            s_checked = s_pass = s_fail = s_missing = s_dir = s_nohash = 0
            for item in data.get("outputs") or []:
                if isinstance(item, str):
                    rel, expected = item, None
                elif isinstance(item, dict):
                    rel, expected = item.get("path"), item.get("sha256")
                else:
                    continue
                if not isinstance(rel, str):
                    continue
                s_checked += 1
                target = (TASK / stage / rel)
                if not target.exists():
                    s_missing += 1
                    problems.append(f"MISSING {stage}/{rel}")
                elif target.is_dir():
                    s_dir += 1
                elif not expected:
                    s_nohash += 1
                    problems.append(f"NO-HASH {stage}/{rel}")
                elif sha256(target) == expected:
                    s_pass += 1
                else:
                    s_fail += 1
                    problems.append(
                        f"HASH-MISMATCH {stage}/{rel} expected={expected} actual={sha256(target)}"
                    )
            print(
                f"{stage:<14} {s_checked:>7} {s_pass:>5} {s_fail:>5} {s_missing:>7} "
                f"{s_dir:>4} {s_nohash:>7}"
            )
            total += s_checked
            passed += s_pass
            failed += s_fail
            missing += s_missing
            no_hash += s_nohash
            dirs += s_dir

        print(
            f"{'TOTAL':<14} {total:>7} {passed:>5} {failed:>5} {missing:>7} "
            f"{dirs:>4} {no_hash:>7}"
        )

        print("\n== VLG gate hash audit ==")
        gates = yaml.safe_load((TASK / "gates.yaml").read_text(encoding="utf-8"))["gates"]
        for gate in ("G1", "G2", "G3"):
            record = gates[gate]
            stage = GATE_STAGE[gate]
            actual = sha256(TASK / stage / "manifest.yaml")
            recorded = record.get("manifest_sha256")
            ok = actual == recorded
            print(f"{gate} manifest_sha256 recorded={recorded} actual={actual} -> {'MATCH' if ok else 'MISMATCH'}")
            if not ok:
                problems.append(f"{gate} manifest_sha256 mismatch")
            review_rel = record.get("review_report")
            review_exp = record.get("review_sha256")
            if review_rel and review_exp:
                review_path = ROOT / review_rel
                if not review_path.exists():
                    problems.append(f"{gate} review report missing: {review_rel}")
                    print(f"{gate} review_sha256 MISSING {review_rel}")
                else:
                    review_actual = sha256(review_path)
                    ok = review_actual == review_exp
                    print(f"{gate} review_sha256 recorded={review_exp} actual={review_actual} -> {'MATCH' if ok else 'MISMATCH'}")
                    if not ok:
                        problems.append(f"{gate} review_sha256 mismatch")
            print(f"{gate} status={record.get('status')} approved_by={record.get('approved_by')} approved_at={record.get('approved_at')}")

        print("\n== SPI_MASTER dependency (ACCEPT) ==")
        master = ROOT / "flow" / "tasks" / "SPI_MASTER"
        master_gates = yaml.safe_load((master / "gates.yaml").read_text(encoding="utf-8"))["gates"]
        accept = master_gates["ACCEPT"]
        accept_manifest = sha256(master / "S8_signoff" / "manifest.yaml")
        accept_review = ROOT / accept["review_report"]
        print(f"ACCEPT status={accept.get('status')} approved_by={accept.get('approved_by')} approved_at={accept.get('approved_at')}")
        print(f"ACCEPT manifest_sha256 recorded={accept.get('manifest_sha256')} actual={accept_manifest} -> {'MATCH' if accept_manifest == accept.get('manifest_sha256') else 'MISMATCH'}")
        print(f"ACCEPT review_sha256 recorded={accept.get('review_sha256')} actual={sha256(accept_review)} -> {'MATCH' if sha256(accept_review) == accept.get('review_sha256') else 'MISMATCH'}")
        if accept.get("status") != "approved":
            problems.append("SPI_MASTER ACCEPT is not approved")
        if accept_manifest != accept.get("manifest_sha256"):
            problems.append("SPI_MASTER ACCEPT manifest_sha256 mismatch")
        if not accept_review.exists() or sha256(accept_review) != accept.get("review_sha256"):
            problems.append("SPI_MASTER ACCEPT review_sha256 mismatch")

        print("\n== task.yaml ==")
        print("task.yaml sha256:", sha256(TASK / "task.yaml"))
        print("gates.yaml sha256:", sha256(TASK / "gates.yaml"))

        print("\n== problems ==")
        if problems:
            for problem in problems:
                print(problem)
        else:
            print("none")
        self.assertEqual(problems, [], "hash audit found problems")


if __name__ == "__main__":
    unittest.main(verbosity=2)
