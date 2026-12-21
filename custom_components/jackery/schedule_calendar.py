"""Schedules of the custom mode as a calendar."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEntityFeature, CalendarEvent
from homeassistant.util import dt as dt_util

from .schedule import ALL_DAYS, _error, format_title, occurrences, parse_title
from .storm_entity import JackeryStormEntity

_BYDAY = ("MO", "TU", "WE", "TH", "FR", "SA", "SU")
# The only value the frontend sends which changes a whole series
_WHOLE_SERIES = "THISANDFUTURE"


def to_rrule(days: tuple[int, ...]) -> str:
    if len(days) == len(ALL_DAYS):
        return "FREQ=DAILY"
    return "FREQ=WEEKLY;BYDAY=" + ",".join(_BYDAY[day] for day in days)


def parse_rrule(rrule: str | None, start: datetime) -> tuple[int, ...]:
    """Weekdays of a rule; the device only repeats daily or weekly, without an end."""
    if not rrule:
        raise _error("schedule_repeat_required")
    parts = dict(part.split("=", 1) for part in rrule.upper().split(";") if "=" in part)
    frequency = parts.pop("FREQ", None)
    interval = parts.pop("INTERVAL", "1")
    parts.pop("WKST", None)
    byday = parts.pop("BYDAY", None)
    if frequency not in ("DAILY", "WEEKLY") or interval != "1" or parts:
        raise _error("schedule_repeat_unsupported")
    if byday is None:
        return ALL_DAYS if frequency == "DAILY" else (start.weekday(),)
    try:
        return tuple(sorted({_BYDAY.index(name) for name in byday.split(",")}))
    except ValueError as err:
        raise _error("schedule_repeat_unsupported") from err


def _values(event: dict[str, Any]) -> dict[str, Any]:
    start, end = event.get("dtstart"), event.get("dtend")
    if not isinstance(start, datetime) or not isinstance(end, datetime) or not timedelta() < end - start < timedelta(1):
        raise _error("schedule_times")
    start, end = dt_util.as_local(start), dt_util.as_local(end)
    power, enabled = parse_title(event.get("summary"))
    return {
        "start": start.time(),
        "end": end.time(),
        "days": parse_rrule(event.get("rrule"), start),
        "power": power,
        "enabled": enabled,
    }


def _require_series(recurrence_id: str | None, recurrence_range: str | None) -> None:
    if recurrence_id and recurrence_range != _WHOLE_SERIES:
        raise _error("schedule_only_series")


class JackeryScheduleCalendar(JackeryStormEntity, CalendarEntity):
    """Every schedule is a series; the title is its signed power."""

    _key = "schedule"
    _attr_icon = "mdi:calendar-clock"
    _attr_supported_features = (
        CalendarEntityFeature.CREATE_EVENT
        | CalendarEntityFeature.DELETE_EVENT
        | CalendarEntityFeature.UPDATE_EVENT
    )

    def _events(self, first: datetime, last: datetime) -> list[CalendarEvent]:
        tz = dt_util.get_default_time_zone()
        events = [
            CalendarEvent(
                summary=format_title(plan),
                start=start,
                end=end,
                uid=plan["id"],
                rrule=to_rrule(plan["days"]),
                recurrence_id=start.strftime("%Y%m%dT%H%M%S"),
            )
            for plan in self._coordinator.schedules.plans
            for start, end in occurrences(
                plan, dt_util.as_local(first).date() - timedelta(days=1), dt_util.as_local(last).date(), tz
            )
            if end > first and start < last
        ]
        return sorted(events, key=lambda event: event.start)

    @property
    def event(self) -> CalendarEvent | None:
        """The running or next switched on schedule."""
        now = dt_util.now()
        enabled = {plan["id"] for plan in self._coordinator.schedules.plans if plan["enabled"]}
        return next((item for item in self._events(now, now + timedelta(days=8)) if item.uid in enabled), None)

    async def async_get_events(self, hass: Any, start_date: datetime, end_date: datetime) -> list[CalendarEvent]:
        return self._events(start_date, end_date)

    async def async_create_event(self, **kwargs: Any) -> None:
        await self._coordinator.schedules.async_save(**_values(kwargs))

    async def async_update_event(
        self, uid: str, event: dict[str, Any], recurrence_id: str | None = None, recurrence_range: str | None = None
    ) -> None:
        _require_series(recurrence_id, recurrence_range)
        await self._coordinator.schedules.async_save(uid, **_values(event))

    async def async_delete_event(
        self, uid: str, recurrence_id: str | None = None, recurrence_range: str | None = None
    ) -> None:
        _require_series(recurrence_id, recurrence_range)
        await self._coordinator.schedules.async_delete(uid)

    def _update_from_coordinator(self, data: dict) -> None:
        super()._update_from_coordinator(data)
        # pushes the new list to an open calendar view (not available on older HA)
        notify = getattr(self, "async_update_event_listeners", None)
        if callable(notify):
            notify()
