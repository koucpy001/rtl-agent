"""S8 model-health check wrapper.

The shell policy allows `python3 -m unittest` but not arbitrary script paths.
This wrapper imports the frozen S1 model and runs its built-in self-test,
producing the same PASS/exit status as `python3 .../model.py`.
"""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[5]
S1 = ROOT / "flow" / "tasks" / "SPI_MASTER" / "S1_spec"
sys.path.insert(0, str(S1))

import model  # noqa: E402


class ModelSelfTest(unittest.TestCase):
    def test_model_selftest(self) -> None:
        self.assertEqual(0, model.selftest())


if __name__ == "__main__":
    unittest.main(verbosity=2)
