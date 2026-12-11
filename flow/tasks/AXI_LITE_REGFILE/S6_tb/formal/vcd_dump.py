#!/usr/bin/env python3
"""Minimal VCD dumper for formal counterexample triage (no external deps)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path


def parse(path: Path):
    ids: dict[str, tuple[str, str]] = {}
    scopes: list[str] = []
    values: dict[str, str] = {}
    steps: list[tuple[int, dict[str, str]]] = []
    time = 0
    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            if line.startswith("$scope"):
                parts = line.split()
                scopes.append(parts[2])
                continue
            if line.startswith("$upscope"):
                if scopes:
                    scopes.pop()
                continue
            if line.startswith("$var"):
                parts = line.split()
                # $var wire 1 n0 aclk $end
                width, ident, name = parts[2], parts[3], parts[4]
                ids[ident] = (".".join(scopes), name)
                values[ident] = "x"
                continue
            if line.startswith("#"):
                if time is not None:
                    steps.append((time, dict(values)))
                time = int(line[1:])
                continue
            if line.startswith("$"):
                continue
            # value change: either b0101 id, 1 id, or 0 id
            parts = line.split()
            if len(parts) == 2 and parts[1] in ids:
                values[parts[1]] = parts[0]
    steps.append((time, dict(values)))
    return ids, steps


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("vcd", type=Path)
    ap.add_argument("signals", nargs="*")
    ap.add_argument("--max-steps", type=int, default=200)
    args = ap.parse_args()
    ids, steps = parse(args.vcd)
    wanted = []
    for ident, (scope, name) in ids.items():
        if not args.signals or name in args.signals:
            wanted.append((ident, scope, name))
    for time, values in steps[: args.max_steps]:
        parts = []
        for ident, scope, name in wanted:
            parts.append(f"{name}={values.get(ident, 'x')}")
        print(f"#{time}: " + " ".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main())
