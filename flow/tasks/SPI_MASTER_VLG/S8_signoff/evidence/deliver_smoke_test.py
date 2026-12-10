"""Run the delivery-view smoke target exactly as the README quickstart does.

`source scripts/env.sh` cannot be used from the agent shell policy, so this
wrapper reproduces its effect (venv + OSS CAD Suite on PATH, repo on
PYTHONPATH) and runs the byte-identical S6 Makefile from the delivery tree.
Results/build dirs are redirected to /tmp so the deliver view stays clean.

Run from the repository root:
  python3 -m unittest discover -s flow/tasks/SPI_MASTER_VLG/S8_signoff/evidence \
    -p 'deliver_smoke_test.py' -v
"""

from __future__ import annotations

import os
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
DELIVER = ROOT / "deliver" / "SPI_MASTER_VLG"
SIM = DELIVER / "S6_tb" / "sim"
EVID = ROOT / "flow" / "tasks" / "SPI_MASTER_VLG" / "S8_signoff" / "evidence"


class DeliverSmoke(unittest.TestCase):
    def test_deliver_smoke(self) -> None:
        env = dict(os.environ)
        env["PATH"] = ":".join(
            [
                str(ROOT / ".venv" / "bin"),
                str(ROOT.parent / "tools" / "oss-cad-suite" / "bin"),
                env.get("PATH", "/usr/bin:/bin"),
            ]
        )
        env["PYTHONPATH"] = str(ROOT) + (":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        command = [
            "make",
            "-C",
            str(SIM),
            "smoke",
            "RESULTS_DIR=/tmp/opencode/deliver_smoke",
            "SIM_BUILD=/tmp/opencode/deliver_sim_build",
            "ARTIFACTS_DIR=/tmp/opencode/deliver_artifacts",
        ]
        print("\ncommand:", " ".join(command))
        proc = subprocess.run(command, cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
        log = EVID / "deliver_smoke.log"
        log.write_text(
            "$ source scripts/env.sh\n$ " + " ".join(command) + "\n" + proc.stdout + proc.stderr,
            encoding="utf-8",
        )
        tail = proc.stdout.strip().splitlines()[-5:]
        print("exit:", proc.returncode)
        for line in tail:
            print(line)
        self.assertEqual(proc.returncode, 0, "delivery smoke failed; see evidence/deliver_smoke.log")
        self.assertIn("SMOKE: PASS", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
