"""Config entry migration, config/options flow and DC entity visibility.

Requires pytest-homeassistant-custom-component; skipped without it.
"""

from unittest.mock import patch

import pytest

pytest.importorskip("pytest_homeassistant_custom_component")

from homeassistant import config_entries  # noqa: E402
from homeassistant.data_entry_flow import FlowResultType  # noqa: E402
from homeassistant.helpers import entity_registry as er  # noqa: E402
from pytest_homeassistant_custom_component.common import MockConfigEntry  # noqa: E402

from custom_components.helios_vallox_ventilation import async_migrate_entry  # noqa: E402
from custom_components.helios_vallox_ventilation.number import (  # noqa: E402
    apply_fan_type_change_visibility,
)

DOMAIN = "helios_vallox_ventilation"
INTEGRATION = "custom_components.helios_vallox_ventilation"

MANUAL_AIRFLOW = "0,11,22,33,44,55,66,77,88"
MANUAL_POWER = "0,1,2,3,4,5,6,7,8"
BASE_DATA = {
    "connection": "socket://192.0.2.10:502",
    "entity_prefix": "Ventilation",
    "device_model": "Vallox 110 SE",
    "airflow_per_mode": MANUAL_AIRFLOW,
    "power_per_mode": MANUAL_POWER,
    "max_airflow": 88,
    "max_power": 8,
    "heating_power": 900,
    "house_area": 0.0,
    "house_volume": 0.0,
    "isolation_factor": 0.3,
}


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations):
    yield


def _entry(hass, *, data=None, options=None, version=2, minor_version=1):
    entry = MockConfigEntry(
        domain=DOMAIN,
        data=data if data is not None else dict(BASE_DATA),
        options=options or {},
        version=version,
        minor_version=minor_version,
        unique_id="192.0.2.10:502",
    )
    entry.add_to_hass(hass)
    return entry


# --- migration ----------------------------------------------------------------

async def test_migrate_2_1_stores_dc_for_existing_entry(hass):
    entry = _entry(hass)

    assert await async_migrate_entry(hass, entry)

    assert (entry.version, entry.minor_version) == (2, 2)
    assert entry.data["fan_type"] == "dc"
    assert {k: v for k, v in entry.data.items() if k != "fan_type"} == BASE_DATA


async def test_migrate_2_1_keeps_fan_type_already_in_options(hass):
    entry = _entry(hass, options={"fan_type": "ac"})

    assert await async_migrate_entry(hass, entry)

    assert entry.minor_version == 2
    assert "fan_type" not in entry.data
    assert entry.options["fan_type"] == "ac"


async def test_migrate_1_runs_both_steps(hass):
    data = {k: v for k, v in BASE_DATA.items() if k != "connection"}
    data.update(ip_address="192.0.2.10", port=502)
    entry = _entry(hass, data=data, version=1)

    assert await async_migrate_entry(hass, entry)

    assert (entry.version, entry.minor_version) == (2, 2)
    assert entry.data["connection"] == "socket://192.0.2.10:502"
    assert entry.data["fan_type"] == "dc"


async def test_newer_minor_version_left_untouched(hass):
    entry = _entry(hass, minor_version=3)

    assert await async_migrate_entry(hass, entry)

    assert entry.minor_version == 3
    assert dict(entry.data) == BASE_DATA


async def test_newer_major_version_rejected(hass):
    entry = _entry(hass, version=3)

    assert not await async_migrate_entry(hass, entry)


# --- config flow --------------------------------------------------------------

def _schema_default(result, key):
    for marker in result["data_schema"].schema:
        if marker == key:
            return marker.default()
    raise KeyError(key)


@patch(f"{INTEGRATION}.async_setup_entry", return_value=True)
@patch(f"{INTEGRATION}.config_flow._async_can_connect", return_value=True)
async def test_new_digit_se_entry_defaults_to_ac(_connect, _setup, hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"connection": "socket://192.0.2.20:502"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"entity_prefix": "Vent", "device_model": "Vallox Digit SE"},
    )
    assert result["step_id"] == "details"
    assert _schema_default(result, "fan_type") == "ac"
    assert _schema_default(result, "power_per_mode") == "35,55,80,110,145,180,210,310"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            "airflow_per_mode": "65,115,162,209,270,306,349,414",
            "power_per_mode": "35,55,80,110,145,180,210,310",
            "heating_power": 1000,
            "fan_type": "ac",
        },
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"house_area": 0, "house_volume": 0, "isolation_factor": 0.3},
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert (entry.version, entry.minor_version) == (2, 2)
    assert entry.data["fan_type"] == "ac"
    assert entry.data["power_per_mode"] == "0,35,55,80,110,145,180,210,310"


@patch(f"{INTEGRATION}.async_setup_entry", return_value=True)
@patch(f"{INTEGRATION}.config_flow._async_can_connect", return_value=True)
async def test_new_legacy_model_entry_defaults_to_dc(_connect, _setup, hass):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {"connection": "socket://192.0.2.21:502"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {"entity_prefix": "Vent2", "device_model": "Vallox 110 SE"},
    )

    assert _schema_default(result, "fan_type") == "dc"


# --- options flow -------------------------------------------------------------

@patch(f"{INTEGRATION}.async_setup_entry", return_value=True)
@patch(f"{INTEGRATION}.config_flow._async_can_connect", return_value=True)
async def test_options_switch_to_digit_se_ac_keeps_manual_tables(_connect, _setup, hass):
    entry = _entry(hass, data={**BASE_DATA, "fan_type": "dc"}, minor_version=2)
    entry_id, unique_id = entry.entry_id, entry.unique_id

    result = await hass.config_entries.options.async_init(entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {"connection": BASE_DATA["connection"]}
    )
    assert result["step_id"] == "advanced"
    assert _schema_default(result, "fan_type") == "dc"
    assert _schema_default(result, "device_model") == "Vallox 110 SE"
    shown_airflow = _schema_default(result, "airflow_per_mode")
    shown_power = _schema_default(result, "power_per_mode")
    assert shown_airflow == "11,22,33,44,55,66,77,88"

    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            "device_model": "Vallox Digit SE",
            "fan_type": "ac",
            "airflow_per_mode": shown_airflow,
            "power_per_mode": shown_power,
            "heating_power": 900,
            "house_area": 0.0,
            "house_volume": 0.0,
            "isolation_factor": 0.3,
        },
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.entry_id == entry_id and entry.unique_id == unique_id
    assert entry.options["fan_type"] == "ac"
    assert entry.options["device_model"] == "Vallox Digit SE"
    assert entry.options["airflow_per_mode"] == MANUAL_AIRFLOW
    assert entry.options["power_per_mode"] == MANUAL_POWER


# --- DC-only entity visibility --------------------------------------------------

def _register_dc_numbers(hass, entry):
    registry = er.async_get(hass)
    return registry, [
        registry.async_get_or_create(
            "number", DOMAIN, f"{entry.entry_id}_{key}", config_entry=entry
        ).entity_id
        for key in ("input_fan_percent", "output_fan_percent")
    ]


async def test_change_to_ac_hides_and_back_to_dc_unhides(hass):
    entry = _entry(hass)
    registry, entity_ids = _register_dc_numbers(hass, entry)

    apply_fan_type_change_visibility(hass, entry.entry_id, "ac")
    assert all(
        registry.async_get(e).hidden_by is er.RegistryEntryHider.INTEGRATION
        for e in entity_ids
    )

    apply_fan_type_change_visibility(hass, entry.entry_id, "dc")
    assert all(registry.async_get(e).hidden_by is None for e in entity_ids)


async def test_user_hide_choice_is_kept(hass):
    entry = _entry(hass)
    registry, entity_ids = _register_dc_numbers(hass, entry)
    registry.async_update_entity(entity_ids[0], hidden_by=er.RegistryEntryHider.USER)

    apply_fan_type_change_visibility(hass, entry.entry_id, "ac")
    apply_fan_type_change_visibility(hass, entry.entry_id, "dc")

    assert registry.async_get(entity_ids[0]).hidden_by is er.RegistryEntryHider.USER
    assert registry.async_get(entity_ids[1]).hidden_by is None


@patch(f"{INTEGRATION}.async_setup_entry", return_value=True)
@patch(f"{INTEGRATION}.config_flow._async_can_connect", return_value=True)
async def test_options_flow_hides_only_on_fan_type_change(_connect, _setup, hass):
    """A user's unhide on an AC unit survives an unrelated options save."""
    entry = _entry(hass, data={**BASE_DATA, "fan_type": "dc"}, minor_version=2)
    registry, entity_ids = _register_dc_numbers(hass, entry)

    async def save_options(fan_type):
        result = await hass.config_entries.options.async_init(entry.entry_id)
        result = await hass.config_entries.options.async_configure(
            result["flow_id"], {"connection": BASE_DATA["connection"]}
        )
        await hass.config_entries.options.async_configure(
            result["flow_id"],
            {
                "device_model": "Vallox Digit SE",
                "fan_type": fan_type,
                "airflow_per_mode": "11,22,33,44,55,66,77,88",
                "power_per_mode": "1,2,3,4,5,6,7,8",
                "heating_power": 900,
                "house_area": 0.0,
                "house_volume": 0.0,
                "isolation_factor": 0.3,
            },
        )

    await save_options("ac")
    assert registry.async_get(entity_ids[0]).hidden_by is er.RegistryEntryHider.INTEGRATION

    registry.async_update_entity(entity_ids[0], hidden_by=None)  # user unhides
    await save_options("ac")
    assert registry.async_get(entity_ids[0]).hidden_by is None
    assert registry.async_get(entity_ids[1]).hidden_by is er.RegistryEntryHider.INTEGRATION

    await save_options("dc")
    assert all(registry.async_get(e).hidden_by is None for e in entity_ids)
