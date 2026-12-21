"""Actions for storm warning plans and schedules."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

from .schedule import WEEKDAYS

SERVICE_SET = "set_storm_warning"
SERVICE_DELETE = "delete_storm_warning"
SERVICE_SET_SCHEDULE = "set_schedule"
SERVICE_DELETE_SCHEDULE = "delete_schedule"
_DOMAIN = "jackery"

SET_SCHEMA = vol.Schema(
    {
        vol.Required("start"): cv.datetime,
        vol.Required("end"): cv.datetime,
        vol.Optional("id"): cv.string,
        vol.Optional("config_entry_id"): cv.string,
    }
)
DELETE_SCHEMA = vol.Schema({vol.Required("id"): cv.string, vol.Optional("config_entry_id"): cv.string})


SET_SCHEDULE_SCHEMA = vol.Schema(
    {
        vol.Optional("id"): cv.string,
        vol.Optional("power"): vol.Coerce(int),
        vol.Optional("start"): cv.time,
        vol.Optional("end"): cv.time,
        vol.Optional("days"): vol.All(cv.ensure_list, [vol.In(WEEKDAYS)]),
        vol.Optional("enabled"): cv.boolean,
        vol.Optional("config_entry_id"): cv.string,
    }
)


def _coordinator(hass: HomeAssistant, call: ServiceCall):
    """The SolarVault the call is meant for; naming it is only needed with more than one."""
    entries = {
        entry_id: data["coordinator"] for entry_id, data in hass.data.get(_DOMAIN, {}).items() if data.get("coordinator")
    }
    wanted = call.data.get("config_entry_id")
    if wanted is None and len(entries) == 1:
        wanted = next(iter(entries))
    if wanted not in entries:
        raise ServiceValidationError(translation_domain=_DOMAIN, translation_key="storm_select_device")
    return entries[wanted]


def async_register_services(hass: HomeAssistant) -> None:
    """Register the actions once for all config entries."""
    if hass.services.has_service(_DOMAIN, SERVICE_SET):
        return

    async def set_storm_warning(call: ServiceCall) -> None:
        await _coordinator(hass, call).storm.async_set(
            int(dt_util.as_utc(call.data["start"]).timestamp()),
            int(dt_util.as_utc(call.data["end"]).timestamp()),
            alert_id=call.data.get("id"),
        )

    async def delete_storm_warning(call: ServiceCall) -> None:
        await _coordinator(hass, call).storm.async_delete(call.data["id"])

    async def set_schedule(call: ServiceCall) -> None:
        days = call.data.get("days")
        await _coordinator(hass, call).schedules.async_save(
            call.data.get("id"),
            start=call.data.get("start"),
            end=call.data.get("end"),
            power=call.data.get("power"),
            days=None if days is None else tuple(WEEKDAYS.index(day) for day in days),
            enabled=call.data.get("enabled"),
        )

    async def delete_schedule(call: ServiceCall) -> None:
        await _coordinator(hass, call).schedules.async_delete(call.data["id"])

    hass.services.async_register(_DOMAIN, SERVICE_SET_SCHEDULE, set_schedule, schema=SET_SCHEDULE_SCHEMA)
    hass.services.async_register(_DOMAIN, SERVICE_DELETE_SCHEDULE, delete_schedule, schema=DELETE_SCHEMA)
    hass.services.async_register(_DOMAIN, SERVICE_SET, set_storm_warning, schema=SET_SCHEMA)
    hass.services.async_register(_DOMAIN, SERVICE_DELETE, delete_storm_warning, schema=DELETE_SCHEMA)


def async_remove_services(hass: HomeAssistant) -> None:
    """Remove the actions with the last config entry."""
    hass.services.async_remove(_DOMAIN, SERVICE_SET)
    hass.services.async_remove(_DOMAIN, SERVICE_DELETE)
    hass.services.async_remove(_DOMAIN, SERVICE_SET_SCHEDULE)
    hass.services.async_remove(_DOMAIN, SERVICE_DELETE_SCHEDULE)
