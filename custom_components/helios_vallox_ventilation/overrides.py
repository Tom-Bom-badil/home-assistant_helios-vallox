"""Per-device DIGIT register profiles.

The original register definitions remain the standard reference. Only
differences from that reference belong here.
"""

try:
    from .constants import (
        REGISTER_SET_ALTERNATIVE_TEMPERATURE_REGISTERS,
        REGISTER_SET_DEFAULT,
        REGISTERS_AND_COILS,
    )
except ImportError:
    from constants import (
        REGISTER_SET_ALTERNATIVE_TEMPERATURE_REGISTERS,
        REGISTER_SET_DEFAULT,
        REGISTERS_AND_COILS,
    )


REGISTER_OVERRIDES = {
    REGISTER_SET_DEFAULT: {},
    # Vallox Digit SE variant, confirmed by a user in discussion #57.
    REGISTER_SET_ALTERNATIVE_TEMPERATURE_REGISTERS: {
        "temperature_outdoor_air": {"varid": 0x58},
        "temperature_supply_air": {"varid": 0x5B},
        "temperature_extract_air": {"varid": 0x5A},
        "temperature_exhaust_air": {"varid": 0x5C},
    },
}


def build_register_map(register_set=REGISTER_SET_DEFAULT):
    """Return an independent register map, never modifying the base mapping."""
    overrides = REGISTER_OVERRIDES.get(register_set, {})
    return {
        name: {**definition, **overrides.get(name, {})}
        for name, definition in REGISTERS_AND_COILS.items()
    }
