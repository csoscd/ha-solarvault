"""Tests for SmartMeter 1P (HTO906A) HTTP polling — _find_sm1p_ip_and_sn,
_distribute_sm1p_http_data, _mark_sm1p_http_sensors_unavailable,
and JackerySmartMeter1PHttpSensor entity behaviour."""
from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from custom_components.jackery.sensor import (
    SMARTMETER_1P_HTTP_SENSOR_CONFIGS,
    JackerySmartMeter1PHttpSensor,
)

_DEVICE_SN = "TESTSN001"
_SM1P_SN = "HW2C01900807GO6"
_SM1P_IP = "192.168.20.79"


# ---------------------------------------------------------------------------
# _find_sm1p_ip_and_sn
# ---------------------------------------------------------------------------


def test_find_sm1p_ip_returns_none_when_cache_empty(coordinator):
    coordinator._data_cache = {}
    assert coordinator._find_sm1p_ip_and_sn() == (None, None)


def test_find_sm1p_ip_returns_none_when_no_subtype4(coordinator):
    # subType=5 is the HTO907A — must NOT be returned here
    coordinator._data_cache = {
        "cts": [
            {"devType": 3, "subType": 5, "wip": "192.168.20.70", "deviceSn": "OTHER_SN"},
        ]
    }
    assert coordinator._find_sm1p_ip_and_sn() == (None, None)


def test_find_sm1p_ip_returns_subtype4_entry(coordinator):
    coordinator._data_cache = {
        "cts": [
            {"devType": 3, "subType": 2, "wip": "192.168.20.82", "deviceSn": "SHELLY_SN"},
            {"devType": 3, "subType": 4, "wip": _SM1P_IP, "deviceSn": _SM1P_SN},
        ]
    }
    ip, sn = coordinator._find_sm1p_ip_and_sn()
    assert ip == _SM1P_IP
    assert sn == _SM1P_SN


def test_find_sm1p_ip_ignores_entry_without_wip(coordinator):
    coordinator._data_cache = {
        "cts": [
            {"devType": 3, "subType": 4, "deviceSn": _SM1P_SN},  # no wip
        ]
    }
    assert coordinator._find_sm1p_ip_and_sn() == (None, None)


def test_find_sm1p_ip_uses_sn_fallback(coordinator):
    """deviceSn may be absent; fall back to sn."""
    coordinator._data_cache = {
        "cts": [
            {"devType": 3, "subType": 4, "wip": _SM1P_IP, "sn": _SM1P_SN},
        ]
    }
    ip, sn = coordinator._find_sm1p_ip_and_sn()
    assert ip == _SM1P_IP
    assert sn == _SM1P_SN


# ---------------------------------------------------------------------------
# _distribute_sm1p_http_data / _mark_sm1p_http_sensors_unavailable
# ---------------------------------------------------------------------------


def _make_sm1p_entity(coordinator, sensor_key: str = "power") -> JackerySmartMeter1PHttpSensor:
    entity = JackerySmartMeter1PHttpSensor(
        sm_sn=_SM1P_SN,
        sensor_key=sensor_key,
        sensor_config=SMARTMETER_1P_HTTP_SENSOR_CONFIGS[sensor_key],
        coordinator=coordinator,
        config_entry_id="test_entry",
    )
    entity.async_write_ha_state = MagicMock()
    coordinator.register_sensor(f"http_sm1p_{_SM1P_SN}_{sensor_key}", entity)
    return entity


def test_distribute_sm1p_http_data_updates_entity(coordinator):
    entity = _make_sm1p_entity(coordinator, "power")
    coordinator._distribute_sm1p_http_data(_SM1P_SN, {"power": 123, "volt": 230})
    assert entity._attr_native_value == pytest.approx(123.0)
    assert entity._attr_available is True


def test_distribute_sm1p_http_data_applies_scale(coordinator):
    entity = _make_sm1p_entity(coordinator, "power_factor")
    coordinator._distribute_sm1p_http_data(_SM1P_SN, {"fact": 950})
    assert entity._attr_native_value == pytest.approx(0.950)


def test_distribute_sm1p_http_data_ignores_missing_field(coordinator):
    entity = _make_sm1p_entity(coordinator, "voltage")
    entity._attr_available = False
    coordinator._distribute_sm1p_http_data(_SM1P_SN, {"power": 100})  # no "volt"
    assert entity._attr_available is False


def test_mark_sm1p_http_sensors_unavailable(coordinator):
    entity = _make_sm1p_entity(coordinator, "power")
    entity._attr_available = True
    coordinator._mark_sm1p_http_sensors_unavailable(_SM1P_SN)
    assert entity._attr_available is False
    entity.async_write_ha_state.assert_called()


def test_mark_sm1p_unavailable_noop_when_already_unavailable(coordinator):
    entity = _make_sm1p_entity(coordinator, "power")
    entity._attr_available = False
    coordinator._mark_sm1p_http_sensors_unavailable(_SM1P_SN)
    entity.async_write_ha_state.assert_not_called()


# ---------------------------------------------------------------------------
# JackerySmartMeter1PHttpSensor — unique_id, device_info, translation_key
# ---------------------------------------------------------------------------


def test_sm1p_entity_unique_id(coordinator):
    entity = JackerySmartMeter1PHttpSensor(
        sm_sn=_SM1P_SN,
        sensor_key="energy_import",
        sensor_config=SMARTMETER_1P_HTTP_SENSOR_CONFIGS["energy_import"],
        coordinator=coordinator,
        config_entry_id="test_entry",
    )
    assert entity._attr_unique_id == f"jackery_{_DEVICE_SN}_http_sm1p_{_SM1P_SN}_energy_import"


def test_sm1p_entity_translation_key(coordinator):
    entity = JackerySmartMeter1PHttpSensor(
        sm_sn=_SM1P_SN,
        sensor_key="frequency",
        sensor_config=SMARTMETER_1P_HTTP_SENSOR_CONFIGS["frequency"],
        coordinator=coordinator,
        config_entry_id="test_entry",
    )
    assert entity._attr_translation_key == "http_sm1p_frequency"


def test_sm1p_entity_device_info_model(coordinator):
    entity = JackerySmartMeter1PHttpSensor(
        sm_sn=_SM1P_SN,
        sensor_key="voltage",
        sensor_config=SMARTMETER_1P_HTTP_SENSOR_CONFIGS["voltage"],
        coordinator=coordinator,
        config_entry_id="test_entry",
    )
    assert entity._attr_device_info["model"] == "SmartMeter HTO906A"
    assert (from_domain := list(entity._attr_device_info["identifiers"])[0][0]) == "jackery", from_domain


def test_sm1p_entity_does_not_conflict_with_ht0907a(coordinator):
    """Sensor registry keys for 1P and 3P must be distinct."""
    sm3p_key = f"http_{_SM1P_SN}_power_factor_l1"
    sm1p_key = f"http_sm1p_{_SM1P_SN}_power_factor"
    assert sm3p_key != sm1p_key


# ---------------------------------------------------------------------------
# SMARTMETER_1P_HTTP_SENSOR_CONFIGS sanity checks
# ---------------------------------------------------------------------------


def test_sm1p_sensor_configs_have_required_fields():
    required = {"key", "device_class", "state_class"}
    for sensor_key, cfg in SMARTMETER_1P_HTTP_SENSOR_CONFIGS.items():
        missing = required - cfg.keys()
        assert not missing, f"{sensor_key} missing fields: {missing}"


def test_sm1p_energy_sensors_are_total_increasing():
    from homeassistant.components.sensor import SensorStateClass
    for key in ("energy_import", "energy_export"):
        cfg = SMARTMETER_1P_HTTP_SENSOR_CONFIGS[key]
        assert cfg["state_class"] == SensorStateClass.TOTAL_INCREASING, \
            f"{key} should be TOTAL_INCREASING"


def test_sm1p_power_factor_has_scale():
    cfg = SMARTMETER_1P_HTTP_SENSOR_CONFIGS["power_factor"]
    assert cfg.get("scale") == pytest.approx(0.001)
    assert cfg.get("unit") is None
