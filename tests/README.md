# Local development checks

Run these commands from the **repository root**, before committing to
`develop_tom`. The scripts follow the TROVIS workflow, with deliberately
conservative formatting for this older integration.

```bash
bash script/format_code.sh
bash script/run_checks.sh
```

- `format_code.sh` applies safe Ruff fixes and formatting to the integration
  and tests, following the TROVIS workflow. The historical standalone
  `api.py` is excluded from automatic fixes and formatting, even if it is
  named explicitly. Only intentional re-exports in `constants/__init__.py`
  are exempt from the unused-import lint rule.
- `run_checks.sh` does not rewrite source. It checks full formatting and lint
  on the integration (except `api.py`) and tests. It checks `api.py` separately
  for syntax and undefined names, compiles all integration and test sources,
  validates shell scripts and runs the standalone tests, including
  JSON/translation metadata. Local developer overrides, the wiki and deprecated
  code are excluded from Ruff.
- The standalone suite runs with Python 3.12+ and serialx, without installing
  Home Assistant. The script reads the serialx requirement from the manifest.

## Full Home Assistant backend suite

The config flows, migration, coordinator and entity logic and Softboost use
actual Home Assistant Core modules. Hardware access is mocked. Use a
compatible Python interpreter (currently Python >=3.14.2 for HA 2026.12.3):

```bash
PYTHON_BIN=python3.14 bash script/run_checks.sh --core
```

This runs **all** tests, including the standalone ones. A normal invocation of
`run_checks.sh` deliberately runs the standalone set only, so the VS Code
add-on or other developer shell does not have to install HA Core. Use an
absolute interpreter path in `PYTHON_BIN` if needed.

Both scripts create and reuse ignored virtual environments (`.venv-test`
or `.venv-test-core`), unless an existing virtual environment is selected
explicitly with `PYTHON_BIN`. Initial setup needs access to PyPI; the
full Core environment can take longer and need additional system packages
depending on the platform. Neither script installs the integration into
your running Home Assistant, changes a config entry, connects to a real
ventilation unit, or commits/pushes anything.

The HA Core version is pinned in `tests/requirements-test-core.txt` as a
reproducible test baseline. Update the pin deliberately when testing newer
Core releases.

## What is covered

- DIGIT frame encoding, checksum, partial transport writes, bus silence,
  ordinary timeouts versus transport failures, register cache, write
  validation, service reminder reset, conversion and register profiles.
- AC and DC/EC estimates, off/unknown states, effective fan speed, efficiency,
  DIN airflow, humidity and CO2 conversions, model preset consistency.
- Configuration/Options/Reconfigure, migration, distinct connection and entity
  identities, cancellation, model selection, independent house parameters,
  translation parity and JSON validity.
- Sensor capability detection, immediate derived-value recalculation, CO2
  setpoint writes, fan percentages and Softboost start/stop/restore, including
  fireplace mode and expiration while HA was offline.

The DIN airflow tests cover exact integer boundaries and fractional results,
including the 100 m² case, and verify that all four results are integers.

Live tests with actual KWLs (including all serial transport types), the HA
frontend, dashboard and real connection failure recovery remain necessary.
