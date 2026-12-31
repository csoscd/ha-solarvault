"""Shared test fixtures."""
import time

import pytest

from custom_components.jackery.sensor import JackeryDataCoordinator
from custom_components.jackery.storm import StormManager


@pytest.fixture
def coordinator():
    """Minimal JackeryDataCoordinator without MQTT subscription, for unit tests."""
    coord = JackeryDataCoordinator.__new__(JackeryDataCoordinator)
    coord.hass = None
    coord._topic_prefix = "hb"
    coord._token = "testtoken"
    coord._mqtt_host = "localhost"
    coord._device_sn = "TESTSN001"
    coord._topic_root = "hb"
    coord._sensors = {}
    coord._data_task = None
    coord._subscribed = False
    coord._last_update_time = time.time()
    coord._known_plugs = set()
    coord._subdevice_missing_since = {}
    coord._subdevice_last_seen = {}
    coord._expansion_battery_sns = set()
    coord._battery_pack_sns = set()
    coord._battery_pack_last_seen = {}
    coord._start_time = time.time()
    coord._poll_105_counter = 0
    coord._device_type = None
    coord._soft_ver = None
    coord._type23_unmarked_seen = False
    coord._reauth_started = False
    coord._ever_received = False
    coord._lifecycle_active = False
    coord._stop_requested = False
    coord._silence_warned = False
    coord._silence_issue_created = False
    coord._fork_version = "test"
    coord.add_entities_callback = None
    coord.add_switch_entities_callback = None
    coord._data_cache = {}
    coord.storm = StormManager(coord)
    coord._type2_live_seen = {}
    coord._http_sm_sensor_sns_created = set()
    coord._smartmeter_http_task = None
    coord._http_sm1p_sensor_sns_created = set()
    coord._sm1p_http_task = None
    coord._mqtt_unsubscribers = []
    coord._topic_status_wildcard = "hb/device/+/status"
    coord._topic_event_wildcard = "hb/device/+/event"
    coord._topic_alert_wildcard = "hb/device/+/alert"
    return coord


class FakeMqttMsg:
    """Minimal MQTT message stub."""

    def __init__(self, topic: str, payload: str | bytes) -> None:
        self.topic = topic
        self.payload = payload.encode() if isinstance(payload, str) else payload
