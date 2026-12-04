"""Test setup: import api.py standalone, without Home Assistant.

api.py falls back to ``from constants import ...`` when it is not imported as
part of the HA package, so the integration directory goes on sys.path -
appended, not prepended: it contains ``select.py``, which must not shadow the
standard library module. The serial transport is not exercised by these
tests; stub ``serialx`` only for runs without Home Assistant. With HA
installed, Home Assistant's usb component needs the real package
(see requirements_test.txt).
"""

import sys
import types
from pathlib import Path

INTEGRATION_DIR = (
    Path(__file__).resolve().parent.parent
    / "custom_components"
    / "helios_vallox_ventilation"
)
sys.path.append(str(INTEGRATION_DIR))

try:
    import serialx  # noqa: F401
except ImportError:
    try:
        import homeassistant  # noqa: F401
    except ImportError:
        sys.modules["serialx"] = types.ModuleType("serialx")
