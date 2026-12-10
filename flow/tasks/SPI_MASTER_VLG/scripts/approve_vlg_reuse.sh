#!/usr/bin/env bash
# Human-only helper: approve the three inherited reuse gates for SPI_MASTER_VLG.
#
# The VLG task reuses the frozen, already-approved SPI_MASTER S1-S4 artifacts.
# rtlctl gates are task-scoped, so G1/G2/G3 must be recorded once for VLG before
# S5 can proceed and before the VLG ACCEPT gate can be approved.
#
# Do not add this script to any agent shell allowlist.
#
# Usage: scripts/approve_vlg_reuse.sh "<reviewer>" ["<note>"]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
cd "$ROOT"

TASK="SPI_MASTER_VLG"
BY="${1:?usage: scripts/approve_vlg_reuse.sh \"<reviewer>\" [\"<note>\"]}"
NOTE="${2:-Inherited from the frozen SPI_MASTER artifacts; reuse declaration only, no new design content.}"

for GATE in G1 G2 G3; do
  STATUS="$(python3 - "$GATE" <<'PY'
import sys, yaml
gate = sys.argv[1]
print(yaml.safe_load(open("flow/tasks/SPI_MASTER_VLG/gates.yaml"))["gates"][gate].get("status"))
PY
)"
  if [ "$STATUS" = "approved" ]; then
    echo "$GATE already approved; skipping"
    continue
  fi
  python3 -m rtlctl review "$TASK" "$GATE"
  python3 -m rtlctl gate "$TASK" "$GATE" \
    --by "$BY" \
    --note "$GATE inherited from SPI_MASTER; $NOTE" \
    --review-report "reviews/$GATE-review.md"
done

python3 -m rtlctl validate "$TASK"
python3 -m rtlctl status "$TASK"
