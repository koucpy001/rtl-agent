#!/usr/bin/env bash
# Human-only gate approval helper.
# Do not add this script to an agent shell allowlist.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

TASK="${1:?usage: scripts/approve_gate.sh <TASK> <GATE> <BY> [NOTE] [REPORT]}"
GATE="${2:?usage: scripts/approve_gate.sh <TASK> <GATE> <BY> [NOTE] [REPORT]}"
BY="${3:?usage: scripts/approve_gate.sh <TASK> <GATE> <BY> [NOTE] [REPORT]}"
NOTE="${4:-}"
REPORT="${5:-reviews/${GATE}-review.md}"

exec python3 -m rtlctl gate "$TASK" "$GATE" \
  --by "$BY" \
  --note "$NOTE" \
  --review-report "$REPORT"
