#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python}"
cd "$ROOT_DIR"

# Never install tooling into a system/HA Core Python installation.
if ! "$PYTHON_BIN" -c 'import sys; sys.exit(sys.prefix == sys.base_prefix)'; then
    if [[ ! -x .venv-test/bin/python ]]; then
        "$PYTHON_BIN" -m venv .venv-test
    fi
    PYTHON_BIN="$ROOT_DIR/.venv-test/bin/python"
fi
if ! "$PYTHON_BIN" -m ruff --version >/dev/null 2>&1; then
    echo "==> Installing Ruff in the test environment"
    "$PYTHON_BIN" -m pip install --root-user-action=ignore "ruff>=0.15,<0.16"
fi

# Apply the same formatting workflow as TROVIS. The historical API and
# local/deprecated files are protected by force-exclude in pyproject.toml.
if [[ $# -eq 0 ]]; then
    set -- .
fi

echo "==> Applying safe Ruff fixes (except api.py)"
"$PYTHON_BIN" -m ruff check --fix -- "$@"
echo "==> Formatting files (except api.py)"
"$PYTHON_BIN" -m ruff format -- "$@"
echo "==> Verifying Ruff checks"
"$PYTHON_BIN" -m ruff check -- "$@"
echo "==> Formatting completed"
