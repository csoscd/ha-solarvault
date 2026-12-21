"""Jackery binary sensors."""
from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import BinarySensorDeviceClass, BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.util import dt as dt_util

from . import DOMAIN
from .storm_entity import JackeryStormEntity


async def async_setup_entry(
    hass: HomeAssistant, config_entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    """Add the storm warning sensor once the device has answered the plan query."""
    coordinator = hass.data[DOMAIN][config_entry.entry_id]["coordinator"]
    coordinator.schedules.add_listener(
        lambda: async_add_entities([JackeryScheduleActiveSensor(coordinator, config_entry.entry_id)])
    )
    coordinator.storm.add_listener(
        lambda: async_add_entities([JackeryStormRunningSensor(coordinator, config_entry.entry_id)])
    )


class JackeryStormRunningSensor(JackeryStormEntity, BinarySensorEntity):
    """On while a plan is running and the storm warning switch is on."""

    _key = "storm_warning_running"
    _attr_device_class = BinarySensorDeviceClass.RUNNING
    _attr_icon = "mdi:weather-lightning-rainy"

    @property
    def is_on(self) -> bool:
        return self._coordinator.storm.running_plan is not None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        plan = self._coordinator.storm.running_plan
        if plan is None:
            return {}
        return {
            "id": plan["id"],
            "start": dt_util.utc_from_timestamp(plan["start"]).isoformat(),
            "end": dt_util.utc_from_timestamp(plan["end"]).isoformat(),
        }


class JackeryScheduleActiveSensor(JackeryStormEntity, BinarySensorEntity):
    """On in the custom mode, the only mode in which the device executes schedules."""

    _key = "schedules_active"
    _attr_icon = "mdi:calendar-check-outline"

    @property
    def is_on(self) -> bool | None:
        mode = self._coordinator._data_cache.get("workMode")
        return None if mode is None else str(mode) == "4"
