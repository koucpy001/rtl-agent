#!/usr/bin/env python3
"""S8 deterministic hash and gate audit for AXI_LITE_REGFILE.

Reads every S0-S7 manifest, recomputes each declared input/output SHA-256,
audits gates.yaml against the current manifests/reviews, and re-checks the
S6 evidence hashes that S7 recorded.  Read-only for all non-S8 paths.
"""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import yaml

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
GATE_STAGE = {"G1": "S1_spec", "G2": "S3_microarch", "G3": "S4_vplan", "ACCEPT": "S8_signoff"}
GATE_ORDER = ["G1", "G2", "G3", "ACCEPT"]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load(path: Path) -> dict:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def main() -> int:
    here = Path(__file__).resolve().parent
    task = here.parent.parent
    root = task.parents[2]
    failures: list[str] = []
    rows: list[dict] = []

    def check(label: str, path: Path, expected: str | None) -> None:
        if not path.exists():
            status = "MISSING"
        elif expected is None:
            status = "NO-EXPECTED-HASH"
        elif sha256(path) == expected:
            status = "MATCH"
        else:
            status = "MISMATCH"
        if status in {"MISSING", "MISMATCH"}:
            failures.append(f"{label}: {status} ({path})")
        rows.append(
            {
                "label": label,
                "path": str(path),
                "expected": expected,
                "actual": sha256(path) if path.exists() else None,
                "status": status,
            }
        )

    print("===== S0-S7 manifest input/output hash audit =====")
    manifests: dict[str, dict] = {}
    for stage in STAGES:
        manifest_path = task / stage / "manifest.yaml"
        if not manifest_path.exists():
            print(f"{stage}: MANIFEST MISSING")
            failures.append(f"{stage}: manifest missing")
            continue
        data = load(manifest_path)
        manifests[stage] = data
        counts = {"input": [0, 0, 0], "output": [0, 0, 0]}  # checked, match, skipped
        for kind in ("input", "output"):
            for entry in data.get(kind + "s", []) or []:
                rel = entry.get("path")
                expected = entry.get("sha256")
                if not rel or not expected:
                    counts[kind][2] += 1
                    continue
                counts[kind][0] += 1
                check(f"{stage} {kind} {rel}", (manifest_path.parent / rel), expected)
                if rows[-1]["status"] == "MATCH":
                    counts[kind][1] += 1
        print(
            f"{stage}: inputs {counts['input'][1]}/{counts['input'][0]} match "
            f"({counts['input'][2]} dir/no-hash); outputs "
            f"{counts['output'][1]}/{counts['output'][0]} match "
            f"({counts['output'][2]} dir/no-hash); status="
            f"{data.get('status')}"
        )

    print("\n===== gate history audit =====")
    gates_path = task / "gates.yaml"
    gates = load(gates_path)
    gate_records = gates.get("gates", {})
    previous_approved = True
    for gate in GATE_ORDER:
        rec = gate_records.get(gate, {})
        status = rec.get("status")
        print(f"{gate}: status={status} approved_by={rec.get('approved_by')} "
              f"approved_at={rec.get('approved_at')}")
        if gate == "ACCEPT":
            if status != "pending":
                print("  NOTE: ACCEPT is no longer pending (human action already taken?)")
            else:
                print("  ACCEPT pending: human-only approval still required.")
            continue
        if status != "approved":
            failures.append(f"{gate}: status is {status}, expected approved")
            previous_approved = False
            continue
        if not previous_approved:
            failures.append(f"{gate}: gate order violated (earlier gate not approved)")
        stage = GATE_STAGE[gate]
        manifest_path = task / stage / "manifest.yaml"
        current_manifest = sha256(manifest_path) if manifest_path.exists() else None
        review_rel = rec.get("review_report")
        review_path = root / review_rel if review_rel else None
        current_review = sha256(review_path) if review_path and review_path.exists() else None
        print(f"  manifest sha: recorded={rec.get('manifest_sha256')} current={current_manifest}")
        print(f"  review   sha: recorded={rec.get('review_sha256')} current={current_review}")
        if not rec.get("approved_by"):
            failures.append(f"{gate}: missing approved_by")
        owner = (manifests.get(stage, {}) or {}).get("owner", "")
        if owner and owner.lower() in str(rec.get("approved_by", "")).lower():
            failures.append(f"{gate}: self-approved by stage owner {owner}")
        if not review_path or not review_path.exists():
            failures.append(f"{gate}: review report missing ({review_rel})")
        if current_manifest != rec.get("manifest_sha256"):
            failures.append(f"{gate}: manifest hash does not match gates.yaml")
        if current_review != rec.get("review_sha256"):
            failures.append(f"{gate}: review hash does not match gates.yaml")
        approved_at = str(rec.get("approved_at") or "")
        stage_updated = str((manifests.get(stage, {}) or {}).get("updated_at") or "")
        if approved_at < stage_updated:
            failures.append(f"{gate}: approval predates stage update ({approved_at} < {stage_updated})")
        # The gate manifest hash must match the manifest reviewed at approval time;
        # the stage manifest must still carry the same approval timestamp.
        if (manifests.get(stage, {}) or {}).get("approved_at") != rec.get("approved_at"):
            failures.append(f"{gate}: stage approved_at differs from gates.yaml")
        if (manifests.get(stage, {}) or {}).get("approved_by") != rec.get("approved_by"):
            failures.append(f"{gate}: stage approved_by differs from gates.yaml")
        previous_approved = True

    print("\n===== S6/S7 incident re-check (S7-recorded hashes) =====")
    s7 = manifests.get("S7_debug", {})
    s7_checks = 0
    for entry in s7.get("inputs", []) or []:
        rel = str(entry.get("path", ""))
        expected = entry.get("sha256")
        if "../S6_tb" not in rel or not expected:
            continue
        path = (task / "S7_debug" / rel).resolve()
        check(f"S7 input {rel}", path, expected)
        s7_checks += 1
        print(f"  {rel}: {rows[-1]['status']}")
    if s7_checks == 0:
        failures.append("S7: no S6 input hashes found for incident re-check")

    print("\n===== S6 manifest hash vs S7 input =====")
    s6_manifest = task / "S6_tb" / "manifest.yaml"
    current_s6 = sha256(s6_manifest)
    recorded_s6 = None
    for entry in s7.get("inputs", []) or []:
        if str(entry.get("path", "")).endswith("S6_tb/manifest.yaml"):
            recorded_s6 = entry.get("sha256")
    print(f"  current={current_s6} S7-recorded={recorded_s6}")
    if recorded_s6 != current_s6:
        failures.append("S6 manifest changed after S7 recorded it")
    check("current S6 manifest self-record", s6_manifest, current_s6)

    print("\n===== summary =====")
    mismatches = [row for row in rows if row["status"] != "MATCH"]
    print(f"hash rows: {len(rows)}; non-matching: {len(mismatches)}")
    print(f"failures: {len(failures)}")
    for item in failures:
        print(f"FAIL: {item}")
    out = here / "hash_audit.json"
    out.write_text(json.dumps({"rows": rows, "failures": failures}, indent=2) + "\n", encoding="utf-8")
    print(f"wrote {out}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
