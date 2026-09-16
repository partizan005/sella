#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CGC_BIN="$SCRIPT_DIR/.venv/bin/cgc"

if [[ ! -x "$CGC_BIN" ]]; then
  echo "CodeGraphContext is not installed in $SCRIPT_DIR/.venv" >&2
  echo "Run: bash tools/codegraphcontext/setup.sh" >&2
  exit 1
fi

# DZ defaults: local embedded graph, bounded memory, no background watcher.
export DEFAULT_DATABASE="${DEFAULT_DATABASE:-ladybugdb}"
export CGC_EMBEDDED_BUFFER_POOL_MB="${CGC_EMBEDDED_BUFFER_POOL_MB:-512}"
export ENABLE_AUTO_WATCH="${ENABLE_AUTO_WATCH:-false}"

exec "$CGC_BIN" "$@"
