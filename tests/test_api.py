"""Hardware-independent DIGIT regressions, using the standalone API entry point."""

import importlib
from pathlib import Path
from unittest.mock import Mock, call

import pytest

COMPONENT = (
    Path(__file__).resolve().parents[1] / "custom_components/helios_vallox_ventilation"
)


@pytest.fixture
def api_module(monkeypatch):
    # Exercise the supported HA-independent import path used by api.py CLI.
    monkeypatch.syspath_prepend(str(COMPONENT))
    module = importlib.import_module("api")
    # Any test that needs serialization supplies a mock, never a real adapter.
    monkeypatch.setattr(
        module.serialx,
        "serial_for_url",
        Mock(side_effect=AssertionError("real transport")),
    )
    monkeypatch.setattr(module, "time", Mock(wraps=module.time))
    module.time.sleep = Mock()
    return module


@pytest.fixture
def api(api_module):
    return api_module.HeliosBase()


@pytest.mark.parametrize(
    ("level", "raw"),
    [(1, 1), (2, 3), (3, 7), (4, 15), (5, 31), (6, 63), (7, 127), (8, 255)],
)
def test_fanspeed_round_trip(api, level, raw):
    assert api._convertFromRaw("fanspeed", raw) == level
    assert api._convertToRaw("fanspeed", level, None) == raw


def test_temperature_and_hysteresis(api):
    assert api._convertFromRaw("temperature_outdoor_air", 0) == -74
    assert api._convertFromRaw("temperature_outdoor_air", 255) == 100
    raw = api._convertToRaw("post_heating_setpoint", 20, None)
    assert api._convertFromRaw("post_heating_setpoint", raw) == 20
    assert api._convertToRaw("defrost_hysteresis", 6, None) == 18
    assert api._convertFromRaw("defrost_hysteresis", 18) == 6


def test_bit_conversion_preserves_other_indicators(api):
    assert api._convertToRaw("powerstate", True, 0xAA) == 0xAB
    assert api._convertToRaw("powerstate", "off", 0xAB) == 0xAA
    assert api._convertFromRaw("powerstate", 0xAB) is True
    assert api._convertFromRaw("powerstate", 0xAA) is False


@pytest.mark.parametrize(
    ("key", "value", "minimum", "maximum"),
    [
        ("temperature_outdoor_air", 20, None, None),
        ("unknown", 1, None, None),
        ("fanspeed", 9, 1, 8),
        ("fanspeed", 0, 1, 8),
        ("fanspeed", 1.5, 1, 8),
        ("powerstate", "invalid", None, None),
    ],
)
def test_invalid_writes_never_send(api, key, value, minimum, maximum):
    api._connect = Mock(return_value=True)
    api._disconnect = Mock()
    api._sendTelegram = Mock()
    assert not api.writeValue(key, value, minimum, maximum)
    api._sendTelegram.assert_not_called()
    api._disconnect.assert_called_once()
    assert not api._lock.locked()


def test_register_06_is_never_written(api):
    api._registers_and_coils["unsafe"] = {"varid": 0x06, "type": "dec", "write": True}
    assert not api._validateBeforeWrite("unsafe", 1)


def test_partial_transport_writes_keep_exact_frame(api):
    received = bytearray()

    def write(data, *, timeout):
        assert timeout > 0
        length = min(2, len(data))
        received.extend(data[:length])
        return length

    api._serial = Mock()
    api._serial.write.side_effect = write
    api._syncWithRS485 = Mock(return_value=True)
    assert api._sendTelegram(0x2E, 0x11, 0, 0x29, repeat_checksum=True)
    assert received == bytes([0x01, 0x2E, 0x11, 0x00, 0x29, 0x69, 0x69])
    assert api._serial.write.call_count == 4


def test_receive_ignores_invalid_checksum_and_other_register(api):
    incoming = iter(
        bytes(
            [
                0x00,
                0xFF,
                0x01,
                0x11,
                0x2E,
                0x29,
                0x07,
                0x00,
                0x01,
                0x11,
                0x2E,
                0x30,
                0x07,
                0x77,
                0x01,
                0x11,
                0x2E,
                0x29,
                0x07,
                0x70,
            ]
        )
    )

    def readinto(buffer, *, timeout):
        buffer[0] = next(incoming)
        return 1

    api._serial = Mock()
    api._serial.readinto.side_effect = readinto
    assert api._receiveTelegram(0x11, 0x2E, 0x29) == 7


def test_busy_bus_never_writes(api_module, api):
    api._serial = Mock()
    api._syncWithRS485 = Mock(return_value=False)
    assert not api._sendTelegram(0x2E, 0x11, 0, 0x29)
    assert api._syncWithRS485.call_count == api_module.RS485_SEND_SLOT_ATTEMPTS
    api._serial.write.assert_not_called()


def test_read_cache_only_reads_shared_register_once(api):
    api._sendTelegram = Mock(return_value=True)
    api._receiveTelegram = Mock(return_value=0x05)
    assert api._performRead("powerstate") is True
    assert api._performRead("co2_indicator") is False
    assert api._performRead("rh_indicator") is True
    api._sendTelegram.assert_called_once()
    api._receiveTelegram.assert_called_once()


def test_protocol_timeout_retries_then_next_register(api):
    api._sendTelegram = Mock(return_value=True)
    api._receiveTelegram = Mock(side_effect=[None] * 10 + [7])
    assert api._performRead("fanspeed") is None
    assert api._performRead("initial_fanspeed") == 3
    assert api._sendTelegram.call_count == 11


def test_transport_loss_aborts_full_read_and_releases_lock(api_module, api):
    api._connect = Mock(return_value=True)
    api._disconnect = Mock()
    api._sendTelegram = Mock(return_value=True)
    api._receiveTelegram = Mock(side_effect=api_module.TransportError("disconnected"))
    assert api.readAllValues() == {}
    api._sendTelegram.assert_called_once()
    api._disconnect.assert_called_once()
    assert not api._lock.locked()


def test_write_sequence_and_cache(api):
    api._connect = Mock(return_value=True)
    api._disconnect = Mock()
    api._cache[0xA3] = 0xAA
    api._sendTelegram = Mock(return_value=True)
    assert api.writeValue("powerstate", 1)
    assert api._sendTelegram.call_args_list == [
        call(0x2E, 0x20, 0xA3, 0xAB, repeat_checksum=False),
        call(0x2E, 0x10, 0xA3, 0xAB, repeat_checksum=False),
        call(0x2E, 0x11, 0xA3, 0xAB, repeat_checksum=True),
    ]
    assert api._cache[0xA3] == 0xAB
    assert api._all_values["powerstate"] is True


def test_failed_write_does_not_update_cache(api):
    api._connect = Mock(return_value=True)
    api._disconnect = Mock()
    api._cache[0xA3] = 0xAA
    api._sendTelegram = Mock(side_effect=[True, False])
    assert not api.writeValue("powerstate", 1)
    assert api._sendTelegram.call_count == 2
    assert api._cache[0xA3] == 0xAA
    assert "powerstate" not in api._all_values


def test_service_reset_preserves_other_bits(api):
    api._connect = Mock(return_value=True)
    api._disconnect = Mock()
    api._all_values["service_interval"] = 6
    api._cache[0xA3] = 0x95
    api._sendWriteSequence = Mock(return_value=True)
    assert api.resetServiceReminder()
    assert api._sendWriteSequence.call_args_list == [
        call("service_due_months", 0xAB, 6),
        call("reset_service_reminder", 0xA3, 0x15),
    ]
    assert api._cache[0xA3] == 0x15
    assert api._all_values["service_requested"] is False
    assert api._all_values["service_due_months"] == 6


@pytest.mark.parametrize(
    ("power", "input_off", "output_off", "ac", "expected"),
    [
        (True, False, False, False, (4, 50, 65, 75)),
        (True, False, False, True, (4, 100, 100, 75)),
        (False, False, False, False, (0, 0, 0, 0)),
        (True, True, True, False, (0, 0, 0, 0)),
        (True, False, True, False, (4, 0, 40, 75)),
        (True, True, False, True, (4, 0, 50, 75)),
        (None, False, False, False, (None, None, None, None)),
        (True, None, None, False, (None, None, None, None)),
    ],
)
def test_airflow_power_efficiency_and_effective_speed(
    api_module, power, input_off, output_off, ac, expected
):
    unit = api_module.HeliosBase(
        config_data={
            "airflow_per_mode": "0,25,50,75,100,125,150,175,200",
            "power_per_mode": "0,25,50,75,100,125,150,175,200",
            "house_area": 143,
            "isolation_factor": 0.3,
            "ac_motors": ac,
        }
    )
    readings = {
        "powerstate": power,
        "fanspeed": 4,
        "input_fan_off": input_off,
        "output_fan_off": output_off,
        "input_fan_percent": 80,
        "output_fan_percent": 50,
        "temperature_outdoor_air": 0,
        "temperature_supply_air": 15,
        "temperature_extract_air": 20,
        "temperature_exhaust_air": 5,
    }
    result = unit._addCalculationsToReadings(readings)
    keys = ("effective_fanspeed", "effective_airflow", "electrical_power", "efficiency")
    assert tuple(result[key] for key in keys) == expected
    assert [
        result[k]
        for k in (
            "din_airflow_moisture",
            "din_airflow_reduced",
            "din_airflow_normal",
            "din_airflow_boost",
        )
    ] == [49, 114, 164, 188]


def test_missing_values_clear_previous_calculations(api):
    values = {
        "powerstate": True,
        "input_fan_off": False,
        "output_fan_off": False,
        "efficiency": 95,
        "co2_concentration": 900,
        "highest_humidity": 60,
    }
    result = api._addCalculationsToReadings(values)
    assert result["efficiency"] is None
    assert result["effective_fanspeed"] is None
    assert result["co2_concentration"] is None
    assert result["highest_humidity"] is None


def test_optional_sensor_calculations(api):
    readings = {
        "rh_sensor1_raw": 153,
        "rh_sensor2_raw": 204,
        "co2_reading_upper_byte": 3,
        "co2_reading_lower_byte": 132,
        "co2_setting_upper_byte": 5,
        "co2_setting_lower_byte": 20,
    }
    result = api._addCalculationsToReadings(readings)
    assert result["rh_sensor1"] == 50
    assert result["rh_sensor2"] == 75
    assert result["highest_humidity"] == 75
    assert result["co2_concentration"] == 900
    assert result["co2_setting_value"] == 1300


@pytest.mark.parametrize(
    ("register_set", "addresses"),
    [
        ("default", (0x32, 0x35, 0x34, 0x33)),
        ("alternative_temperature_registers", (0x58, 0x5B, 0x5A, 0x5C)),
    ],
)
def test_register_profiles_in_standalone_api(api_module, register_set, addresses):
    unit = api_module.HeliosBase(config_data={"register_set": register_set})
    keys = [
        "temperature_" + air + "_air"
        for air in ("outdoor", "supply", "extract", "exhaust")
    ]
    assert tuple(unit._registers_and_coils[k]["varid"] for k in keys) == addresses
    assert unit._config_data == {}


def test_connection_uses_fixed_digit_serial_parameters(api_module):
    serial = Mock()
    api_module.serialx.serial_for_url.side_effect = None
    api_module.serialx.serial_for_url.return_value = serial
    unit = api_module.HeliosBase(connection="/dev/ttyUSB0")
    assert unit._connect()
    api_module.serialx.serial_for_url.assert_called_once_with(
        "/dev/ttyUSB0",
        baudrate=9600,
        parity=api_module.serialx.PARITY_NONE,
        stopbits=api_module.serialx.STOPBITS_ONE,
        byte_size=api_module.serialx.EIGHTBITS,
        read_timeout=1.0,
        write_timeout=1.0,
        connect_timeout=1.0,
    )
    serial.open.assert_called_once()
    unit._disconnect()
    serial.close.assert_called_once()
    assert unit._serial is None


def test_transport_write_zero_raises_transport_error(api_module, api):
    api._syncWithRS485 = Mock(return_value=True)
    api._serial = Mock()
    api._serial.write.return_value = 0
    with pytest.raises(api_module.TransportError):
        api._sendTelegram(0x2E, 0x11, 0, 0x29)


@pytest.mark.parametrize(
    ("area", "isolation", "expected"),
    [
        (100, 0.3, (37, 87, 125, 143)),
        (100, 0.4, (50, 87, 125, 143)),
        (100.5, 0.3, (37, 87, 125, 144)),
        (143, 0.3, (49, 114, 164, 188)),
        ("200", "0.4", (84, 147, 210, 241)),
    ],
)
def test_din_airflow_exact_integer_boundary(api_module, area, isolation, expected):
    unit = api_module.HeliosBase(
        config_data={"house_area": area, "isolation_factor": isolation}
    )
    readings = unit._addCalculationsToReadings({})
    values = tuple(
        readings[f"din_airflow_{key}"]
        for key in ("moisture", "reduced", "normal", "boost")
    )
    assert values == expected
    assert all(type(value) is int for value in values)
