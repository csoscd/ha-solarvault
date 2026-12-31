"""Measured total battery power from type-106 (all battery units), disabled by default (v2.10.0)."""
import json

from custom_components.jackery.sensor import DISABLED_BY_DEFAULT, SENSORS, JackerySensor
from tests.conftest import FakeMqttMsg

TOPIC = "hb/device/TESTSN001/status"


def send(coord, payload: dict) -> None:
    coord._handle_message(FakeMqttMsg(TOPIC, json.dumps(payload)))


def test_sensors_exist_and_are_disabled_by_default():
    for sid in ("battery_charge_power_measured", "battery_discharge_power_measured"):
        assert sid in SENSORS
        assert sid in DISABLED_BY_DEFAULT


def test_type106_stores_system_power_under_own_keys(coordinator):
    send(coordinator, {"type": 106, "body": {"batInPw": 2343, "batOutPw": 0, "soc": 80}})
    assert coordinator._data_cache["systemBatInPw"] == 2343
    assert coordinator._data_cache["systemBatOutPw"] == 0


def test_type2_main_unit_value_is_not_replaced_by_type106(coordinator):
    """The main-unit sensors keep the type-2 value, the measured ones show the system total."""
    send(coordinator, {"type": 2, "body": {"batInPw": 926, "batOutPw": 0}})
    send(coordinator, {"type": 106, "body": {"batInPw": 2343, "batOutPw": 0}})
    assert coordinator._data_cache["batInPw"] == 926
    assert coordinator._data_cache["systemBatInPw"] == 2343


def test_type2_does_not_write_the_system_keys(coordinator):
    send(coordinator, {"type": 2, "body": {"batInPw": 926, "batOutPw": 0}})
    assert "systemBatInPw" not in coordinator._data_cache


def test_missing_fields_in_type106_leave_old_values(coordinator):
    send(coordinator, {"type": 106, "body": {"batInPw": 500, "batOutPw": 0}})
    send(coordinator, {"type": 106, "body": {"soc": 81}})
    assert coordinator._data_cache["systemBatInPw"] == 500


def test_sensor_shows_the_system_value(coordinator):
    sensor = JackerySensor("battery_charge_power_measured", coordinator, "entry")
    sensor.async_write_ha_state = lambda: None
    sensor._update_from_coordinator({"systemBatInPw": 1420, "batInPw": 500})
    assert sensor._attr_native_value == 1420


def test_off_grid_time_unit_is_minutes():
    """offGridTime is stored in minutes (120 = 2 h), see docs/LOCAL_PROTOCOL.md."""
    from homeassistant.const import UnitOfTime

    from custom_components.jackery.sensor import SENSORS

    assert SENSORS["off_grid_time"]["unit"] == UnitOfTime.MINUTES
