"""Storm warning plans (firmware types 40-43): switch, calendar, sensor and actions."""
from __future__ import annotations

import json
import time
from contextlib import asynccontextmanager
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jackery import DOMAIN
from custom_components.jackery.storm import MAX_PLANS, parse_plans

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

_SN = "TESTSN001"


def _plan(alert_id="321", start=-60, length=600, status=1):
    now = int(time.time())
    return {"alertId": alert_id, "manual": 1, "startTs": now + start, "endTs": now + start + length, "status": status}


@asynccontextmanager
async def _running(hass):
    hass.config.components.add("mqtt")
    entry = MockConfigEntry(domain=DOMAIN, unique_id=_SN, data={"device_sn": _SN, "token": "tok", "topic_prefix": "hb"})
    entry.add_to_hass(hass)
    publish = AsyncMock()
    with (
        patch("homeassistant.components.mqtt.async_wait_for_mqtt_client", return_value=True),
        patch("homeassistant.components.mqtt.async_subscribe", return_value=MagicMock()),
        patch("homeassistant.components.mqtt.async_publish", publish),
        patch("custom_components.jackery.storm.REFRESH_DELAY", 0),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

        async def send(msg_type, body):
            msg = MagicMock()
            msg.topic = f"hb/device/{_SN}/event"
            msg.payload = json.dumps({"type": msg_type, "body": body})
            coordinator._handle_message(msg)
            await hass.async_block_till_done()

        def entity_id(platform, key):
            return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"jackery_{_SN}_{key}")

        def sent():
            """(type, body) of everything published except the periodic polls."""
            messages = [json.loads(call.args[2]) for call in publish.call_args_list]
            return [(m["type"], m["body"]) for m in messages if m["type"] in (1, 40, 41)]

        yield send, entity_id, sent, publish
        await hass.config_entries.async_unload(entry.entry_id)


async def _supported(send, plans=(), wps=1):
    await send(106, {"wps": wps})
    await send(43, {"cmd": 23, "storm": list(plans)})


def _iso(seconds):
    return (dt_util.now() + timedelta(seconds=seconds)).isoformat()


async def test_device_without_plans_keeps_the_old_sensor(hass):
    async with _running(hass) as (send, entity_id, _, _publish):
        await send(106, {"wps": 0})
        assert entity_id("sensor", "storm_warning_active")
        assert entity_id("switch", "switch_wps") is None
        assert entity_id("calendar", "storm_warning") is None
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN, "set_storm_warning", {"start": _iso(60), "end": _iso(120)}, blocking=True
            )


async def test_answer_creates_entities_and_replaces_the_sensor(hass):
    async with _running(hass) as (send, entity_id, _, _publish):
        await _supported(send, [_plan()])
        await send(106, {"wps": 1})
        assert entity_id("sensor", "storm_warning_active") is None
        assert hass.states.get(entity_id("switch", "switch_wps")).state == "on"
        assert hass.states.get(entity_id("binary_sensor", "storm_warning_running")).state == "on"
        assert hass.states.get(entity_id("calendar", "storm_warning")).state == "on"


async def test_plan_without_switch_is_not_running(hass):
    """Observed on the device: the plan reports status 1 but nothing charges."""
    async with _running(hass) as (send, entity_id, _, _publish):
        await _supported(send, [_plan()], wps=0)
        await send(106, {"wps": 0})
        assert hass.states.get(entity_id("binary_sensor", "storm_warning_running")).state == "off"


async def test_set_action_turns_the_switch_on_and_creates_the_plan(hass):
    async with _running(hass) as (send, entity_id, sent, publish):
        await _supported(send, wps=0)
        await hass.services.async_call(
            DOMAIN, "set_storm_warning", {"start": _iso(60), "end": _iso(360), "id": "tariff"}, blocking=True
        )
        (switch_type, switch_body), (set_type, body) = sent()
        assert (switch_type, switch_body["wps"]) == (1, 1)
        assert set_type == 40
        assert body["alertId"] == "tariff" and body["manual"] == 1 and body["endTs"] - body["startTs"] == 300
        # the list is read back afterwards
        assert json.loads(publish.call_args_list[-1].args[2])["type"] == 42


async def test_delete_action(hass):
    async with _running(hass) as (send, entity_id, sent, _publish):
        await _supported(send, [_plan("900")])
        await hass.services.async_call(DOMAIN, "delete_storm_warning", {"id": "900"}, blocking=True)
        assert sent() == [(41, {"alertId": "900"})]
        assert hass.states.get(entity_id("binary_sensor", "storm_warning_running")).state == "off"
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(DOMAIN, "delete_storm_warning", {"id": "nope"}, blocking=True)


@pytest.mark.parametrize(
    ("data", "key"),
    [
        ({"start": 300, "end": 60}, "storm_end_before_start"),
        ({"start": -600, "end": -60}, "storm_end_in_past"),
        ({"start": 60, "end": 120, "id": "x" * 24}, "storm_invalid_id"),
    ],
)
async def test_set_rejects_invalid_input(hass, data, key):
    async with _running(hass) as (send, _, sent, _publish):
        await _supported(send)
        data = {**data, "start": _iso(data["start"]), "end": _iso(data["end"])}
        with pytest.raises(ServiceValidationError) as error:
            await hass.services.async_call(DOMAIN, "set_storm_warning", data, blocking=True)
        assert error.value.translation_key == key
        assert sent() == []


async def test_set_rejects_more_plans_than_the_device_takes_but_allows_changes(hass):
    async with _running(hass) as (send, _, sent, _publish):
        await _supported(send, [_plan(str(i), start=1000 + i, status=0) for i in range(MAX_PLANS)])
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN, "set_storm_warning", {"start": _iso(60), "end": _iso(120)}, blocking=True
            )
        await hass.services.async_call(
            DOMAIN, "set_storm_warning", {"start": _iso(60), "end": _iso(120), "id": "0"}, blocking=True
        )
        assert sent()[-1][0] == 40


async def test_calendar_create_update_delete_and_list(hass):
    async with _running(hass) as (send, entity_id, sent, _publish):
        await _supported(send, [_plan("321", start=3600, status=0)])
        calendar = entity_id("calendar", "storm_warning")
        events = await hass.services.async_call(
            "calendar", "get_events", {"entity_id": calendar, "duration": {"hours": 3}},
            blocking=True, return_response=True,
        )
        assert len(events[calendar]["events"]) == 1

        await hass.services.async_call(
            "calendar", "create_event",
            {"entity_id": calendar, "summary": "x", "start_date_time": _iso(60), "end_date_time": _iso(360)},
            blocking=True,
        )
        assert sent()[-1][0] == 40

        entity = hass.data["calendar"].get_entity(calendar)
        await entity.async_update_event(
            "321", {"dtstart": dt_util.now() + timedelta(seconds=60), "dtend": dt_util.now() + timedelta(seconds=90)}
        )
        assert sent()[-1][1]["alertId"] == "321"
        await entity.async_delete_event("321")
        assert sent()[-1] == (41, {"alertId": "321"})
        with pytest.raises(ServiceValidationError):
            await entity.async_create_event(dtstart=dt_util.now().date(), dtend=dt_util.now().date())


def test_parse_plans_ignores_broken_entries():
    assert parse_plans({"cmd": 23}) is None
    assert parse_plans({"storm": [{"alertId": "1"}, "x", {"alertId": 2, "startTs": 5, "endTs": 9}]}) == [
        {"id": "2", "start": 5, "end": 9, "status": 0}
    ]


async def test_reload_does_not_bring_the_old_sensor_back(hass):
    async with _running(hass) as (send, entity_id, _, _publish):
        await _supported(send)
        entry = hass.config_entries.async_entries(DOMAIN)[0]
        assert await hass.config_entries.async_reload(entry.entry_id)
        await hass.async_block_till_done()
        assert entity_id("sensor", "storm_warning_active") is None
        assert hass.services.has_service(DOMAIN, "set_storm_warning")
