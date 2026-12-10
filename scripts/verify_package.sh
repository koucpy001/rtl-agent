#!/usr/bin/env bash
# Verify that the packaged workflow works without any task fixtures.
#
# Steps: build the core-only package -> extract to a temp dir -> run the
# contract tests -> initialize a brand-new task -> validate it.
#
# Usage: scripts/verify_package.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TMP="$(mktemp -d "${TMPDIR:-/tmp}/rtl-agent-verify.XXXXXX")"
trap 'rm -rf "$TMP"' EXIT

python3 -c 'import yaml' 2>/dev/null || {
  echo "error: PyYAML is required (source scripts/env.sh or pip install PyYAML)" >&2
  exit 1
}

"$ROOT/scripts/package_flow.sh" "$TMP/dist" verify >/dev/null
tar -xzf "$TMP/dist/rtl-agent-flow-verify.tar.gz" -C "$TMP"
cd "$TMP/rtl-agent-flow"

if [ -d flow/tasks ]; then
  echo "error: package contains flow/tasks fixture" >&2
  exit 1
fi

python3 -m unittest discover -s tests -q

if python3 -m rtlctl init NO_LANG >/dev/null 2>&1; then
  echo "error: init without --doc-language must fail" >&2
  exit 1
fi

python3 -m rtlctl init VERIFY_TASK --doc-language zh-CN >/dev/null
test -d flow/tasks/VERIFY_TASK/S0_intake
python3 -m rtlctl validate VERIFY_TASK

echo "PACKAGE VERIFY: PASS"
