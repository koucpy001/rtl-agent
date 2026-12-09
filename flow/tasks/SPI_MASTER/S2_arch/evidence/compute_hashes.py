#!/usr/bin/env python3
"""Print sha256 hashes for the S2 inputs and outputs.

Run from the repository root:
    python flow/tasks/SPI_MASTER/S2_arch/evidence/compute_hashes.py

The manifest uses these hashes to pin the S2 contract.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

TASK = Path(__file__).resolve().parents[2]  # flow/tasks/SPI_MASTER
STAGE = TASK / "S2_arch"

FILES = [
    TASK / "task.yaml",
    TASK / "gates.yaml",
    TASK / "S0_intake" / "manifest.yaml",
    TASK / "S1_spec" / "spec.md",
    TASK / "S1_spec" / "regmap.yaml",
    TASK / "S1_spec" / "model.py",
    TASK / "S1_spec" / "open_questions.md",
    TASK / "S1_spec" / "manifest.yaml",
    STAGE / "architecture.md",
    STAGE / "decision.md",
    STAGE / "perf_model.py",
    STAGE / "evidence" / "perf_model.log",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


for path in FILES:
    print(f"{path.relative_to(TASK)}  {sha256(path)}")
