"""Validate repository metadata without importing Home Assistant."""

import json
import runpy
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COMPONENT = ROOT / "custom_components/helios_vallox_ventilation"
CONFIG = runpy.run_path(str(COMPONENT / "constants/config.py"))
BUS = runpy.run_path(str(COMPONENT / "constants/bus.py"))


@pytest.mark.parametrize("model", CONFIG["DEVICE_PRESETS"])
def test_presets_have_eight_valid_fan_levels(model):
    preset = CONFIG["DEVICE_PRESETS"][model]
    for key, maximum in (
        ("airflow_per_mode", "max_airflow"),
        ("power_per_mode", "max_power"),
    ):
        values = [int(value) for value in preset[key].split(",")]
        assert len(values) == 8
        assert min(values) >= 0
        assert max(values) == preset[maximum]
    assert isinstance(preset["ac_motors"], bool)
    assert preset["heating_power"] >= 0


def test_protocol_definition_invariants():
    assert len(BUS["NTC5K_TEMPERATURES"]) == 256
    assert sorted(BUS["FANSPEEDS"].values()) == list(range(1, 9))
    for key, definition in BUS["REGISTERS_AND_COILS"].items():
        assert 0 <= definition["varid"] <= 255, key
        if definition["type"] == "bit":
            assert 0 <= definition["bitposition"] <= 7, key
        if definition["varid"] == 0x06:
            assert not definition["write"], key


def no_duplicate_keys(pairs):
    result = {}
    for key, value in pairs:
        assert key not in result, f"Duplicate JSON key: {key}"
        result[key] = value
    return result


@pytest.mark.parametrize(
    "path",
    [
        ROOT / "hacs.json",
        COMPONENT / "manifest.json",
        COMPONENT / "strings.json",
        *sorted((COMPONENT / "translations").glob("*.json")),
    ],
    ids=lambda path: path.name,
)
def test_json_metadata_valid_and_unambiguous(path):
    assert json.loads(
        path.read_text(encoding="utf-8"), object_pairs_hook=no_duplicate_keys
    )


def test_flow_translation_parity():
    strings = json.loads((COMPONENT / "strings.json").read_text(encoding="utf-8"))
    expected_fields = {
        "config": {
            "user": {"connection"},
            "model": {"entity_prefix", "device_model", "register_set"},
            "details": {
                "airflow_per_mode",
                "power_per_mode",
                "ac_motors",
                "heating_power",
            },
            "house": {"house_area", "house_volume", "isolation_factor"},
            "reconfigure": {"connection"},
        },
        "options": {
            "init": {"device_model", "register_set"},
            "details": {
                "airflow_per_mode",
                "power_per_mode",
                "ac_motors",
                "heating_power",
            },
            "house": {"house_area", "house_volume", "isolation_factor"},
        },
    }
    for path in sorted((COMPONENT / "translations").glob("*.json")):
        locale = json.loads(path.read_text(encoding="utf-8"))
        for flow, steps in expected_fields.items():
            assert set(locale[flow]["step"]) == set(steps)
            assert locale[flow]["error"].keys() == strings[flow]["error"].keys()
            for step, fields in steps.items():
                assert set(locale[flow]["step"][step]["data"]) == fields
                assert set(locale[flow]["step"][step]["data_description"]) == fields
            description = locale[flow]["step"]["details"]["description"]
            assert "  \n{model}" in description
            assert "<br" not in description.lower()
        assert set(locale["selector"]["register_set"]["options"]) == {
            "default",
            "alternative_temperature_registers",
        }
    assert (
        json.loads((COMPONENT / "translations/en.json").read_text(encoding="utf-8"))
        == strings
    )


def test_precise_temperature_table():
    original = BUS["NTC5K_TEMPERATURES"]
    precise = BUS["NTC5K_TEMPERATURES_PRECISE"]
    assert len(precise) == 256
    assert [round(value) for value in precise] == list(original)
    assert all(value == round(value, 1) for value in precise)
    assert all(a < b for a, b in zip(precise[:247], precise[1:248], strict=True))
    assert list(precise[247:]) == [100.0] * 9
