"""Common base of the storm warning entities."""
from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.helpers.entity import Entity

from . import DOMAIN

if TYPE_CHECKING:
    from .sensor import JackeryDataCoordinator


class JackeryStormEntity(Entity):
    """Entity on the main device which follows the plan list."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _key: str

    def __init__(self, coordinator: JackeryDataCoordinator, config_entry_id: str) -> None:
        self._coordinator = coordinator
        device_sn = coordinator._device_sn or config_entry_id
        self._attr_unique_id = f"jackery_{device_sn}_{self._key}"
        self._attr_translation_key = self._key
        self._attr_device_info = {"identifiers": {(DOMAIN, device_sn)}}

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._coordinator.register_sensor(self._key, self)

    async def async_will_remove_from_hass(self) -> None:
        self._coordinator.unregister_sensor(self._key)
        await super().async_will_remove_from_hass()

    def _update_from_coordinator(self, data: dict) -> None:
        self._attr_available = True
        self.async_write_ha_state()
