#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_DIR="$SCRIPT_DIR/.venv"
PYTHON_BIN="${PYTHON_BIN:-python3}"

"$PYTHON_BIN" - <<'PY'
import sys
if sys.version_info < (3, 10):
    raise SystemExit(f"CodeGraphContext requires Python >= 3.10; found {sys.version.split()[0]}")
print(f"Python {sys.version.split()[0]}")
PY

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
  "$PYTHON_BIN" -m venv "$VENV_DIR"
fi

"$VENV_DIR/bin/python" -m pip install --upgrade pip
"$VENV_DIR/bin/python" -m pip install -r "$SCRIPT_DIR/requirements.txt"

# Fresh install verification. Indexing is intentionally separate because it can
# take time and should only run when the developer/agent actually needs it.
bash "$SCRIPT_DIR/cgc.sh" --version
"$VENV_DIR/bin/python" - <<'PY'
import codegraphcontext
print("CodeGraphContext import OK")
PY

echo
echo "CodeGraphContext tooling is ready."
echo "Next: bash tools/codegraphcontext/cgc.sh index ."
echo "MCP:  bash tools/codegraphcontext/cgc.sh mcp start"
