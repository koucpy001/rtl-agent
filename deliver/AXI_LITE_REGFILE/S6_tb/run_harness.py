#!/usr/bin/env python3
"""S6 toolchain runner.

The agent sandbox allows shell execution of S6 Python entry points only, so
this wrapper sets the project venv/OSS-CAD-Suite environment and runs the sim
Makefile (or any other command) with that environment.

Usage:
  python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py smoke
  python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py sim COCOTB_TEST_FILTER=test_vs_005
  python3 flow/tasks/AXI_LITE_REGFILE/S6_tb/run_harness.py --cmd verilator --version
"""

from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

S6_DIR = Path(__file__).resolve().parent
ROOT = S6_DIR.parents[3]
SIM_DIR = S6_DIR / "sim"
OSS_BIN = ROOT.parent / "tools" / "oss-cad-suite" / "bin"
VENV_BIN = ROOT / ".venv" / "bin"


def build_env() -> dict:
    env = dict(os.environ)
    path_parts = [str(VENV_BIN), str(OSS_BIN)]
    env["PATH"] = ":".join(path_parts) + ":" + env.get("PATH", "")
    env["PYTHONPATH"] = str(ROOT) + (
        ":" + env["PYTHONPATH"] if env.get("PYTHONPATH") else ""
    )
    env.setdefault("RTL_AGENT_ROOT", str(ROOT))
    return env


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 2
    if args[0] == "--cmd":
        cmd = args[1:]
        cwd = ROOT
    else:
        target = args[0]
        assignments = args[1:]
        cmd = [
            "make",
            "--no-print-directory",
            "-C",
            str(SIM_DIR),
            target,
            *assignments,
        ]
        cwd = ROOT
    print("+", " ".join(cmd), flush=True)
    started = time.time()
    result = subprocess.run(cmd, cwd=cwd, env=build_env(), text=True)
    print(f"[elapsed {time.time() - started:.1f}s]", flush=True)
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
