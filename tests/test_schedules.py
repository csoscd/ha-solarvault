"""Schedules of the custom mode (firmware type 104): calendar, power slider, switch and actions."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta
from datetime import time as daytime
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.components.calendar import DATA_COMPONENT
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jackery import DOMAIN
from custom_components.jackery.schedule import MAX_PLANS, format_title, occurrences, parse_tasks, parse_title, to_task
from custom_components.jackery.schedule_calendar import parse_rrule, to_rrule

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

_SN = "TESTSN001"


def _task(tid="111", start="00:30", end="08:00", mode=2, pw=150, loops="1111111", on=1):
    return {"tid": tid, "loops": loops, "start": start, "end": end, "mode": mode, "pw": pw, "sysSwitch": on}


def _list(*tasks):
    return {"cmd": 112, "actionType": 4, "taskType": 2, "tasks": list(tasks)}


@asynccontextmanager
async def _running(hass, before_setup=None):
    hass.config.components.add("mqtt")
    entry = MockConfigEntry(domain=DOMAIN, unique_id=_SN, data={"device_sn": _SN, "token": "tok", "topic_prefix": "hb"})
    entry.add_to_hass(hass)
    if before_setup:
        before_setup(entry)
    publish = AsyncMock()
    with (
        patch("homeassistant.components.mqtt.async_wait_for_mqtt_client", return_value=True),
        patch("homeassistant.components.mqtt.async_subscribe", return_value=MagicMock()),
        patch("homeassistant.components.mqtt.async_publish", publish),
        patch("custom_components.jackery.schedule.REFRESH_DELAY", 0),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

        async def send(body):
            msg = MagicMock()
            msg.topic = f"hb/device/{_SN}/event"
            msg.payload = json.dumps({"type": 104, "body": body})
            coordinator._handle_message(msg)
            await hass.async_block_till_done()

        def entity_id(platform, key):
            return er.async_get(hass).async_get_entity_id(platform, DOMAIN, f"jackery_{_SN}_{key}")

        def written():
            """(actionType, task) of everything published except the list queries."""
            bodies = [json.loads(call.args[2]) for call in publish.call_args_list]
            return [
                (m["body"]["actionType"], m["body"]["tasks"][0])
                for m in bodies
                if m["type"] == 104 and m["body"]["actionType"] != 4
            ]

        def calendar():
            return hass.data[DATA_COMPONENT].get_entity(entity_id("calendar", "schedule"))

        yield send, entity_id, written, calendar, coordinator
        await hass.config_entries.async_unload(entry.entry_id)


def test_reply_is_translated_to_signed_power():
    plans = parse_tasks(_list(_task(), _task("222", "19:00", "19:15", mode=1, pw=400, loops="1000000", on=0)))
    assert [(p["power"], p["days"], p["enabled"]) for p in plans] == [(150, tuple(range(7)), True), (-400, (0,), False)]
    assert to_task(plans[1]) == _task("222", "19:00", "19:15", mode=1, pw=400, loops="1000000", on=0)


def test_only_list_replies_are_the_list():
    # a reply to a change carries the first entry only
    assert parse_tasks({"actionType": 1, "taskType": 2, "tasks": [_task()]}) is None
    assert parse_tasks({"actionType": 4, "taskType": 1, "tasks": []}) is None
    assert parse_tasks({"actionType": 4, "taskType": 2, "tasks": [{"tid": "1"}]}) == []


@pytest.mark.parametrize(
    ("title", "expected"),
    [("150", (150, True)), (" -400 W ", (-400, True)), ("−400w", (-400, True)), ("+20 W", (20, True)),
     ("-400 W ⏸", (-400, False)), ("150 ⏸️", (150, False))],
)
def test_titles(title, expected):
    assert parse_title(title) == expected


@pytest.mark.parametrize("title", ["", None, "Laden 400", "400 kW", "4,5", "- "])
def test_unusable_titles_are_rejected(title):
    with pytest.raises(ServiceValidationError):
        parse_title(title)


def test_title_round_trip():
    for power, enabled in ((150, True), (-2500, False)):
        assert parse_title(format_title({"power": power, "enabled": enabled})) == (power, enabled)


def test_rules():
    monday = datetime(2026, 12, 21, 12, 0)
    assert to_rrule(tuple(range(7))) == "FREQ=DAILY"
    assert parse_rrule("FREQ=DAILY", monday) == tuple(range(7))
    assert parse_rrule("FREQ=WEEKLY", monday) == (0,)
    assert parse_rrule(to_rrule((1, 4)), monday) == (1, 4)
    assert parse_rrule("FREQ=WEEKLY;INTERVAL=1;WKST=SU;BYDAY=SU,MO", monday) == (0, 6)
    for rule in (None, "", "FREQ=MONTHLY", "FREQ=DAILY;COUNT=3", "FREQ=DAILY;INTERVAL=2",
                 "FREQ=DAILY;UNTIL=20270101T000000Z", "FREQ=WEEKLY;BYDAY=1MO"):
        with pytest.raises(ServiceValidationError):
            parse_rrule(rule, monday)


def test_occurrences_over_midnight_and_on_chosen_days():
    plan = {"start": daytime(23, 50), "end": daytime(0, 10), "days": (0,)}
    result = occurrences(plan, date(2026, 12, 21), date(2026, 12, 28), dt_util.UTC)
    assert [(s.day, e.day) for s, e in result] == [(21, 22), (28, 29)]


async def test_entities_follow_the_list(hass):
    async with _running(hass) as (send, entity_id, _written, _calendar, _):
        assert entity_id("calendar", "schedule") is None
        await send(_list(_task()))
        assert hass.states.get(entity_id("number", "schedule_111_power")).state == "150"
        assert hass.states.get(entity_id("switch", "schedule_111_enabled")).state == "on"
        assert hass.states.get(entity_id("switch", "schedule_111_enabled")).attributes["id"] == "111"
        assert "00:30-08:00" in hass.states.get(entity_id("number", "schedule_111_power")).name
        # changed in the app: the values and the name follow
        await send(_list(_task(start="01:00", mode=1, pw=300, on=0)))
        state = hass.states.get(entity_id("number", "schedule_111_power"))
        assert state.state == "-300"
        assert "01:00-08:00" in state.name
        assert hass.states.get(entity_id("switch", "schedule_111_enabled")).state == "off"
        # deleted in the app: the entities go
        await send(_list())
        assert entity_id("number", "schedule_111_power") is None
        assert entity_id("switch", "schedule_111_enabled") is None
        assert entity_id("calendar", "schedule")


async def test_entities_of_schedules_deleted_while_stopped_are_removed(hass):
    def leftover(entry):
        er.async_get(hass).async_get_or_create(
            "number", DOMAIN, f"jackery_{_SN}_schedule_999_power", config_entry=entry
        )

    async with _running(hass, leftover) as (send, entity_id, *_):
        assert entity_id("number", "schedule_999_power")
        await send(_list(_task()))
        assert entity_id("number", "schedule_999_power") is None


async def test_slider_and_switch_write_the_complete_entry(hass):
    async with _running(hass) as (send, entity_id, written, *_):
        await send(_list(_task()))
        await hass.services.async_call(
            "number", "set_value",
            {"entity_id": entity_id("number", "schedule_111_power"), "value": -500}, blocking=True,
        )
        await hass.services.async_call(
            "switch", "turn_off", {"entity_id": entity_id("switch", "schedule_111_enabled")}, blocking=True
        )
        assert written() == [(1, _task(mode=1, pw=500)), (1, _task(mode=1, pw=500, on=0))]


async def test_actions_add_change_and_delete(hass):
    async with _running(hass) as (send, _entity_id, written, *_):
        await send(_list(_task()))
        await hass.services.async_call(
            DOMAIN, "set_schedule", {"power": -400, "start": "19:00", "end": "19:15", "days": ["mon", "sun"]},
            blocking=True,
        )
        action, task = written()[-1]
        assert action == 1
        assert len(task["tid"]) <= 12
        assert task == _task(task["tid"], "19:00", "19:15", mode=1, pw=400, loops="1000001")
        await hass.services.async_call(DOMAIN, "set_schedule", {"id": task["tid"], "power": 200}, blocking=True)
        assert written()[-1] == (1, _task(task["tid"], "19:00", "19:15", pw=200, loops="1000001"))
        await hass.services.async_call(DOMAIN, "delete_schedule", {"id": "111"}, blocking=True)
        assert written()[-1] == (2, _task())


@pytest.mark.parametrize(
    "data",
    [
        {"power": 0, "start": "10:00", "end": "11:00"},
        {"power": 2501, "start": "10:00", "end": "11:00"},
        {"power": -2501, "start": "10:00", "end": "11:00"},
        {"power": 100, "start": "10:00", "end": "10:00"},
        {"power": 100, "start": "07:59", "end": "09:00"},
        {"power": 100, "start": "23:00", "end": "00:31"},
        {"power": 100, "start": "07:00", "end": "09:00", "days": ["tue"]},
        {"power": 100, "start": "10:00", "end": "11:00", "days": []},
        {"power": 100, "start": "10:00"},
        {"power": 100, "start": "10:00", "end": "11:00", "id": "thirteenchars"},
    ],
)
async def test_what_the_device_would_drop_or_misread_is_rejected(hass, data):
    async with _running(hass) as (send, _entity_id, written, *_):
        await send(_list(_task()))
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(DOMAIN, "set_schedule", data, blocking=True)
        assert written() == []


async def test_limit_and_unknown_id(hass):
    async with _running(hass) as (send, _entity_id, written, *_):
        await send(_list(*[_task(str(n), f"{n:02}:00", f"{n:02}:30") for n in range(MAX_PLANS)]))
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN, "set_schedule", {"power": 100, "start": "22:00", "end": "22:30"}, blocking=True
            )
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(DOMAIN, "delete_schedule", {"id": "nope"}, blocking=True)
        assert written() == []


async def test_without_a_reply_nothing_is_written(hass):
    async with _running(hass) as (_send, _entity_id, written, *_):
        with pytest.raises(ServiceValidationError):
            await hass.services.async_call(
                DOMAIN, "set_schedule", {"power": 100, "start": "10:00", "end": "11:00"}, blocking=True
            )
        assert written() == []


async def test_an_unchanged_schedule_is_not_written_again(hass):
    async with _running(hass) as (send, _entity_id, written, _calendar, coordinator):
        await send(_list(_task()))
        same = {"start": daytime(0, 30), "end": daytime(8, 0), "power": 150, "days": tuple(range(7)), "enabled": True}
        assert await coordinator.schedules.async_save("111") == "111"
        assert await coordinator.schedules.async_save("111", **same) == "111"
        assert written() == []

        # every single difference is written
        for number, change in enumerate(
            [{"power": -150}, {"start": daytime(0, 31)}, {"end": daytime(8, 1)}, {"days": (0,)}, {"enabled": False}], 1
        ):
            await send(_list(_task()))
            await coordinator.schedules.async_save("111", **{**same, **change})
            assert len(written()) == number, change


def _event(title="-400 W", rrule="FREQ=DAILY", day=21, start=(19, 0), end=(19, 15)):
    tz = dt_util.get_default_time_zone()
    return {
        "summary": title,
        "rrule": rrule,
        "dtstart": datetime(2026, 12, day, *start, tzinfo=tz),
        "dtend": datetime(2026, 12, day, *end, tzinfo=tz),
    }


async def test_calendar_shows_series_and_writes_them(hass):
    async with _running(hass) as (send, _entity_id, written, calendar, _):
        await send(_list(_task(), _task("222", "19:00", "19:15", mode=1, pw=400, loops="1000000")))
        start = datetime(2026, 12, 21, tzinfo=dt_util.get_default_time_zone())
        events = await calendar().async_get_events(hass, start, start + timedelta(days=2))
        assert [(e.summary, e.uid, e.start.day) for e in events] == [
            ("150 W", "111", 21), ("-400 W", "222", 21), ("150 W", "111", 22)
        ]
        assert events[1].rrule == "FREQ=WEEKLY;BYDAY=MO"

        await calendar().async_create_event(**_event("250", start=(12, 0), end=(12, 30)))
        action, task = written()[-1]
        assert (action, task["mode"], task["pw"], task["start"], task["loops"]) == (1, 2, 250, "12:00", "1111111")

        await calendar().async_update_event("222", _event("-600 W ⏸"), "20261221T190000", "THISANDFUTURE")
        assert written()[-1] == (1, _task("222", "19:00", "19:15", mode=1, pw=600, on=0))

        await calendar().async_delete_event("111", "20261221T003000", "THISANDFUTURE")
        assert written()[-1][0] == 2


async def test_calendar_rejects_single_days_and_single_events(hass):
    async with _running(hass) as (send, _entity_id, written, calendar, _):
        await send(_list(_task()))
        for attempt in (
            calendar().async_delete_event("111", "20261221T003000", None),
            calendar().async_delete_event("111", "20261221T003000", ""),
            calendar().async_update_event("111", _event(), "20261221T003000", None),
            calendar().async_create_event(**_event(rrule=None)),
            calendar().async_create_event(**{**_event(), "dtstart": date(2026, 12, 21), "dtend": date(2026, 12, 22)}),
        ):
            with pytest.raises(ServiceValidationError):
                await attempt
        assert written() == []


async def test_switched_off_schedule_is_not_the_current_event(hass):
    async with _running(hass) as (send, _entity_id, _written, calendar, _):
        await send(_list(_task(on=0)))
        assert calendar().event is None


async def test_active_sensor_follows_the_work_mode(hass):
    async with _running(hass) as (send, entity_id, _written, _calendar, coordinator):
        coordinator._data_cache["workMode"] = 2
        await send(_list(_task()))
        sensor = entity_id("binary_sensor", "schedules_active")
        assert hass.states.get(sensor).state == "off"
        coordinator._data_cache["workMode"] = 4
        coordinator._distribute_data(coordinator._data_cache)
        await hass.async_block_till_done()
        assert hass.states.get(sensor).state == "on"


async def test_power_and_switch_are_unavailable_outside_the_custom_mode(hass):
    async with _running(hass) as (send, entity_id, _written, _calendar, coordinator):
        coordinator._data_cache["workMode"] = 2
        await send(_list(_task()))
        entities = [entity_id("number", "schedule_111_power"), entity_id("switch", "schedule_111_enabled")]
        assert [hass.states.get(e).state for e in entities] == ["unavailable", "unavailable"]
        assert hass.states.get(entity_id("calendar", "schedule")).state != "unavailable"
        coordinator._data_cache["workMode"] = 4
        coordinator._distribute_data(coordinator._data_cache)
        await hass.async_block_till_done()
        assert [hass.states.get(e).state for e in entities] == ["150", "on"]


async def test_named_schedule_is_created_then_changed(hass):
    # the pattern the README recommends for automations
    async with _running(hass) as (send, _entity_id, written, *_):
        await send(_list())
        await hass.services.async_call(
            DOMAIN, "set_schedule", {"id": "pv", "power": -100, "start": "10:00", "end": "16:00", "enabled": False},
            blocking=True,
        )
        assert written()[-1] == (1, _task("pv", "10:00", "16:00", mode=1, pw=100, on=0))
        await hass.services.async_call(DOMAIN, "set_schedule", {"id": "pv", "power": -900, "enabled": True}, blocking=True)
        assert written()[-1] == (1, _task("pv", "10:00", "16:00", mode=1, pw=900))


async def test_scheduled_charge_power_and_mac_show_the_status_values(hass):
    def existing(entry):
        er.async_get(hass).async_get_or_create("sensor", DOMAIN, f"jackery_{_SN}_ethernet_mac", config_entry=entry)

    async with _running(hass, existing) as (_send, entity_id, _written, _calendar, coordinator):
        msg = MagicMock()
        msg.topic = f"hb/device/{_SN}/status"
        msg.payload = json.dumps({"type": 106, "body": {"chargePlanPw": 400, "emac": "AA:BB:CC:00:11:22"}})
        coordinator._handle_message(msg)
        await hass.async_block_till_done()
        assert float(hass.states.get(entity_id("sensor", "charge_plan_power")).state) == 400
        assert hass.states.get(entity_id("sensor", "ethernet_mac")).state == "AA:BB:CC:00:11:22"
