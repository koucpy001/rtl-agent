#!/usr/bin/env bash
# Fetch and verify a pinned OSS CAD Suite release.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RELEASE="${OSS_CAD_SUITE_RELEASE:-2026-12-08}"
ASSET="oss-cad-suite-linux-x64-${RELEASE//-/}.tgz"
SHA256="${OSS_CAD_SUITE_SHA256:-bc7a32cd11a494863282267031187fea70ea00b1e5beb8b5554d18d5edec99c3}"
URL="https://github.com/YosysHQ/oss-cad-suite-build/releases/download/${RELEASE}/${ASSET}"
TOOLS_DIR="${RTL_AGENT_TOOLS:-$(cd "$ROOT/.." && pwd)/tools}"
DL="$TOOLS_DIR/downloads"
TARGET="$TOOLS_DIR/oss-cad-suite"

mkdir -p "$DL" "$TOOLS_DIR"

if [ -x "$TARGET/bin/yosys" ]; then
  echo "oss-cad-suite already extracted at $TARGET"
  exit 0
fi

if [ -f "$DL/$ASSET" ] && echo "$SHA256  $DL/$ASSET" | sha256sum -c - >/dev/null 2>&1; then
  echo "archive already present and verified"
else
  if ! command -v aria2c >/dev/null 2>&1; then
    echo "aria2c is required for the multi-connection download" >&2
    echo "install it first: sudo apt-get install -y aria2" >&2
    exit 1
  fi
  echo "downloading $ASSET"
  aria2c -x 16 -s 16 -k 1M --file-allocation=none --console-log-level=warn \
    -c -d "$DL" -o "$ASSET" "$URL"
  echo "$SHA256  $DL/$ASSET" | sha256sum -c -
fi

echo "extracting to $TOOLS_DIR"
tar -xzf "$DL/$ASSET" -C "$TOOLS_DIR"

if [ ! -x "$TARGET/bin/yosys" ]; then
  echo "extraction did not produce $TARGET/bin/yosys" >&2
  exit 1
fi
echo "ready: $TARGET"
