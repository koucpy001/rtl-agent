#!/usr/bin/env python3
"""Print sha256 hashes for the S1 inputs and outputs."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]  # S1_spec
TASK_ROOT = ROOT.parent

FILES = [
    TASK_ROOT / "task.yaml",
    TASK_ROOT / "S0_intake" / "manifest.yaml",
    ROOT / "spec.md",
    ROOT / "regmap.yaml",
    ROOT / "model.py",
    ROOT / "open_questions.md",
    ROOT / "evidence" / "model_selftest.log",
    ROOT / "evidence" / "regmap_check.log",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


for path in FILES:
    print(f"{path.relative_to(TASK_ROOT)}  {sha256(path)}")
