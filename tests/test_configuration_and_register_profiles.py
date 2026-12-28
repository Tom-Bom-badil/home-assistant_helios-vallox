"""Regression tests for the config/option flows and DIGIT register profiles.

Run in an environment with Home Assistant Core, serialx, pytest and
pytest-asyncio. The HA flow manager and selectors are real; hardware access
and the actual integration setup/reload are mocked.
"""

import copy
import json
from pathlib import Path
from types import MappingProxyType
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import pytest_asyncio
from homeassistant import loader
from homeassistant.config_entries import ConfigEntries, ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import (
    config_validation as cv,
    device_registry,
    entity_registry,
    issue_registry,
    translation,
)

from custom_components.helios_vallox_ventilation import (
    CONFIG_SCHEMA,
    async_migrate_entry,
    async_setup,
    config_flow as cf,
)
from custom_components.helios_vallox_ventilation.api import HeliosBase
from custom_components.helios_vallox_ventilation.constants import (
    CONF_REGISTER_SET,
    CUSTOM_MODEL,
    DEVICE_PRESETS,
    DOMAIN,
    NTC5K_TEMPERATURES_PRECISE,
    REGISTER_SET_ALTERNATIVE_TEMPERATURE_REGISTERS as ALTERNATIVE,
    REGISTER_SET_DEFAULT as DEFAULT,
    REGISTERS_AND_COILS,
)
from custom_components.helios_vallox_ventilation.device_info import build_device_info
from custom_components.helios_vallox_ventilation.helpers.connection import (
    effective_connection,
)
from custom_components.helios_vallox_ventilation.sensor import HeliosConfigurationSensor

BASE_MODEL = "Helios EC300 Pro"
AC_MODEL = "Vallox Digit SE (AC motors)"
GENERAL = {
    "device_model": BASE_MODEL,
    CONF_REGISTER_SET: DEFAULT,
}
HOUSE = {
    "house_area": 143,
    "house_volume": 384,
    "isolation_factor": 0.3,
}
DETAILS = {
    "airflow_per_mode": "101,102,103,104,105,106,107,108",
    "power_per_mode": "21,22,23,24,25,26,27,28",
    "ac_motors": False,
    "heating_power": 777,
}


@pytest_asyncio.fixture
async def ha(tmp_path):
    """Minimal real Core backend, without starting/polling a physical KWL."""
    hass = HomeAssistant(str(tmp_path))
    loader.async_setup(hass)
    hass.data[loader.DATA_COMPONENTS][f"{DOMAIN}.config_flow"] = cf
    hass.config_entries = ConfigEntries(hass, {})
    await hass.config_entries.async_initialize()
    device_registry.async_setup(hass)
    await device_registry.async_load(hass)
    await entity_registry.async_load(hass)
    await issue_registry.async_load(hass)

    with (
        patch.object(hass.config_entries, "async_setup", AsyncMock(return_value=True)),
        patch.object(hass.config_entries, "async_schedule_reload") as reload,
        patch.object(cf, "_async_can_connect", AsyncMock(return_value=True)) as probe,
    ):
        try:
            yield hass, probe, reload
        finally:
            await hass.async_stop(force=True)


async def add_entry(
    hass,
    *,
    data=None,
    options=None,
    version=2,
    minor=2,
    unique_id="old:5000",
    title="Ventilation",
):
    entry = ConfigEntry(
        domain=DOMAIN,
        version=version,
        minor_version=minor,
        title=title,
        data=data
        if data is not None
        else {
            **GENERAL,
            **HOUSE,
            **DETAILS,
            "airflow_per_mode": "0," + DETAILS["airflow_per_mode"],
            "power_per_mode": "0," + DETAILS["power_per_mode"],
            "max_airflow": 108,
            "max_power": 28,
            "connection": "socket://old:5000",
            "entity_prefix": title,
        },
        options=options or {},
        source="user",
        unique_id=unique_id,
        discovery_keys=MappingProxyType({}),
        subentries_data=(),
    )
    await hass.config_entries.async_add(entry)
    return entry


@pytest.mark.asyncio
async def test_initial_setup(ha):
    hass, probe, _ = ha
    flows = hass.config_entries.flow
    result = await flows.async_init(DOMAIN, context={"source": "user"})
    assert result["step_id"] == "user"
    result = await flows.async_configure(
        result["flow_id"], {"connection": "socket://new:5000"}
    )
    assert result["step_id"] == "model"
    assert result["data_schema"]({})[CONF_REGISTER_SET] == DEFAULT
    assert set(result["data_schema"]({})) == {*GENERAL, "entity_prefix"}

    result = await flows.async_configure(
        result["flow_id"],
        {
            **GENERAL,
            "entity_prefix": "Ventilation",
            "device_model": AC_MODEL,
            CONF_REGISTER_SET: ALTERNATIVE,
        },
    )
    assert result["step_id"] == "details"
    assert result["description_placeholders"] == {"model": AC_MODEL}
    defaults = result["data_schema"]({})
    assert defaults["ac_motors"] is True
    assert defaults["airflow_per_mode"] == DEVICE_PRESETS[AC_MODEL]["airflow_per_mode"]

    invalid = {**defaults, "airflow_per_mode": "1,2", "heating_power": 123}
    result = await flows.async_configure(result["flow_id"], invalid)
    assert result["errors"]["airflow_per_mode"] == "invalid_csv_count"
    assert result["data_schema"]({})["heating_power"] == 123
    result = await flows.async_configure(
        result["flow_id"], {**defaults, "heating_power": 123}
    )
    assert result["step_id"] == "house"
    assert result["last_step"]
    assert result["data_schema"]({}) == {
        "house_area": 0,
        "house_volume": 0,
        "isolation_factor": 0.3,
    }
    assert not hass.config_entries.async_entries(DOMAIN)
    result = await flows.async_configure(result["flow_id"], HOUSE)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    entry = result["result"]
    assert entry.version == entry.minor_version == 2
    assert entry.data["device_model"] == AC_MODEL
    assert entry.data[CONF_REGISTER_SET] == ALTERNATIVE
    assert entry.data["airflow_per_mode"] == "0," + defaults["airflow_per_mode"]
    assert entry.data["max_airflow"] == 414
    assert entry.data["max_power"] == 305
    assert entry.data["heating_power"] == 123
    assert {key: entry.data[key] for key in HOUSE} == HOUSE
    assert entry.unique_id == "new:5000"
    probe.assert_awaited_once()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "model, expected_preset",
    [
        (BASE_MODEL, False),
        (CUSTOM_MODEL, False),
        (AC_MODEL, True),
    ],
)
async def test_options_presets_and_persistence(ha, model, expected_preset):
    hass, probe, reload = ha
    entry = await add_entry(hass, options={"unrelated": "keep"})
    original_data = dict(entry.data)
    flows = hass.config_entries.options
    result = await flows.async_init(entry.entry_id)
    assert result["step_id"] == "init"
    general = result["data_schema"]({})
    assert general == GENERAL
    result = await flows.async_configure(
        result["flow_id"],
        {
            **general,
            "device_model": model,
            CONF_REGISTER_SET: ALTERNATIVE,
        },
    )
    assert result["step_id"] == "details"
    assert result["description_placeholders"] == {"model": model}
    values = result["data_schema"]({})
    for field in DETAILS:
        expected = DEVICE_PRESETS[model][field] if expected_preset else DETAILS[field]
        assert values[field] == expected
    assert dict(entry.data) == original_data
    assert dict(entry.options) == {"unrelated": "keep"}

    result = await flows.async_configure(
        result["flow_id"],
        {
            **values,
            "power_per_mode": "not,valid,1,2,3,4,5,6",
        },
    )
    assert result["errors"]["power_per_mode"] == "invalid_csv_values"
    assert dict(entry.options) == {"unrelated": "keep"}

    result = await flows.async_configure(result["flow_id"], values)
    assert result["step_id"] == "house"
    assert result["last_step"]
    assert result["data_schema"]({}) == HOUSE
    assert dict(entry.options) == {"unrelated": "keep"}
    reload.assert_not_called()
    result = await flows.async_configure(
        result["flow_id"], {**HOUSE, "house_area": 144}
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options["device_model"] == model
    assert entry.options[CONF_REGISTER_SET] == ALTERNATIVE
    assert entry.options["unrelated"] == "keep"
    assert "connection" not in entry.options
    assert entry.options["house_area"] == 144
    assert entry.options["airflow_per_mode"] == "0," + values["airflow_per_mode"]
    assert entry.options["max_airflow"] == max(
        map(int, values["airflow_per_mode"].split(","))
    )
    assert dict(entry.data) == original_data
    assert build_device_info(entry)["model"] == model
    attrs = HeliosConfigurationSensor(entry).extra_state_attributes
    assert attrs["device_model"] == model
    assert attrs["register_set"] == ALTERNATIVE
    assert attrs["airflow_per_mode"][-8:] == list(
        map(int, values["airflow_per_mode"].split(","))
    )
    probe.assert_not_awaited()
    reload.assert_called_once_with(entry.entry_id)

    # Re-opening reflects the model/profile just saved, not the setup-time choice.
    reopened = await flows.async_init(entry.entry_id)
    assert reopened["data_schema"]({})["device_model"] == model
    assert reopened["data_schema"]({})[CONF_REGISTER_SET] == ALTERNATIVE


@pytest.mark.asyncio
async def test_options_prefers_existing_overrides(ha):
    hass, probe, _ = ha
    entry = await add_entry(
        hass,
        options={
            "device_model": AC_MODEL,
            "airflow_per_mode": "0,1,2,3,4,5,6,7,8",
            "power_per_mode": "0,11,12,13,14,15,16,17,18",
            "heating_power": 543,
            "ac_motors": True,
        },
    )
    flows = hass.config_entries.options
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(result["flow_id"], result["data_schema"]({}))
    values = result["data_schema"]({})
    assert values["airflow_per_mode"] == "1,2,3,4,5,6,7,8"
    assert values["power_per_mode"] == "11,12,13,14,15,16,17,18"
    assert values["heating_power"] == 543
    assert values["ac_motors"] is True
    result = await flows.async_configure(result["flow_id"], values)
    assert result["data_schema"]({}) == HOUSE
    probe.assert_not_awaited()


@pytest.mark.asyncio
async def test_reconfigure_changes_only_connection(ha):
    hass, probe, reload = ha
    entry = await add_entry(
        hass,
        options={
            "connection": "socket://actual:5000",
            "device_model": AC_MODEL,
            CONF_REGISTER_SET: ALTERNATIVE,
            "unrelated": "keep",
        },
    )
    initial_data = dict(entry.data)
    initial_options = dict(entry.options)
    entry_id = entry.entry_id
    flows = hass.config_entries.flow
    result = await flows.async_init(
        DOMAIN,
        context={
            "source": "reconfigure",
            "entry_id": entry_id,
        },
    )
    assert result["step_id"] == "reconfigure"
    field = next(iter(result["data_schema"].schema))
    assert field.description["suggested_value"] == "socket://actual:5000"

    result = await flows.async_configure(result["flow_id"], {"connection": "bad"})
    assert result["errors"]["connection"] == "invalid_connection"
    probe.assert_not_awaited()
    result = await flows.async_configure(
        result["flow_id"], {"connection": "/dev/ttyUSB0"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.entry_id == entry_id
    assert entry.unique_id == "/dev/ttyUSB0"
    assert dict(entry.data) == {**initial_data, "connection": "/dev/ttyUSB0"}
    initial_options.pop("connection")
    assert dict(entry.options) == initial_options
    probe.assert_awaited_once_with(hass, "/dev/ttyUSB0")
    reload.assert_called_once_with(entry_id)


@pytest.mark.asyncio
async def test_reconfigure_detects_legacy_duplicate_and_probe_failure(ha):
    hass, probe, reload = ha
    entry = await add_entry(hass)
    await add_entry(
        hass,
        data={"connection": "socket://some-old:5000"},
        options={"connection": "socket://occupied:5000"},
        unique_id="some-old:5000",
        title="Other",
    )
    flows = hass.config_entries.flow
    r = await flows.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    r = await flows.async_configure(
        r["flow_id"], {"connection": "socket://occupied:5000"}
    )
    assert r["errors"]["connection"] == "connection_in_use"
    probe.assert_not_awaited()
    probe.return_value = False
    r = await flows.async_configure(r["flow_id"], {"connection": "socket://new:5000"})
    assert r["errors"]["base"] == "cannot_connect"
    assert entry.unique_id == "old:5000"
    assert entry.data["connection"] == "socket://old:5000"
    reload.assert_not_called()


@pytest.mark.asyncio
async def test_reconfigure_current_target_does_not_open_busy_serial_port(ha):
    hass, probe, reload = ha
    entry = await add_entry(
        hass, data={"connection": "/dev/ttyUSB0"}, unique_id="/dev/ttyUSB0"
    )
    flows = hass.config_entries.flow
    r = await flows.async_init(
        DOMAIN, context={"source": "reconfigure", "entry_id": entry.entry_id}
    )
    r = await flows.async_configure(r["flow_id"], {"connection": "/dev/ttyUSB0"})
    assert r["reason"] == "reconfigure_successful"
    probe.assert_not_awaited()
    reload.assert_called_once_with(entry.entry_id)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "version, data, options, expected",
    [
        (
            1,
            {"ip_address": "192.168.1.1", "port": 5000},
            {},
            "socket://192.168.1.1:5000",
        ),
        (
            1,
            {"ip_address": "192.168.1.1", "port": 5000},
            {"ip_address": "192.168.1.2"},
            "socket://192.168.1.2:5000",
        ),
        (
            1,
            {"ip_address": "2001:db8::1", "port": 5000},
            {"port": 5001},
            "socket://[2001:db8::1]:5001",
        ),
        (
            2,
            {"connection": "socket://old:5000"},
            {"connection": "/dev/ttyUSB0"},
            "/dev/ttyUSB0",
        ),
        (
            2,
            {"connection": "esphome-hass://esphome/abc?port_name=UART"},
            {},
            "esphome-hass://esphome/abc?port_name=UART",
        ),
    ],
)
async def test_migration_preserves_effective_connection_and_options(
    ha, version, data, options, expected
):
    hass, probe, _ = ha
    data = {**GENERAL, **HOUSE, **DETAILS, **data}
    options = {**options, "heating_power": 123, "unrelated": True}
    entry = await add_entry(hass, data=data, options=options, version=version, minor=1)
    assert effective_connection(data, options) == expected
    assert await async_migrate_entry(hass, entry)
    assert entry.version == entry.minor_version == 2
    assert entry.data["connection"] == expected
    assert entry.unique_id == cf._connection_unique_id(expected)
    assert entry.options == {"heating_power": 123, "unrelated": True}
    for key, value in data.items():
        if key not in {"ip_address", "port", "connection"}:
            assert entry.data[key] == value
    snapshot = (dict(entry.data), dict(entry.options), entry.unique_id)
    assert await async_migrate_entry(hass, entry)
    assert (dict(entry.data), dict(entry.options), entry.unique_id) == snapshot
    probe.assert_not_awaited()


@pytest.mark.asyncio
async def test_migration_defaults_and_identity_conflict(ha):
    hass, _, _ = ha
    await add_entry(
        hass, data={"connection": "socket://used:5000"}, unique_id="used:5000"
    )
    entry = await add_entry(
        hass,
        data={"connection": "socket://old:5000"},
        options={"connection": "socket://used:5000"},
        unique_id="old:5000",
        minor=1,
    )
    assert await async_migrate_entry(hass, entry)
    assert entry.unique_id == "old:5000"  # Never duplicate another unique_id.
    assert entry.data["connection"] == "socket://used:5000"
    assert entry.data[CONF_REGISTER_SET] == DEFAULT
    assert "connection" not in entry.options


@pytest.mark.asyncio
async def test_initial_duplicate_connection_detected_before_opening(ha):
    hass, probe, _ = ha
    await add_entry(hass, options={"connection": "socket://other:5000"})
    flows = hass.config_entries.flow
    r = await flows.async_init(DOMAIN, context={"source": "user"})
    r = await flows.async_configure(r["flow_id"], {"connection": "socket://other:5000"})
    assert r["reason"] == "already_configured"
    probe.assert_not_awaited()


@pytest.mark.parametrize(
    "register_set, expected",
    [
        (DEFAULT, (0x32, 0x35, 0x34, 0x33)),
        (ALTERNATIVE, (0x58, 0x5B, 0x5A, 0x5C)),
        ("unknown", (0x32, 0x35, 0x34, 0x33)),
    ],
)
def test_register_mapping_and_reads(register_set, expected):
    original = copy.deepcopy(REGISTERS_AND_COILS)
    api = HeliosBase(config_data={CONF_REGISTER_SET: register_set})
    default_api = HeliosBase()
    assert default_api._registers_and_coils == original
    keys = (
        "temperature_outdoor_air",
        "temperature_supply_air",
        "temperature_extract_air",
        "temperature_exhaust_air",
    )
    assert len(api._registers_and_coils) == len(original)
    assert set(api._registers_and_coils) == set(original)

    api._connect = MagicMock(return_value=True)
    api._disconnect = MagicMock()
    api._sendTelegram = MagicMock(return_value=True)
    api._receiveTelegram = MagicMock(return_value=160)
    for name, address in zip(keys, expected, strict=True):
        assert api.readSingleValue(name) == {name: NTC5K_TEMPERATURES_PRECISE[160]}
        assert api._sendTelegram.call_args.args[2:] == (0, address)
        assert api._receiveTelegram.call_args.args[2] == address
        assert api._registers_and_coils[name] == {**original[name], "varid": address}
        assert not api._validateBeforeWrite(name, 20)
    # The complete poll uses precisely the mapped addresses, without extra reads.
    api._sendTelegram.reset_mock()
    api._receiveTelegram.reset_mock()
    api.readAllValues()
    addresses = {call.args[3] for call in api._sendTelegram.call_args_list}
    assert addresses == {item["varid"] for item in api._registers_and_coils.values()}
    assert api._sendTelegram.call_count == len(addresses)

    assert (
        api._registers_and_coils["post_heating_setpoint"]
        == original["post_heating_setpoint"]
    )
    assert api._registers_and_coils["fanspeed"] == original["fanspeed"]
    assert api.normalizeWriteValue("powerstate", 1) is True
    assert api.normalizeWriteValue("powerstate", "off") is False
    for name in set(original) - set(keys):
        assert api._registers_and_coils[name] == original[name]

    # Even accidental changes to an instance's nested map cannot leak.
    api._registers_and_coils[keys[0]]["varid"] = 0x00
    assert REGISTERS_AND_COILS == original
    assert default_api._registers_and_coils == original
    assert (
        HeliosBase(config_data={CONF_REGISTER_SET: register_set})._registers_and_coils[
            keys[0]
        ]["varid"]
        == expected[0]
    )


def test_translations_match_schemas():
    component = Path(cf.__file__).parent
    strings = json.loads((component / "strings.json").read_text())
    for path in sorted((component / "translations").glob("*.json")):
        d = json.loads(path.read_text())
        for flow_name in ("config", "options"):
            assert d[flow_name]["step"].keys() == strings[flow_name]["step"].keys()
            assert d[flow_name]["error"].keys() == strings[flow_name]["error"].keys()
            for step_name, step in d[flow_name]["step"].items():
                assert (
                    step["data"].keys()
                    == strings[flow_name]["step"][step_name]["data"].keys()
                )
                assert step["data_description"].keys() == step["data"].keys()
            desc = d[flow_name]["step"]["details"]["description"]
            assert "  \n{model}" in desc
            assert cv.string_with_no_html(desc) == desc
        assert d["selector"]["register_set"]["options"].keys() == {DEFAULT, ALTERNATIVE}
    assert json.loads((component / "translations/en.json").read_text()) == strings


@pytest.mark.asyncio
async def test_core_loads_localized_selector_and_details_description(ha):
    hass, _, _ = ha
    for language in ("en", "de", "fi"):
        options = await translation.async_get_translations(
            hass, language, "options", {DOMAIN}
        )
        labels = await translation.async_get_translations(
            hass, language, "selector", {DOMAIN}
        )
        description = options[f"component.{DOMAIN}.options.step.details.description"]
        assert "  \n{model}" in description
        assert cv.string_with_no_html(description) == description
        assert labels[f"component.{DOMAIN}.selector.register_set.options.{ALTERNATIVE}"]


@pytest.mark.asyncio
async def test_migration_with_missing_connection_does_not_overwrite_data(ha):
    hass, _, _ = ha
    entry = await add_entry(
        hass,
        data={"entity_prefix": "Ventilation"},
        options={"heating_power": 15},
        version=2,
        minor=1,
    )
    assert not await async_migrate_entry(hass, entry)
    assert entry.minor_version == 1
    assert dict(entry.data) == {"entity_prefix": "Ventilation"}
    assert dict(entry.options) == {"heating_power": 15}


@pytest.mark.asyncio
async def test_options_house_defaults_and_cancellation(ha):
    hass, probe, reload = ha
    entry = await add_entry(hass, options={"house_volume": 456})
    flows = hass.config_entries.options
    result = await flows.async_init(entry.entry_id)
    result = await flows.async_configure(result["flow_id"], result["data_schema"]({}))
    result = await flows.async_configure(result["flow_id"], result["data_schema"]({}))
    assert result["step_id"] == "house"
    assert result["data_schema"]({}) == {**HOUSE, "house_volume": 456}
    flows.async_abort(result["flow_id"])
    assert dict(entry.options) == {"house_volume": 456}
    probe.assert_not_awaited()
    reload.assert_not_called()


@pytest.mark.asyncio
async def test_prefix_conflict_on_final_page_preserves_pending_values(ha):
    hass, _, _ = ha
    flows = hass.config_entries.flow
    result = await flows.async_init(DOMAIN, context={"source": "user"})
    result = await flows.async_configure(
        result["flow_id"], {"connection": "socket://new:5000"}
    )
    result = await flows.async_configure(
        result["flow_id"], {**GENERAL, "entity_prefix": "Ventilation"}
    )
    result = await flows.async_configure(result["flow_id"], DETAILS)
    assert result["step_id"] == "house"
    await add_entry(hass, title="Ventilation")
    result = await flows.async_configure(result["flow_id"], HOUSE)
    assert result["step_id"] == "model"
    assert result["errors"]["base"] == "entity_prefix_in_use"
    result = await flows.async_configure(
        result["flow_id"], {**GENERAL, "entity_prefix": "Second"}
    )
    assert result["data_schema"]({}) == DETAILS
    result = await flows.async_configure(result["flow_id"], DETAILS)
    assert result["data_schema"]({}) == HOUSE
    result = await flows.async_configure(result["flow_id"], HOUSE)
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["result"].title == "Second"


@pytest.mark.parametrize("legacy", [None, {}, {"device": {"ip_address": "192.0.2.1"}}])
def test_legacy_config_schema_preserves_yaml_for_migration_notice(legacy):
    config = {DOMAIN: legacy, "homeassistant": {}}
    assert CONFIG_SCHEMA(config) == config
    assert CONFIG_SCHEMA({"homeassistant": {}}) == {"homeassistant": {}}


@pytest.mark.asyncio
async def test_legacy_yaml_still_creates_migration_notice(ha):
    hass, _, _ = ha
    with patch(
        "custom_components.helios_vallox_ventilation.persistent_notification.async_create"
    ) as notify:
        assert await async_setup(hass, CONFIG_SCHEMA({"homeassistant": {}}))
        notify.assert_not_called()
        assert await async_setup(hass, CONFIG_SCHEMA({DOMAIN: {"legacy": True}}))
        notify.assert_called_once()
        assert notify.call_args.kwargs["notification_id"] == f"{DOMAIN}_legacy_yaml"
