"""Thin wrappers around the open-source EDA toolchain."""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

from .contract import project_root, stage_dir, task_dir

TOOLS = ["verilator", "iverilog", "yosys", "sby", "python3", "make", "git"]


def _candidate(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    suite = os.environ.get("OSS_CAD_SUITE_BIN")
    if not suite:
        local_suite = project_root().parent / "tools" / "oss-cad-suite" / "bin"
        if local_suite.is_dir():
            suite = str(local_suite)
    if suite:
        path = Path(suite) / name
        if path.exists():
            return str(path)
    return None


def tool_version(name: str) -> str:
    path = _candidate(name)
    if not path:
        return "missing"
    for flag in ("--version", "-V", "-v"):
        try:
            proc = subprocess.run(
                [path, flag],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            continue
        text = (proc.stdout or proc.stderr).strip().splitlines()
        for line in text:
            lowered = line.lower()
            if "invalid option" in lowered or "unknown option" in lowered:
                continue
            return line[:120]
    return "unknown"


def toolcheck() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    for name in TOOLS:
        path = _candidate(name)
        rows.append(
            {
                "tool": name,
                "path": path or "-",
                "version": tool_version(name) if path else "missing",
            }
        )
    return rows


def _run(
    command: list[str],
    cwd: Path,
    timeout: int = 600,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        timeout=timeout,
        check=False,
    )


def _sources(task: str, root: Path | None = None) -> list[Path]:
    base = stage_dir(task, "S5_rtl", root) / "rtl"
    if not base.is_dir():
        return []
    files: list[Path] = []
    for pattern in ("*.sv", "*.v"):
        files.extend(sorted(base.rglob(pattern)))
    return files


def lint(task: str, top: str | None = None, root: Path | None = None) -> dict[str, Any]:
    files = _sources(task, root)
    if not files:
        raise ValueError("no RTL sources under S5_rtl/rtl")
    verilator = _candidate("verilator")
    if not verilator:
        raise ValueError("verilator not found; run scripts/env.sh or set OSS_CAD_SUITE_BIN")
    command = [verilator, "--lint-only", "-Wall", "-Wno-fatal"]
    if top:
        command += ["--top-module", top]
    command += [str(path) for path in files]
    proc = _run(command, stage_dir(task, "S5_rtl", root), timeout=300)
    return {
        "command": " ".join(command),
        "returncode": proc.returncode,
        "stdout": proc.stdout[-8000:],
        "stderr": proc.stderr[-8000:],
        "status": "pass" if proc.returncode == 0 else "fail",
    }


def synthesize(
    task: str,
    top: str,
    root: Path | None = None,
) -> dict[str, Any]:
    files = _sources(task, root)
    if not files:
        raise ValueError("no RTL sources under S5_rtl/rtl")
    if not top:
        raise ValueError("--top is required for synthesis")
    yosys = _candidate("yosys")
    if not yosys:
        raise ValueError("yosys not found; run scripts/env.sh or set OSS_CAD_SUITE_BIN")
    script_parts = [f"read_verilog -sv {' '.join(str(p) for p in files)}"]
    script_parts.append(f"synth -top {top}")
    script_parts.append("stat")
    script = "; ".join(script_parts)
    proc = _run([yosys, "-p", script], stage_dir(task, "S5_rtl", root), timeout=600)
    return {
        "command": f"{yosys} -p {script}",
        "returncode": proc.returncode,
        "stdout": proc.stdout[-12000:],
        "stderr": proc.stderr[-4000:],
        "status": "pass" if proc.returncode == 0 else "fail",
    }


def simulate(task: str, root: Path | None = None) -> dict[str, Any]:
    sim_dir = stage_dir(task, "S6_tb", root) / "sim"
    if not (sim_dir / "Makefile").exists():
        raise ValueError(f"no Makefile at {sim_dir}/Makefile")
    make = _candidate("make")
    if not make:
        raise ValueError("make not found")
    proc = _run([make], sim_dir, timeout=1800)
    return {
        "command": f"make -C {sim_dir}",
        "returncode": proc.returncode,
        "stdout": proc.stdout[-12000:],
        "stderr": proc.stderr[-8000:],
        "status": "pass" if proc.returncode == 0 else "fail",
    }


def formal(task: str, root: Path | None = None) -> list[dict[str, Any]]:
    formal_dir = stage_dir(task, "S6_tb", root) / "formal"
    configs = sorted(formal_dir.glob("*.sby")) if formal_dir.is_dir() else []
    if not configs:
        raise ValueError(f"no .sby configs under {formal_dir}")
    sby = _candidate("sby")
    if not sby:
        raise ValueError("sby not found; install OSS CAD Suite and run scripts/env.sh")
    results: list[dict[str, Any]] = []
    for config in configs:
        proc = _run([sby, "-f", config.name], formal_dir, timeout=3600)
        results.append(
            {
                "config": config.name,
                "returncode": proc.returncode,
                "stdout": proc.stdout[-6000:],
                "stderr": proc.stderr[-6000:],
                "status": "pass" if proc.returncode == 0 else "fail",
            }
        )
    return results
