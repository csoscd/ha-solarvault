"""Calendars: storm warning plans and schedules."""
from __future__ import annotations

from datetime import datetime
from typing import Any

from homeassistant.components.calendar import CalendarEntity, CalendarEntityFeature, CalendarEvent
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import DOMAIN
from .schedule_calendar import JackeryScheduleCalendar
from .storm_entity import JackeryStormEntity

_SUMMARY = {"de": "Sturmwarnung", "fr": "Alerte tempête"}


async def async_setup_entry(
    hass: HomeAssistant, config_entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add each calendar once the device has answered the query for it."""
    coordinator = hass.data[DOMAIN][config_entry.entry_id]["coordinator"]
    coordinator.storm.add_listener(
        lambda: async_add_entities([JackeryStormCalendar(coordinator, config_entry.entry_id)])
    )
    coordinator.schedules.add_listener(
        lambda: async_add_entities([JackeryScheduleCalendar(coordinator, config_entry.entry_id)])
    )


def _timestamps(event: dict[str, Any]) -> tuple[int, int]:
    """Start and end of an event; the device knows neither all-day nor recurring events."""
    start, end = event.get("dtstart"), event.get("dtend")
    if event.get("rrule") or not isinstance(start, datetime) or not isinstance(end, datetime):
        raise ServiceValidationError(translation_domain=DOMAIN, translation_key="storm_only_single_events")
    return int(dt_util.as_utc(start).timestamp()), int(dt_util.as_utc(end).timestamp())


class JackeryStormCalendar(JackeryStormEntity, CalendarEntity):
    """Every storm warning plan is one event. The device stores no title."""

    _key = "storm_warning"
    _attr_icon = "mdi:weather-lightning"
    _attr_supported_features = (
        CalendarEntityFeature.CREATE_EVENT
        | CalendarEntityFeature.DELETE_EVENT
        | CalendarEntityFeature.UPDATE_EVENT
    )

    def _to_event(self, plan: dict[str, Any]) -> CalendarEvent:
        language = self.hass.config.language if self.hass else "en"
        return CalendarEvent(
            summary=_SUMMARY.get(language, "Storm warning"),
            start=dt_util.as_local(dt_util.utc_from_timestamp(plan["start"])),
            end=dt_util.as_local(dt_util.utc_from_timestamp(plan["end"])),
            uid=plan["id"],
        )

    @property
    def event(self) -> CalendarEvent | None:
        """The running or next plan."""
        now = dt_util.utcnow().timestamp()
        plan = next((item for item in self._coordinator.storm.plans if item["end"] > now), None)
        return None if plan is None else self._to_event(plan)

    async def async_get_events(
        self, hass: HomeAssistant, start_date: datetime, end_date: datetime
    ) -> list[CalendarEvent]:
        return [
            self._to_event(plan)
            for plan in self._coordinator.storm.plans
            if plan["end"] > start_date.timestamp() and plan["start"] < end_date.timestamp()
        ]

    async def async_create_event(self, **kwargs: Any) -> None:
        await self._coordinator.storm.async_set(*_timestamps(kwargs))

    async def async_update_event(
        self, uid: str, event: dict[str, Any], recurrence_id: str | None = None, recurrence_range: str | None = None
    ) -> None:
        await self._coordinator.storm.async_set(*_timestamps(event), alert_id=uid)

    async def async_delete_event(
        self, uid: str, recurrence_id: str | None = None, recurrence_range: str | None = None
    ) -> None:
        await self._coordinator.storm.async_delete(uid)

    def _update_from_coordinator(self, data: dict) -> None:
        super()._update_from_coordinator(data)
        # pushes the new list to an open calendar view (not available on older HA)
        notify = getattr(self, "async_update_event_listeners", None)
        if callable(notify):
            notify()
