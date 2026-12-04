"""Estimated airflow / electrical power from the configured per-speed tables.

The B0/B1 registers (input_fan_percent / output_fan_percent) are DC fan
voltage adjustment *settings*. On units with AC fans (e.g. Vallox Digit SE)
the controller ignores them, so the estimates must not be scaled by them.
"""

import pytest

from api import HeliosBase

# Stored form: internal speed 0 ("off") + speeds 1-8 (Vallox 110 SE preset).
AIRFLOW = "0,43,86,130,241,299,371,389,414"
POWER = "0,7,13,19,56,112,156,181,218"
AIRFLOW_BY_SPEED = [0, 43, 86, 130, 241, 299, 371, 389, 414]
POWER_BY_SPEED = [0, 7, 13, 19, 56, 112, 156, 181, 218]


def _calculate(config_extra=None, **readings):
    config = {"airflow_per_mode": AIRFLOW, "power_per_mode": POWER}
    config.update(config_extra or {})
    return HeliosBase(config_data=config)._addCalculationsToReadings(dict(readings))


AC = {"fan_type": "ac"}
DC = {"fan_type": "dc"}


# --- AC fans: DC adjustment settings have no effect ---------------------------

@pytest.mark.parametrize("speed", range(1, 9))
def test_ac_estimates_not_zeroed_by_dc_settings_64_0(speed):
    """Regression: Digit SE with panel DC settings 64% in / 0% out."""
    values = _calculate(AC, fanspeed=speed, input_fan_percent=64, output_fan_percent=0)

    assert values["effective_airflow"] == AIRFLOW_BY_SPEED[speed]
    assert values["electrical_power"] == POWER_BY_SPEED[speed]


def test_ac_estimates_same_for_dc_settings_64_0_and_64_10():
    zero_out = _calculate(AC, fanspeed=3, input_fan_percent=64, output_fan_percent=0)
    ten_out = _calculate(AC, fanspeed=3, input_fan_percent=64, output_fan_percent=10)

    assert zero_out["effective_airflow"] == ten_out["effective_airflow"] == 130
    assert zero_out["electrical_power"] == ten_out["electrical_power"] == 19


def test_ac_estimates_available_without_dc_percent_registers():
    values = _calculate(AC, fanspeed=3)

    assert values["effective_airflow"] == 130
    assert values["electrical_power"] == 19


# --- DC fans / existing entries: behaviour unchanged ---------------------------

@pytest.mark.parametrize("config_extra", [None, DC], ids=["legacy-entry", "dc"])
def test_dc_estimates_scaled_by_lower_fan_percent(config_extra):
    values = _calculate(config_extra, fanspeed=3, input_fan_percent=64, output_fan_percent=80)

    assert values["effective_airflow"] == int(130 * 64 / 100)
    assert values["electrical_power"] == int(19 * 64 / 100)


@pytest.mark.parametrize("config_extra", [None, DC], ids=["legacy-entry", "dc"])
def test_dc_genuine_zero_percent_stays_zero(config_extra):
    """No blanket 0 -> 100 fallback for DC units."""
    values = _calculate(config_extra, fanspeed=3, input_fan_percent=64, output_fan_percent=0)

    assert values["effective_airflow"] == 0
    assert values["electrical_power"] == 0


@pytest.mark.parametrize("config_extra", [None, DC], ids=["legacy-entry", "dc"])
def test_dc_estimates_absent_without_percent_registers(config_extra):
    values = _calculate(config_extra, fanspeed=3)

    assert "effective_airflow" not in values
    assert "electrical_power" not in values


def test_dc_truncation_matches_previous_integer_formula():
    """int(value * pct / 100), not int(value * (pct / 100)): 100 * 0.57 < 57."""
    values = _calculate(
        {"airflow_per_mode": "0,100,100,100,100,100,100,100,100"},
        fanspeed=1, input_fan_percent=57, output_fan_percent=100,
    )

    assert values["effective_airflow"] == 57


@pytest.mark.parametrize("config_extra", [AC, DC], ids=["ac", "dc"])
def test_speed_outside_table_gives_no_estimate(config_extra):
    values = _calculate(
        config_extra, fanspeed=9, input_fan_percent=100, output_fan_percent=100
    )

    assert "effective_airflow" not in values
    assert "electrical_power" not in values


@pytest.mark.parametrize("config_extra", [AC, DC], ids=["ac", "dc"])
def test_speed_zero_off_uses_internal_zero_entry(config_extra):
    values = _calculate(
        config_extra, fanspeed=0, input_fan_percent=100, output_fan_percent=100
    )

    assert values["effective_airflow"] == 0
    assert values["electrical_power"] == 0


def test_missing_fanspeed_gives_no_estimate():
    values = _calculate(AC, input_fan_percent=64, output_fan_percent=0)

    assert "effective_airflow" not in values
    assert "electrical_power" not in values


def test_invalid_table_gives_no_estimate_instead_of_crashing():
    values = _calculate(
        {**AC, "airflow_per_mode": "0,a,b"}, fanspeed=1
    )

    assert "effective_airflow" not in values
    assert values["electrical_power"] == 7


def test_digit_se_preset_is_ac_with_operating_manual_power_table():
    from constants import (
        CONF_FAN_TYPE, DEVICE_PRESETS, FAN_TYPE_AC, CONF_POWER_PER_MODE,
        CONF_AIRFLOW_PER_MODE, CONF_MAX_AIRFLOW, CONF_MAX_POWER,
    )

    preset = DEVICE_PRESETS["Vallox Digit SE"]

    assert preset[CONF_FAN_TYPE] == FAN_TYPE_AC
    assert preset[CONF_POWER_PER_MODE] == "40,60,90,125,160,200,235,305"
    assert preset[CONF_MAX_POWER] == 305
    assert preset[CONF_MAX_AIRFLOW] == max(
        int(x) for x in preset[CONF_AIRFLOW_PER_MODE].split(",")
    )


def test_other_presets_do_not_declare_a_fan_type():
    """Existing presets stay DC by default; no fan type guessed for them."""
    from constants import CONF_FAN_TYPE, DEVICE_PRESETS

    assert [m for m, p in DEVICE_PRESETS.items() if CONF_FAN_TYPE in p] == [
        "Vallox Digit SE"
    ]
