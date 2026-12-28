#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-python}"
cd "$ROOT_DIR"

MODE="${1:---basic}"
if [[ $# -gt 1 || ( "$MODE" != "--basic" && "$MODE" != "--core" ) ]]; then
    echo "Usage: $0 [--basic|--core]" >&2
    exit 2
fi

VENV=.venv-test
REQUIREMENTS=tests/requirements.txt
if [[ "$MODE" == "--core" ]]; then
    VENV=.venv-test-core
    REQUIREMENTS=tests/requirements-core.txt
    if ! "$PYTHON_BIN" -c 'import sys; sys.exit(sys.version_info < (3, 14, 2))'; then
        echo "The full HA Core suite requires Python >= 3.14.2 (HA 2026.12.3)." >&2
        echo "Use PYTHON_BIN=python3.14 $0 --core, or run the standalone checks with --basic." >&2
        exit 2
    fi
fi

# Use an existing explicitly selected virtualenv, or create a local one.
if ! "$PYTHON_BIN" -c 'import sys; sys.exit(sys.prefix == sys.base_prefix)'; then
    if [[ ! -x "$VENV/bin/python" ]]; then
        echo "==> Creating isolated test environment: $VENV"
        "$PYTHON_BIN" -m venv "$VENV"
    fi
    PYTHON_BIN="$ROOT_DIR/$VENV/bin/python"
fi

# Resolve the integration dependency from its actual manifest, not a second
# independently maintained serialx version constraint.
SERIAL_REQUIREMENT="$("$PYTHON_BIN" - <<'PY'
import json
from pathlib import Path
manifest = json.loads(Path("custom_components/helios_vallox_ventilation/manifest.json").read_text())
print(next(req for req in manifest["requirements"] if req.startswith("serialx")))
PY
)"
if ! "$PYTHON_BIN" - "$REQUIREMENTS" "$SERIAL_REQUIREMENT" >/dev/null 2>&1 <<'PY_CHECK'
import sys
from pathlib import Path
from importlib.metadata import version
from packaging.requirements import Requirement

# Check installed versions as well as availability.
def check_file(path):
    for line in Path(path).read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("-r "):
            check_file(Path(path).parent / line[3:])
        else:
            check_requirement(line)

def check_requirement(text):
    req = Requirement(text)
    assert version(req.name) in req.specifier, text

check_file(sys.argv[1])
check_requirement(sys.argv[2])
PY_CHECK
then
    echo "==> Installing test dependencies in the isolated environment"
    "$PYTHON_BIN" -m pip install --root-user-action=ignore -r "$REQUIREMENTS" "$SERIAL_REQUIREMENT"
fi

echo "==> Checking formatting (except api.py)"
"$PYTHON_BIN" -m ruff format --check .
echo "==> Running full Ruff checks (except api.py)"
"$PYTHON_BIN" -m ruff check .
echo "==> Checking historical api.py for syntax and undefined names (without style rewrites)"
"$PYTHON_BIN" -m ruff check --isolated --target-version py312 --select E9,F63,F7,F82 custom_components/helios_vallox_ventilation/api.py
echo "==> Compiling integration and tests"
"$PYTHON_BIN" -m compileall -q -x "(^|/)_local_dev_overrides(/|$)" custom_components tests
echo "==> Checking shell scripts"
bash -n script/format_code.sh
bash -n script/run_checks.sh

echo "==> Running repository tests ($MODE)"
if [[ "$MODE" == "--core" ]]; then
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$PYTHON_BIN" -m pytest -p pytest_asyncio.plugin tests
else
    PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 "$PYTHON_BIN" -m pytest -p pytest_asyncio.plugin tests/test_api.py tests/test_metadata.py
    echo "==> Standalone checks completed. Flow/coordinator/entity/Softboost tests require --core."
fi
echo "==> All selected local checks passed"
echo "==> Next: restart Home Assistant and perform the live integration test"
