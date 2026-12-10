"""Run the copied S1 reference model self-test from the VLG task.

The model is byte-identical to the SPI_MASTER S1 model. This wrapper executes
it with the same interpreter that runs rtlctl and records the output.

Run from the repository root:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence \
    -p 'model_selftest_test.py' -v
"""

from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
MODEL = ROOT / "flow" / "tasks" / "SPI_MASTER_VLG" / "S1_spec" / "model.py"
LOG = ROOT / "flow" / "tasks" / "SPI_MASTER_VLG" / "S8_signoff" / "evidence" / "model_selftest.log"


class ModelSelfTest(unittest.TestCase):
    def test_model_selftest(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(MODEL)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=120,
        )
        LOG.write_text(
            f"$ {sys.executable} {MODEL.relative_to(ROOT)}\n"
            + proc.stdout
            + proc.stderr
            + f"exit: {proc.returncode}\n",
            encoding="utf-8",
        )
        print("\n" + proc.stdout.strip())
        print("exit:", proc.returncode)
        self.assertEqual(proc.returncode, 0)
        self.assertIn("PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
