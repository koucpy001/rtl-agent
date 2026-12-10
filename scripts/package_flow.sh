#!/usr/bin/env bash
# Build a task-agnostic workflow package.
#
# The package contains the workflow core only: agents, skills, docs, rtlctl,
# templates, scripts, tests, and project metadata. It intentionally excludes
# flow/tasks/* (SPI_MASTER and other fixtures), deliver/, and examples/.
#
# Usage: scripts/package_flow.sh [output_dir] [version]
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-$ROOT/dist}"
VERSION="${2:-$(date +%Y%m%d)}"
NAME="rtl-agent-flow-$VERSION"

mkdir -p "$OUT"

git -C "$ROOT" archive --format=tar.gz --prefix="rtl-agent-flow/" \
  --output="$OUT/$NAME.tar.gz" HEAD -- . \
  ':(exclude)flow/tasks' \
  ':(exclude)deliver' \
  ':(exclude)examples' \
  ':(exclude).pytest_cache'

if tar -tzf "$OUT/$NAME.tar.gz" | grep -q '^rtl-agent-flow/flow/tasks/'; then
  echo "error: package contains flow/tasks fixtures" >&2
  exit 1
fi

(cd "$OUT" && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256")

echo "wrote $OUT/$NAME.tar.gz"
echo "wrote $OUT/$NAME.tar.gz.sha256"
