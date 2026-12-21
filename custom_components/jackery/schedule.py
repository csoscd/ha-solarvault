"""Schedules of the custom mode over local MQTT (firmware command type 104).

A schedule charges or discharges with a fixed power between two times of day on the chosen weekdays.
Power is signed everywhere in Home Assistant: positive feeds into the house (discharge), negative draws
from the house grid (charge). Verified with firmware 1.6.0, see docs/LOCAL_PROTOCOL.md.
"""
from __future__ import annotations

import asyncio
import logging
import re
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta
from datetime import time as daytime
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

if TYPE_CHECKING:
    from .sensor import JackeryDataCoordinator

_LOGGER = logging.getLogger(__name__)

TYPE_SCHEDULE = 104
TASK_TYPE_SCHEDULE = 2
ACTION_SAVE = 1  # changes the entry with the same ID, otherwise adds one
ACTION_DELETE = 2
ACTION_LIST = 4
MODE_CHARGE = 1
MODE_DISCHARGE = 2

# The device stores any value, so the limit has to be enforced here
MAX_POWER = 2500
MAX_PLANS = 20
MAX_ID_LENGTH = 12
# Position in the "loops" string of the device, Monday first
WEEKDAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")
ALL_DAYS = tuple(range(7))
DISABLED_MARK = "⏸"
# Time the device gets to store a change before the list is read back
REFRESH_DELAY = 2.0

_TITLE = re.compile(rf"^\s*([+\-−–])?\s*(\d+)\s*[wW]?\s*({DISABLED_MARK}\ufe0f?)?\s*$")


def _error(key: str, **placeholders: str) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain="jackery", translation_key=key, translation_placeholders=placeholders or None
    )


def format_title(plan: dict[str, Any]) -> str:
    return f"{plan['power']} W" + ("" if plan["enabled"] else f" {DISABLED_MARK}")


def parse_title(title: Any) -> tuple[int, bool]:
    """Signed power and "enabled" of an event title such as ``-400 W``."""
    match = _TITLE.match(str(title or ""))
    if match is None:
        raise _error("schedule_invalid_title")
    sign, watts, disabled = match.groups()
    power = int(watts)
    return (-power if sign and sign != "+" else power), disabled is None


def parse_tasks(body: Any) -> list[dict[str, Any]] | None:
    """Return the schedules of a list reply, sorted by start; None if it is not one.

    Replies to a change carry only the first entry and must not be taken as the list.
    """
    if not isinstance(body, dict) or body.get("actionType") != ACTION_LIST:
        return None
    if body.get("taskType") != TASK_TYPE_SCHEDULE or not isinstance(body.get("tasks"), list):
        return None
    plans = []
    for item in body["tasks"]:
        try:
            mode = int(item["mode"])
            if mode not in (MODE_CHARGE, MODE_DISCHARGE):
                continue
            power = int(float(item["pw"]))
            plans.append(
                {
                    "id": str(item["tid"]),
                    "start": daytime.fromisoformat(item["start"]),
                    "end": daytime.fromisoformat(item["end"]),
                    "days": tuple(day for day, flag in enumerate(str(item["loops"])[:7]) if flag == "1"),
                    "power": -power if mode == MODE_CHARGE else power,
                    "enabled": int(item.get("sysSwitch", 1)) == 1,
                }
            )
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    return sorted(plans, key=lambda plan: (plan["start"], plan["id"]))


def to_task(plan: dict[str, Any]) -> dict[str, Any]:
    """The complete entry as the device expects it; missing fields would be stored as zero."""
    return {
        "tid": plan["id"],
        "loops": "".join("1" if day in plan["days"] else "0" for day in ALL_DAYS),
        "start": plan["start"].strftime("%H:%M"),
        "end": plan["end"].strftime("%H:%M"),
        "mode": MODE_CHARGE if plan["power"] < 0 else MODE_DISCHARGE,
        "pw": abs(plan["power"]),
        "sysSwitch": 1 if plan["enabled"] else 0,
    }


def _minutes(plan: dict[str, Any]) -> set[int]:
    start = plan["start"].hour * 60 + plan["start"].minute
    end = plan["end"].hour * 60 + plan["end"].minute
    if end <= start:
        end += 1440
    return {minute % 1440 for minute in range(start, end)}


def occurrences(plan: dict[str, Any], first: date, last: date, tz: Any) -> list[tuple[datetime, datetime]]:
    """Start and end of the plan on every one of its weekdays from ``first`` to ``last``."""
    result = []
    day = first
    while day <= last:
        if day.weekday() in plan["days"]:
            start = datetime.combine(day, plan["start"], tz)
            end_day = day + timedelta(days=1) if plan["end"] <= plan["start"] else day
            result.append((start, datetime.combine(end_day, plan["end"], tz)))
        day += timedelta(days=1)
    return result


class ScheduleManager:
    """Schedules of one SolarVault. ``supported`` once the device has answered the query."""

    def __init__(self, coordinator: JackeryDataCoordinator) -> None:
        self._coordinator = coordinator
        self._listeners: list[Callable[[], None]] = []
        self._change_listeners: list[Callable[[], None]] = []
        self.supported = False
        self.plans: list[dict[str, Any]] = []

    @property
    def hass(self) -> HomeAssistant:
        return self._coordinator.hass

    def add_listener(self, create_entities: Callable[[], None]) -> None:
        """Call ``create_entities`` once, as soon as the device is known to support schedules."""
        if self.supported:
            create_entities()
        else:
            self._listeners.append(create_entities)

    def add_change_listener(self, sync: Callable[[], None]) -> None:
        """Call ``sync`` for every new list, for entities which exist once per schedule."""
        self._change_listeners.append(sync)
        if self.supported:
            sync()

    def handle_reply(self, body: Any) -> None:
        plans = parse_tasks(body)
        if plans is None:
            return
        self._store(plans)
        if not self.supported:
            self.supported = True
            for create_entities in self._listeners:
                create_entities()
            self._listeners.clear()
        for sync in self._change_listeners:
            sync()

    def _store(self, plans: list[dict[str, Any]]) -> None:
        self.plans = plans
        self._coordinator._data_cache["schedules"] = plans

    def get(self, plan_id: str) -> dict[str, Any] | None:
        return next((plan for plan in self.plans if plan["id"] == plan_id), None)

    async def async_query(self) -> None:
        await self._coordinator.async_publish_action(
            TYPE_SCHEDULE, {"actionType": ACTION_LIST, "taskType": TASK_TYPE_SCHEDULE}
        )

    async def async_save(
        self,
        plan_id: str | None = None,
        *,
        start: daytime | None = None,
        end: daytime | None = None,
        power: int | None = None,
        days: tuple[int, ...] | None = None,
        enabled: bool | None = None,
    ) -> str:
        """Add a schedule, or change the one with this ID; omitted values are kept."""
        self._require_support()
        plan_id = str(plan_id) if plan_id else self._new_id()
        if not plan_id.isascii() or len(plan_id) > MAX_ID_LENGTH:
            raise _error("schedule_invalid_id", max=str(MAX_ID_LENGTH))
        old = self.get(plan_id)
        plan: dict[str, Any] = dict(old) if old else {"id": plan_id, "days": ALL_DAYS, "enabled": True}
        changes = {"start": start, "end": end, "power": power, "days": days, "enabled": enabled}
        plan.update({key: value for key, value in changes.items() if value is not None})
        if any(key not in plan for key in ("start", "end", "power")):
            raise _error("schedule_incomplete")
        plan["start"] = plan["start"].replace(second=0, microsecond=0, tzinfo=None)
        plan["end"] = plan["end"].replace(second=0, microsecond=0, tzinfo=None)
        plan["days"] = tuple(sorted(set(plan["days"])))
        # The device rewrites its flash for every save, also if nothing differs from the list read every 30 s
        if plan == old:
            return plan_id
        self._validate(plan)

        await self._async_send(ACTION_SAVE, plan)
        others = [item for item in self.plans if item["id"] != plan_id]
        await self._async_apply(sorted([*others, plan], key=lambda item: (item["start"], item["id"])))
        return plan_id

    async def async_delete(self, plan_id: str) -> None:
        self._require_support()
        plan = self.get(plan_id)
        if plan is None:
            raise _error("schedule_unknown_id", id=plan_id)
        await self._async_send(ACTION_DELETE, plan)
        await self._async_apply([item for item in self.plans if item["id"] != plan_id])

    def _validate(self, plan: dict[str, Any]) -> None:
        if not 0 < abs(plan["power"]) <= MAX_POWER:
            raise _error("schedule_invalid_power", max=str(MAX_POWER))
        if plan["start"] == plan["end"]:
            raise _error("schedule_same_start_end")
        if not plan["days"]:
            raise _error("schedule_no_day")
        others = [item for item in self.plans if item["id"] != plan["id"]]
        if len(others) >= MAX_PLANS:
            raise _error("schedule_too_many", max=str(MAX_PLANS))
        # The device compares the times only, not the weekdays, and drops the new entry without a reply
        for other in others:
            if _minutes(plan) & _minutes(other):
                raise _error("schedule_overlap", other=f"{other['start']:%H:%M}-{other['end']:%H:%M}")

    def _new_id(self) -> str:
        number = int(time.time())
        while self.get(str(number)) is not None:
            number += 1
        return str(number)

    def _require_support(self) -> None:
        if not self.supported:
            raise _error("schedule_not_supported")

    async def _async_send(self, action: int, plan: dict[str, Any]) -> None:
        await self._coordinator.async_publish_action(
            TYPE_SCHEDULE, {"actionType": action, "taskType": TASK_TYPE_SCHEDULE, "tasks": [to_task(plan)]}
        )

    async def _async_apply(self, plans: list[dict[str, Any]]) -> None:
        """Show the change at once, then read back what the device really stored."""
        self._store(plans)
        for sync in self._change_listeners:
            sync()
        self._coordinator._distribute_data(self._coordinator._data_cache)
        await asyncio.sleep(REFRESH_DELAY)
        await self.async_query()
