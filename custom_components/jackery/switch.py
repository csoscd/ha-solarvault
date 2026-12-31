"""Jackery Switch Platform."""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components import persistent_notification
from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from . import DOMAIN
from .schedule_entity import JackeryScheduleSwitch, follow_schedules
from .sensor import (
    COMM_MODE_LABELS,
    plug_comm_mode,
    plug_mqtt_control_allowed,
    should_create_plug_switch,
    via_device_info,
)

if TYPE_CHECKING:
    from .sensor import JackeryDataCoordinator

_LOGGER = logging.getLogger(__name__)


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Jackery switches."""
    coordinator = hass.data[DOMAIN][config_entry.entry_id]["coordinator"]
    if coordinator is None:
        _LOGGER.warning("Coordinator not ready for switches")
        return

    # Register callback for dynamic switch entities
    def add_switch_entities_callback(new_entities):
        async_add_entities(new_entities)
    coordinator.add_switch_entities_callback = add_switch_entities_callback

    def add_storm_switch() -> None:
        device_sn = coordinator._device_sn or config_entry.entry_id
        # replaces the read-only sensor of the same name
        registry = er.async_get(hass)
        old = registry.async_get_entity_id("sensor", DOMAIN, f"jackery_{device_sn}_storm_warning_active")
        if old:
            registry.async_remove(old)
        async_add_entities(
            [
                JackeryStormSwitch(
                    key="wps",
                    translation_key="storm_warning",
                    coordinator=coordinator,
                    config_entry_id=config_entry.entry_id,
                )
            ]
        )

    coordinator.storm.add_listener(add_storm_switch)
    follow_schedules(
        coordinator,
        config_entry.entry_id,
        "switch",
        lambda plan_id: JackeryScheduleSwitch(coordinator, config_entry.entry_id, plan_id),
        async_add_entities,
    )

    entities: list[SwitchEntity] = []

    # Main device switches
    entities.extend(
        [
            JackeryMainSwitch(
                key="isAutoStandby",
                translation_key="auto_standby_allowed",
                coordinator=coordinator,
                config_entry_id=config_entry.entry_id,
            ),
            JackeryMainSwitch(
                key="swEps",
                translation_key="eps_switch",
                coordinator=coordinator,
                config_entry_id=config_entry.entry_id,
            ),
            JackeryOptimisticSwitch(
                key="offGridDown",
                translation_key="off_grid_fallback",  # name: Off-Grid Auto Shutdown (key kept for existing entities)
                coordinator=coordinator,
                config_entry_id=config_entry.entry_id,
            ),
            JackeryForceChargeSwitch(
                key="socForceChg",
                translation_key="force_charge",
                coordinator=coordinator,
                config_entry_id=config_entry.entry_id,
            ),
            JackeryFollowMeterSwitch(
                key="isFollowMeterPw",
                translation_key="follow_meter_power",
                coordinator=coordinator,
                config_entry_id=config_entry.entry_id,
            ),
        ]
    )

    # Add any existing sub-devices as switches (smart plugs only)
    for item in coordinator.get_subdevices():
        sn = item.get("deviceSn") or item.get("sn")
        dev_type = item.get("devType")
        if sn and should_create_plug_switch(item):
            entities.append(
                JackeryPlugSwitch(
                    plug_sn=sn,
                    dev_type=dev_type,
                    coordinator=coordinator,
                    config_entry_id=config_entry.entry_id,
                )
            )

    if entities:
        async_add_entities(entities)


class JackeryPlugSwitch(SwitchEntity):
    """Jackery Smart Plug Switch."""

    def __init__(
        self,
        plug_sn: str,
        dev_type: int,
        coordinator: JackeryDataCoordinator,
        config_entry_id: str,
    ) -> None:
        """Initialize."""
        self._plug_sn = plug_sn
        self._dev_type = dev_type
        self._coordinator = coordinator
        self._raw_data: dict[str, Any] = {}

        self._attr_name = "Switch"
        self._attr_unique_id = f"jackery_plug_{plug_sn}_switch"
        self._attr_has_entity_name = True

        main_device_id = coordinator._device_sn or config_entry_id
        self._attr_device_info = {
            "identifiers": {(DOMAIN, f"sub_{plug_sn}")},
            **via_device_info(coordinator.hass, config_entry_id, main_device_id),
            "name": f"Jackery Plug {plug_sn}",
            "manufacturer": "Jackery",
            "model": f"Sub-device Type {dev_type}",
        }

    @property
    def should_poll(self) -> bool:
        return False

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._coordinator.register_sensor(f"plug_switch_{self._plug_sn}", self)

    async def async_will_remove_from_hass(self) -> None:
        self._coordinator.unregister_sensor(f"plug_switch_{self._plug_sn}")
        await super().async_will_remove_from_hass()

    def _plug_item(self) -> dict[str, Any]:
        """Return plug data, merging entity snapshot with coordinator cache (cache wins)."""
        cached = self._coordinator.get_plug_item(self._plug_sn)
        if cached:
            return {**self._raw_data, **cached}
        return dict(self._raw_data)

    def _update_from_coordinator(self, data: dict) -> None:
        my_plug = self._coordinator.get_plug_item(self._plug_sn)
        if not my_plug:
            plugs = data.get("plugs") or data.get("plug")
            if plugs and isinstance(plugs, list):
                my_plug = next(
                    (p for p in plugs if isinstance(p, dict)
                     and (p.get("sn") == self._plug_sn or p.get("deviceSn") == self._plug_sn)),
                    None,
                )
        if not my_plug:
            return

        self._raw_data = dict(my_plug)
        val = my_plug.get("sysSwitch")
        if val is None:
            val = my_plug.get("switchSta")
        if val is not None:
            try:
                self._attr_is_on = bool(int(val))
            except (TypeError, ValueError, OverflowError):
                return
        self._attr_available = True
        self.async_write_ha_state()

    async def _ensure_mqtt_controllable(self) -> None:
        """Block control when plug is cloud-connected (commMode=2); show persistent notification."""
        allowed, reason = plug_mqtt_control_allowed(self._plug_item())
        if not allowed:
            persistent_notification.async_create(
                self.hass,
                message=reason,
                title="Jackery Smart Plug",
                notification_id=f"jackery_plug_{self._plug_sn}_mqtt_blocked",
            )
            raise HomeAssistantError(reason)

    async def async_toggle(self, **kwargs: Any) -> None:
        await self._ensure_mqtt_controllable()
        await self._coordinator.async_control_subdevice_switch(
            plug_sn=self._plug_sn,
            dev_type=self._dev_type,
            is_on=not self.is_on,
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._ensure_mqtt_controllable()
        await self._coordinator.async_control_subdevice_switch(
            plug_sn=self._plug_sn,
            dev_type=self._dev_type,
            is_on=True,
        )

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._ensure_mqtt_controllable()
        await self._coordinator.async_control_subdevice_switch(
            plug_sn=self._plug_sn,
            dev_type=self._dev_type,
            is_on=False,
        )

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        raw = self._plug_item()
        mode = plug_comm_mode(raw)
        mqtt_ok, mqtt_block_reason = plug_mqtt_control_allowed(raw)
        switchval = raw.get("switchSta") if raw.get("switchSta") is not None else raw.get("sysSwitch")
        return {
            "plug_sn": self._plug_sn,
            "dev_type": self._dev_type,
            "commState": raw.get("commState"),
            "commMode": mode,
            "commMode_label": COMM_MODE_LABELS.get(mode) if mode is not None else None,
            "mqtt_controllable": mqtt_ok,
            "mqtt_control_block_reason": mqtt_block_reason or None,
            "scanName": raw.get("scanName") or raw.get("name"),
            "switchSta": switchval,
            "outPw": raw.get("outPw"),
            "inPw": raw.get("inPw"),
            "raw_data": raw,
        }


class JackeryMainSwitch(SwitchEntity):
    """Main device switch (cmd=5)."""

    def __init__(
        self,
        key: str,
        coordinator: JackeryDataCoordinator,
        config_entry_id: str,
        translation_key: str | None = None,
        name: str | None = None,
    ) -> None:
        self._key = key
        self._coordinator = coordinator
        device_sn = coordinator._device_sn or config_entry_id
        self._attr_unique_id = f"jackery_{device_sn}_switch_{key}"
        self._attr_has_entity_name = True
        if translation_key:
            self._attr_translation_key = translation_key
        elif name:
            self._attr_name = name
        self._attr_device_info = {
            "identifiers": {(DOMAIN, device_sn)},
            "name": "Jackery",
            "manufacturer": "Jackery",
            "model": "Energy Monitor",
        }

    @property
    def should_poll(self) -> bool:
        return False

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._coordinator.register_sensor(f"main_switch_{self._key}", self)

    async def async_will_remove_from_hass(self) -> None:
        self._coordinator.unregister_sensor(f"main_switch_{self._key}")
        await super().async_will_remove_from_hass()

    def _update_from_coordinator(self, data: dict) -> None:
        if self._key not in data:
            return
        val = data.get(self._key)
        if val is None:
            return
        try:
            self._attr_is_on = bool(int(val))
        except (TypeError, ValueError, OverflowError):
            return
        self._attr_available = True
        self.async_write_ha_state()

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._coordinator.async_control_main_device({self._key: 1})

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._coordinator.async_control_main_device({self._key: 0})


class JackeryOptimisticSwitch(JackeryMainSwitch):
    """Main device switch with optimistic state updates (cmd=5)."""

    async def async_turn_on(self, **kwargs: Any) -> None:
        self._attr_is_on = True
        self.async_write_ha_state()
        self._coordinator._data_cache[self._key] = 1
        await self._coordinator.async_control_main_device({self._key: 1})

    async def async_turn_off(self, **kwargs: Any) -> None:
        self._attr_is_on = False
        self.async_write_ha_state()
        self._coordinator._data_cache[self._key] = 0
        await self._coordinator.async_control_main_device({self._key: 0})


class JackeryStormSwitch(JackeryOptimisticSwitch):
    """The app's storm warning setting; plans only charge while it is on."""

    _attr_icon = "mdi:weather-lightning"

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self._update_from_coordinator(self._coordinator._data_cache)


class JackeryFollowMeterSwitch(JackeryOptimisticSwitch):
    """'Zähler folgen' switch — only available when workModel=4 (Benutzerdefiniert).

    Writing isFollowMeterPw=1 activates Follow-Meter mode within workModel=4.
    This entity becomes unavailable when workMode != 4 to signal that the setting
    has no effect in other operating modes.
    """

    def _update_from_coordinator(self, data: dict) -> None:
        work_mode = data.get("workMode")
        if work_mode is not None:
            try:
                if int(work_mode) != 4:
                    self._attr_available = False
                    self.async_write_ha_state()
                    return
                self._attr_available = True
            except (TypeError, ValueError):
                pass

        if self._key not in data:
            return
        val = data.get(self._key)
        if val is None:
            return
        try:
            self._attr_is_on = bool(int(val))
        except (TypeError, ValueError, OverflowError):
            return
        self._attr_available = True
        self.async_write_ha_state()


class JackeryForceChargeSwitch(JackeryOptimisticSwitch):
    """Force Charge switch — only available when ability bit 11 is set.

    The Jackery app hides the Force Charge toggle unless ability bit 11 is set
    (confirmed via APK decompile v2.4.1, ChargeDischargeLimitActivity / HomeBody.C0()).
    Devices without this capability (e.g. older firmware) report ability without bit 11,
    so this entity is marked unavailable to avoid sending unsupported commands.
    When ability is not yet known (no type-106 received), the entity remains available
    (fail-open) so users with supported hardware are not blocked on startup.
    """

    _ABILITY_BIT = 11

    def _update_from_coordinator(self, data: dict) -> None:
        ability = data.get("ability")
        if ability is not None:
            try:
                if not ((int(ability) >> self._ABILITY_BIT) & 1):
                    self._attr_available = False
                    self.async_write_ha_state()
                    return
            except (TypeError, ValueError):
                pass
        super()._update_from_coordinator(data)
