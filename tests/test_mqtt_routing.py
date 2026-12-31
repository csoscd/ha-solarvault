"""Tests for JackeryDataCoordinator._handle_message MQTT routing and cache logic."""
import json

from tests.conftest import FakeMqttMsg

TOPIC_STATUS = "hb/device/TESTSN001/status"
TOPIC_EVENT = "hb/device/TESTSN001/event"


def send(coord, topic: str, payload: dict) -> None:
    """Helper: inject a JSON MQTT message into the coordinator."""
    coord._handle_message(FakeMqttMsg(topic, json.dumps(payload)))


# ---------------------------------------------------------------------------
# Type 2 — main device status (flat merge)
# ---------------------------------------------------------------------------

def test_type2_merges_body_into_cache(coordinator):
    send(coordinator, TOPIC_STATUS, {
        "type": 2,
        "body": {"batSoc": 85, "pvPw": 1200, "cmd": 106},
    })
    assert coordinator._data_cache["batSoc"] == 85
    assert coordinator._data_cache["pvPw"] == 1200


def test_type2_accumulates_multiple_messages(coordinator):
    send(coordinator, TOPIC_STATUS, {"type": 2, "body": {"batSoc": 80}})
    send(coordinator, TOPIC_STATUS, {"type": 2, "body": {"pvPw": 500}})
    assert coordinator._data_cache["batSoc"] == 80
    assert coordinator._data_cache["pvPw"] == 500


# ---------------------------------------------------------------------------
# Type 23 — energy statistics
# ---------------------------------------------------------------------------

def test_type23_system_merges_into_main_cache(coordinator):
    send(coordinator, TOPIC_STATUS, {
        "type": 23,
        "body": {"deviceSn": "system", "pvEgy": 12345, "batChgEgy": 6789},
    })
    assert coordinator._data_cache["pvEgy"] == 12345
    assert coordinator._data_cache["batChgEgy"] == 6789


def test_type23_system_none_sn_also_merges(coordinator):
    send(coordinator, TOPIC_STATUS, {
        "type": 23,
        "body": {"pvEgy": 999},  # no deviceSn key
    })
    assert coordinator._data_cache["pvEgy"] == 999


def test_type23_expansion_battery_stored_separately(coordinator):
    bp_sn = "HQ2C10000444HP3"
    send(coordinator, TOPIC_STATUS, {
        "type": 23,
        "body": {"deviceSn": bp_sn, "devType": 1, "subType": 0, "inEgy": 196, "outEgy": 5},
    })
    exp = coordinator._data_cache.get("expansion_batteries", {})
    assert bp_sn in exp
    assert exp[bp_sn]["inEgy"] == 196
    assert exp[bp_sn]["outEgy"] == 5


# ---------------------------------------------------------------------------
# Type 101 — sub-device data (CT vs plug selective cache update)
# ---------------------------------------------------------------------------

def test_type101_ct_payload_sets_cts_cache(coordinator):
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"cts": [{"deviceSn": "CT001", "tPhasePw": 300, "devType": 3, "subType": 5}]},
    })
    assert "cts" in coordinator._data_cache
    assert coordinator._data_cache["cts"][0]["tPhasePw"] == 300


def test_type101_plug_payload_sets_plugs_cache(coordinator):
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"plugs": [{"deviceSn": "PLUG001", "sysSwitch": 1}]},
    })
    assert "plugs" in coordinator._data_cache
    assert coordinator._data_cache["plugs"][0]["deviceSn"] == "PLUG001"


def test_ct_cache_not_wiped_by_plug_response(coordinator):
    """Regression test for issue #16: plug poll must not overwrite CT cache."""
    # 1. CT data arrives
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"cts": [{"deviceSn": "CT001", "tPhasePw": 300, "devType": 3, "subType": 5}]},
    })
    assert coordinator._data_cache["cts"][0]["tPhasePw"] == 300

    # 2. Plug poll response (no cts key in body)
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"plugs": [{"deviceSn": "PLUG001", "sysSwitch": 1}]},
    })

    # CT data must still be present
    assert "cts" in coordinator._data_cache
    assert coordinator._data_cache["cts"][0]["tPhasePw"] == 300


def test_plug_cache_not_wiped_by_ct_response(coordinator):
    """Symmetric check: CT response must not overwrite plug cache."""
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"plugs": [{"deviceSn": "PLUG001", "sysSwitch": 1}]},
    })
    assert coordinator._data_cache["plugs"][0]["deviceSn"] == "PLUG001"

    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"cts": [{"deviceSn": "CT001", "tPhasePw": 500, "devType": 3, "subType": 5}]},
    })

    assert coordinator._data_cache["plugs"][0]["deviceSn"] == "PLUG001"


def test_type101_smartmeter_devtype3_goes_to_cts(coordinator):
    """SmartMeter 3P (devType=3, subType=5) must be classified as CT, not plug."""
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {
            "cts": [{
                "deviceSn": "SM001", "devType": 3, "subType": 5,
                "tPhasePw": 400, "tnPhasePw": 0,
            }]
        },
    })
    cts = coordinator._data_cache.get("cts", [])
    plugs = coordinator._data_cache.get("plugs", [])
    assert any(d.get("deviceSn") == "SM001" for d in cts), "SmartMeter must be in cts"
    assert not any(d.get("deviceSn") == "SM001" for d in plugs), "SmartMeter must not be in plugs"


def test_type101_standard_ct_devtype2_goes_to_cts(coordinator):
    """Standard CT (devType=2) must also be classified as CT."""
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"cts": [{"deviceSn": "CT002", "devType": 2}]},
    })
    cts = coordinator._data_cache.get("cts", [])
    assert any(d.get("deviceSn") == "CT002" for d in cts)


def test_type101_plug_devtype6_goes_to_plugs(coordinator):
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"plugs": [{"deviceSn": "PLUG002", "devType": 6}]},
    })
    plugs = coordinator._data_cache.get("plugs", [])
    cts = coordinator._data_cache.get("cts", [])
    assert any(d.get("deviceSn") == "PLUG002" for d in plugs)
    # should not also be in cts
    assert not any(d.get("deviceSn") == "PLUG002" for d in cts)


def test_type101_meter_collector_devtype4_goes_to_cts(coordinator):
    """Meter Collector (devType=4) must be classified as CT, not plug."""
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"cts": [{"deviceSn": "MC001", "devType": 4}]},
    })
    cts = coordinator._data_cache.get("cts", [])
    plugs = coordinator._data_cache.get("plugs", [])
    assert any(d.get("deviceSn") == "MC001" for d in cts)
    assert not any(d.get("deviceSn") == "MC001" for d in plugs)


def test_type101_sn_merge_preserves_existing_fields(coordinator):
    """SN-based merge: a partial update must not wipe fields from the previous message."""
    # Full initial message
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"cts": [{"deviceSn": "CT001", "devType": 3, "subType": 5,
                          "tPhasePw": 300, "commMode": 1, "wip": "192.168.1.50"}]},
    })
    # Partial update — only power fields, commMode and wip absent
    send(coordinator, TOPIC_EVENT, {
        "type": 101,
        "body": {"cts": [{"deviceSn": "CT001", "devType": 3, "tPhasePw": 420}]},
    })
    ct = next(d for d in coordinator._data_cache["cts"] if d.get("deviceSn") == "CT001")
    assert ct["tPhasePw"] == 420          # updated value
    assert ct["commMode"] == 1            # preserved from first message
    assert ct["wip"] == "192.168.1.50"   # preserved from first message


# ---------------------------------------------------------------------------
# Edge cases
# ---------------------------------------------------------------------------

def test_invalid_json_does_not_crash(coordinator):
    coordinator._handle_message(FakeMqttMsg(TOPIC_STATUS, b"not-json"))
    # Should not raise, cache stays empty
    assert coordinator._data_cache == {}


def test_unknown_message_type_falls_back_to_flat_merge(coordinator):
    send(coordinator, TOPIC_STATUS, {
        "type": 99,
        "body": {"someKey": "someValue"},
    })
    assert coordinator._data_cache.get("someKey") == "someValue"


def test_type101_body_none_returns_early(coordinator):
    """Type 101 with null body must not crash or modify cache."""
    send(coordinator, TOPIC_STATUS, {"type": 101, "body": None})
    assert coordinator._data_cache == {}


# ---------------------------------------------------------------------------
# Type 106 — full system state (response to type-105 poll)
# ---------------------------------------------------------------------------

def test_type106_merges_body_into_cache(coordinator):
    send(coordinator, TOPIC_EVENT, {
        "type": 106,
        "body": {"stat": 0, "ongridStat": 1, "otherLoadPw": 167, "gridOutPw": 167},
    })
    assert coordinator._data_cache["otherLoadPw"] == 167
    assert coordinator._data_cache["ongridStat"] == 1


def test_type106_normalizes_workmodel_to_workmode(coordinator):
    """workModel (type-106 alias) must be stored as workMode for the sensor."""
    send(coordinator, TOPIC_EVENT, {
        "type": 106,
        "body": {"workModel": 2, "stat": 0},
    })
    assert coordinator._data_cache["workMode"] == 2


def test_type106_does_not_overwrite_workmode_if_present(coordinator):
    """If workMode is already set, workModel must not shadow it."""
    send(coordinator, TOPIC_EVENT, {
        "type": 106,
        "body": {"workModel": 2, "workMode": 3},
    })
    assert coordinator._data_cache["workMode"] == 3


# ---------------------------------------------------------------------------
# Device SN isolation (Ü1, v2.0.0)
# ---------------------------------------------------------------------------

def test_message_with_wrong_sn_is_ignored(coordinator):
    """Messages from a different device SN must not modify the cache (Ü1)."""
    coordinator._device_sn = "RIGHTSN"
    coordinator._topic_root = "hb"

    send(coordinator, "hb/device/WRONGSN/status", {
        "type": 2,
        "body": {"batSoc": 42},
    })

    assert coordinator._data_cache.get("batSoc") is None, \
        "Data from a different device SN must be silently discarded"


# ---------------------------------------------------------------------------
# Re-Auth: type-123/errorCode=401 triggers re-auth flow (v2.0.0)
# ---------------------------------------------------------------------------

def test_type123_error_401_triggers_reauth(coordinator):
    """Type-123 message with errorCode=401 must set _reauth_started=True."""
    from unittest.mock import MagicMock
    coordinator.hass = MagicMock()
    coordinator.config_entry_id = "test_entry_id"
    coordinator._lifecycle_active = True  # simulate running coordinator

    send(coordinator, TOPIC_STATUS, {
        "type": 123,
        "body": {"errorCode": 401},
    })

    assert coordinator._reauth_started is True, \
        "Re-auth must be triggered on type-123/401"


def test_type123_non_401_does_not_trigger_reauth(coordinator):
    """Type-123 with a non-401 error code must not trigger re-auth."""
    send(coordinator, TOPIC_STATUS, {
        "type": 123,
        "body": {"errorCode": 200},
    })

    assert coordinator._reauth_started is False


# ---------------------------------------------------------------------------
# Expansion battery null-value filter (v1.3.8)
# ---------------------------------------------------------------------------

def test_expansion_battery_null_values_do_not_overwrite_cache(coordinator):
    """Null values in type-23 expansion battery payload must not overwrite real data.

    Regression v1.3.8: device occasionally sends null for inEgy/outEgy during restart.
    """
    bp_sn = "HQ2C10000444HP3"
    # Pre-populate cache with real data
    send(coordinator, TOPIC_STATUS, {
        "type": 23,
        "body": {"deviceSn": bp_sn, "devType": 1, "subType": 0, "inEgy": 196, "outEgy": 5},
    })
    assert coordinator._data_cache["expansion_batteries"][bp_sn]["inEgy"] == 196

    # Device sends null for inEgy — must not overwrite the cached value
    send(coordinator, TOPIC_STATUS, {
        "type": 23,
        "body": {"deviceSn": bp_sn, "devType": 1, "subType": 0, "inEgy": None, "outEgy": 10},
    })

    exp = coordinator._data_cache["expansion_batteries"][bp_sn]
    assert exp["inEgy"] == 196, "Null must not overwrite previously cached real value"
    assert exp["outEgy"] == 10, "Non-null update must be applied"


# ---------------------------------------------------------------------------
# Type 23 on the primary unit of a parallel system (issue #45)
# ---------------------------------------------------------------------------

def test_type23_system_ignored_after_packet_without_device_sn(coordinator):
    """Primary unit: the packet without deviceSn is live, the "system" one an old snapshot."""
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"pvEgy": 38915, "batChgEgy": 54282}})
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"deviceSn": "system", "pvEgy": 38426, "batChgEgy": 54150}})
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"deviceSn": "system", "pvEgy": 38426, "batChgEgy": 54150}})
    assert coordinator._data_cache["pvEgy"] == 38915
    assert coordinator._data_cache["batChgEgy"] == 54282


def test_type23_system_ignored_when_it_arrives_before_the_live_packet(coordinator):
    """The decision does not depend on order or timing, only on the unit having sent unmarked packets."""
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"pvEgy": 100}})
    # Later burst: the old snapshot arrives first and must not replace the live value ...
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"deviceSn": "system", "pvEgy": 90}})
    assert coordinator._data_cache["pvEgy"] == 100
    # ... and the live packet that follows is applied.
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"pvEgy": 110}})
    assert coordinator._data_cache["pvEgy"] == 110


def test_type23_system_only_unit_is_still_merged(coordinator):
    """Secondary unit (and unaffected single units): only "system" packets, they stay valid."""
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"deviceSn": "system", "pvEgy": 500}})
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"deviceSn": "system", "pvEgy": 520}})
    assert coordinator._data_cache["pvEgy"] == 520


def test_type23_counter_may_decrease_after_reset(coordinator):
    """No "ignore lower values" rule: a real reset of the live counters is accepted."""
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"pvEgy": 38915}})
    send(coordinator, TOPIC_EVENT, {"type": 23, "body": {"pvEgy": 3}})
    assert coordinator._data_cache["pvEgy"] == 3
