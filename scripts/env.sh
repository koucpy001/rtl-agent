#!/usr/bin/env bash
# Source this file from the project root: source scripts/env.sh
# Do not set -e/-u/-o pipefail here: a sourced file must not change the
# caller's shell options, or a failed command can close an interactive session.
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_OSS_BIN="$(cd "$ROOT/.." && pwd)/tools/oss-cad-suite/bin"

export RTL_AGENT_ROOT="$ROOT"
export OSS_CAD_SUITE_BIN="${OSS_CAD_SUITE_BIN:-$DEFAULT_OSS_BIN}"
export PATH="$OSS_CAD_SUITE_BIN:$PATH"
export PYTHONPATH="$ROOT${PYTHONPATH:+:$PYTHONPATH}"

if [ -f "$ROOT/.venv/bin/activate" ]; then
  # shellcheck disable=SC1091
  source "$ROOT/.venv/bin/activate"
fi
