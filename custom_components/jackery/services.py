"""Actions for storm warning plans."""
from __future__ import annotations

import voluptuous as vol
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import config_validation as cv
from homeassistant.util import dt as dt_util

SERVICE_SET = "set_storm_warning"
SERVICE_DELETE = "delete_storm_warning"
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


def _storm_manager(hass: HomeAssistant, call: ServiceCall):
    """The SolarVault the call is meant for; naming it is only needed with more than one."""
    entries = {
        entry_id: data["coordinator"] for entry_id, data in hass.data.get(_DOMAIN, {}).items() if data.get("coordinator")
    }
    wanted = call.data.get("config_entry_id")
    if wanted is None and len(entries) == 1:
        wanted = next(iter(entries))
    if wanted not in entries:
        raise ServiceValidationError(translation_domain=_DOMAIN, translation_key="storm_select_device")
    return entries[wanted].storm


def async_register_services(hass: HomeAssistant) -> None:
    """Register the actions once for all config entries."""
    if hass.services.has_service(_DOMAIN, SERVICE_SET):
        return

    async def set_storm_warning(call: ServiceCall) -> None:
        await _storm_manager(hass, call).async_set(
            int(dt_util.as_utc(call.data["start"]).timestamp()),
            int(dt_util.as_utc(call.data["end"]).timestamp()),
            alert_id=call.data.get("id"),
        )

    async def delete_storm_warning(call: ServiceCall) -> None:
        await _storm_manager(hass, call).async_delete(call.data["id"])

    hass.services.async_register(_DOMAIN, SERVICE_SET, set_storm_warning, schema=SET_SCHEMA)
    hass.services.async_register(_DOMAIN, SERVICE_DELETE, delete_storm_warning, schema=DELETE_SCHEMA)


def async_remove_services(hass: HomeAssistant) -> None:
    """Remove the actions with the last config entry."""
    hass.services.async_remove(_DOMAIN, SERVICE_SET)
    hass.services.async_remove(_DOMAIN, SERVICE_DELETE)
