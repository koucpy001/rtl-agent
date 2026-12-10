#!/usr/bin/env bash
# Run a task's cocotb Makefile with the project venv and OSS CAD Suite on PATH.
# Usage: scripts/tb_make.sh <TASK> <target> [make args...]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TASK="${1:?usage: scripts/tb_make.sh <TASK> <target> [make args...]}"
shift

# env.sh is sourced in this script's process; it no longer changes caller
# shell options, and this script exits independently on failure.
# shellcheck disable=SC1091
source "$ROOT/scripts/env.sh"

exec make -C "$ROOT/flow/tasks/$TASK/S6_tb/sim" "$@"
