"""HA-side coordinator, entities and dashboard regressions (no hardware)."""

from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, call

import pytest
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.helios_vallox_ventilation import (
    number,
    select,
    sensor,
)
from custom_components.helios_vallox_ventilation.api import HeliosBase
from custom_components.helios_vallox_ventilation.coordinator import HeliosCoordinator
from custom_components.helios_vallox_ventilation.device_info import (
    build_device_info,
    build_entity_id,
)
from custom_components.helios_vallox_ventilation.fan import HeliosValloxFan
from custom_components.helios_vallox_ventilation.helpers import softboost


@pytest.fixture
def coordinator():
    instance = HeliosCoordinator.__new__(HeliosCoordinator)
    instance._helios = HeliosBase(
        config_data={
            "airflow_per_mode": "0,25,50,75,100,125,150,175,200",
            "power_per_mode": "0,25,50,75,100,125,150,175,200",
        }
    )
    instance._coordinator = Mock()
    instance._coordinator.data = {
        "powerstate": True,
        "fanspeed": 4,
        "input_fan_off": False,
        "output_fan_off": False,
        "input_fan_percent": 100,
        "output_fan_percent": 100,
    }
    instance._config_entry = SimpleNamespace(title="Test ventilation")
    instance._hass = Mock()

    def schedule(callback, *args):
        callback(*args)

    instance._hass.loop.call_soon_threadsafe.side_effect = schedule
    instance._capabilities = {"rh": False, "co2": False}
    return instance


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({}, {"co2": False, "rh": False}),
        ({"rh_sensor1_raw": 0, "rh_sensor2_raw": 50}, {"co2": False, "rh": False}),
        ({"rh_sensor1_raw": 51}, {"co2": False, "rh": True}),
        (
            {"rh_sensor2_raw": 255, "co2_sensor5_present": True},
            {"co2": True, "rh": True},
        ),
        (
            {"co2_sensor1_present": True, "rh_sensor2_raw": None},
            {"co2": True, "rh": False},
        ),
    ],
)
def test_sensor_capability_detection(data, expected):
    assert HeliosCoordinator._detect_capabilities(data) == expected


def test_entity_filtering_respects_capabilities(coordinator):
    assert not sensor._should_create_sensor(coordinator, "co2_concentration")
    assert not sensor._should_create_sensor(coordinator, "rh_sensor1")
    assert not number._should_create_number(coordinator, "co2_setting_value")
    assert not number._should_create_number(coordinator, "basic_humidity_level")
    assert not select._should_create_select(coordinator, "humidity_control_mode")
    assert sensor._should_create_sensor(coordinator, "temperature_outdoor_air")
    coordinator._capabilities = {"rh": True, "co2": True}
    assert sensor._should_create_sensor(coordinator, "co2_concentration")
    assert sensor._should_create_sensor(coordinator, "rh_sensor1")
    assert number._should_create_number(coordinator, "co2_setting_value")
    assert number._should_create_number(coordinator, "basic_humidity_level")
    assert select._should_create_select(coordinator, "humidity_control_mode")
    assert not sensor._should_create_sensor(coordinator, "rh_sensor1_raw")


def test_write_recalculates_derived_values_without_polling(coordinator):
    coordinator._helios.writeValue = Mock(return_value=True)
    coordinator._helios.readAllValues = Mock()
    assert coordinator.write_value("powerstate", 0)
    updated = coordinator.coordinator.async_set_updated_data.call_args.args[0]
    assert updated["powerstate"] is False
    assert updated["effective_fanspeed"] == 0
    assert updated["effective_airflow"] == 0
    assert updated["electrical_power"] == 0
    assert coordinator.coordinator.data["powerstate"] is True
    coordinator._helios.readAllValues.assert_not_called()


def test_failed_write_does_not_publish(coordinator):
    coordinator._helios.writeValue = Mock(return_value=False)
    assert not coordinator.write_value("fanspeed", 8)
    coordinator.coordinator.async_set_updated_data.assert_not_called()


@pytest.mark.parametrize(
    ("value", "normalized"), [(1230, 1250), (250, 500), (2400, 2000)]
)
def test_split_co2_setpoint_lower_byte_first(coordinator, value, normalized):
    coordinator._helios.writeValue = Mock(return_value=True)
    assert coordinator.write_value("co2_setting_value", value)
    assert coordinator._helios.writeValue.call_args_list == [
        call("co2_setting_lower_byte", normalized % 256, 0, 255),
        call("co2_setting_upper_byte", normalized // 256, 0, 255),
    ]
    assert (
        coordinator.coordinator.async_set_updated_data.call_args.args[0][
            "co2_setting_value"
        ]
        == normalized
    )


@pytest.mark.asyncio
async def test_empty_poll_is_failure(coordinator):
    coordinator._hass.async_add_executor_job = AsyncMock(return_value={})
    with pytest.raises(UpdateFailed):
        await coordinator._async_update_data()


@pytest.mark.asyncio
async def test_successful_poll_updates_capabilities(coordinator):
    readings = {"rh_sensor2_raw": 128, "co2_sensor1_present": True}
    coordinator._hass.async_add_executor_job = AsyncMock(return_value=readings)
    assert await coordinator._async_update_data() == readings
    assert coordinator.has_capability("co2") and coordinator.has_capability("rh")


@pytest.mark.parametrize(
    ("percentage", "level"), [(1, 1), (12, 1), (13, 2), (50, 4), (99, 8), (100, 8)]
)
def test_fan_percentage_conversion(percentage, level):
    assert HeliosValloxFan._percentage_to_fanspeed(percentage) == level


def test_entity_identity_is_independent_of_model_and_connection():
    entry = SimpleNamespace(
        entry_id="entry123",
        data={"entity_prefix": "KWL Oben", "device_model": "Old"},
        options={},
    )
    expected_id = "sensor.kwl_oben_temperature_outdoor_air"
    assert build_entity_id("sensor", entry, "temperature_outdoor_air") == expected_id
    before = build_device_info(entry)["identifiers"]
    entry.options = {"device_model": "New", "connection": "/dev/ttyUSB0"}
    assert build_device_info(entry)["model"] == "New"
    assert build_device_info(entry)["identifiers"] == before
    assert build_entity_id("sensor", entry, "temperature_outdoor_air") == expected_id


@pytest.fixture
def boost(monkeypatch, coordinator):
    monkeypatch.setattr(softboost, "Store", Mock())
    monkeypatch.setattr(
        softboost, "async_call_later", Mock(side_effect=lambda *_: Mock())
    )
    clock = Mock(return_value=1000.0)
    monkeypatch.setattr(softboost, "_now_ts", clock)
    controller = softboost.SoftBoostController(Mock(), "test-entry", coordinator)
    controller._async_write_value = AsyncMock(return_value=True)
    controller.async_save = AsyncMock()
    yield controller, clock, coordinator
    controller.async_unload()


@pytest.mark.asyncio
async def test_softboost_start_then_restore(boost):
    controller, clock, _ = boost
    controller.state.level = 7
    controller.state.duration_seconds = 900
    assert await controller.async_start()
    assert controller.is_active
    assert controller.state.original_fanspeed == 4
    assert controller.state.end_at_ts == 1900
    controller._async_write_value.assert_awaited_once_with("fanspeed", 7, 1, 8)
    clock.return_value = 1060
    assert controller.remaining_seconds == 840
    await controller.async_stop()
    assert controller._async_write_value.await_args_list == [
        call("fanspeed", 7, 1, 8),
        call("fanspeed", 4, 1, 8),
        call("output_fan_off", 0, 0, 1),
    ]
    assert not controller.is_active
    assert controller.state.level == 7
    assert controller.remaining_seconds == 0


@pytest.mark.asyncio
async def test_softboost_expired_during_restart_does_not_restore_old_speed(boost):
    controller, clock, _ = boost
    controller.prepare_start_state(
        original_fanspeed=3, level=8, duration_seconds=900, fireplace_mode=True
    )
    clock.return_value = 2000
    await controller.async_restore_after_startup()
    controller._async_write_value.assert_awaited_once_with("output_fan_off", 0, 0, 1)
    assert not controller.is_active
    controller.async_save.assert_awaited_once()


@pytest.mark.asyncio
async def test_softboost_manual_override_preserves_new_speed(boost):
    controller, _, coordinator = boost
    await controller.async_start()
    coordinator.coordinator.data["fanspeed"] = 5
    assert controller._was_overridden()
    controller._async_write_value.reset_mock()
    await controller.async_stop(restore_fanspeed=False)
    controller._async_write_value.assert_awaited_once_with("output_fan_off", 0, 0, 1)
    assert not controller.is_active


@pytest.mark.asyncio
async def test_softboost_fireplace_failed_start_restores_output_fan(boost):
    controller, _, _ = boost
    controller.state.fireplace_mode = True
    controller._async_write_value.side_effect = [True, False, True]
    assert not await controller.async_start()
    assert controller._async_write_value.await_args_list == [
        call("output_fan_off", 1, 0, 1),
        call("fanspeed", 8, 1, 8),
        call("output_fan_off", 0, 0, 1),
    ]
    assert not controller.is_active
    controller.async_save.assert_not_awaited()


def test_softboost_persistence_round_trip():
    original = softboost.SoftBoostState(
        active=True,
        original_fanspeed=3,
        level=7,
        duration_seconds=900,
        started_at_ts=1000,
        end_at_ts=1900,
        fireplace_mode=True,
        fireplace_restore_at_ts=1895,
    )
    assert softboost.SoftBoostState.from_dict(original.as_dict()) == original


@pytest.mark.asyncio
async def test_softboost_fireplace_auto_restore_keeps_boost_active(boost):
    controller, clock, _ = boost
    controller.state.fireplace_mode = True
    assert await controller.async_start()
    assert controller._async_write_value.await_args_list == [
        call("output_fan_off", 1, 0, 1),
        call("fanspeed", 8, 1, 8),
    ]
    assert controller.state.fireplace_restore_at_ts == 1895
    clock.return_value = 1895
    controller._async_write_value.reset_mock()
    await controller._async_handle_fireplace_restore()
    controller._async_write_value.assert_awaited_once_with("output_fan_off", 0, 0, 1)
    assert controller.is_active
    assert controller.state.fireplace_restore_at_ts is None
