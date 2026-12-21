"""One power slider and one switch per schedule."""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.components.switch import SwitchEntity
from homeassistant.const import UnitOfPower
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.entity import Entity
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .schedule import MAX_POWER
from .storm_entity import JackeryStormEntity


class JackeryScheduleEntity(JackeryStormEntity):
    """Value of one schedule, named after its times."""

    _suffix: str

    def __init__(self, coordinator: Any, config_entry_id: str, plan_id: str) -> None:
        self._key = f"schedule_{plan_id}_{self._suffix}"
        super().__init__(coordinator, config_entry_id)
        self._plan_id = plan_id
        self._attr_translation_key = f"schedule_{self._suffix}"
        self._set_name()

    @property
    def _plan(self) -> dict[str, Any] | None:
        return self._coordinator.schedules.get(self._plan_id)

    @property
    def available(self) -> bool:
        """Like "follow meter": not usable while the work mode ignores schedules."""
        mode = self._coordinator._data_cache.get("workMode")
        return mode is None or str(mode) == "4"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """The ID which the actions need."""
        return {"id": self._plan_id}

    def _set_name(self) -> None:
        plan = self._plan
        if plan is None:
            return
        placeholders = {"time": f"{plan['start']:%H:%M}-{plan['end']:%H:%M}"}
        if getattr(self, "_attr_translation_placeholders", None) != placeholders:
            self._attr_translation_placeholders = placeholders
            # the name is cached by Home Assistant and has to follow a changed time
            self.__dict__.pop("name", None)

    def _update_from_coordinator(self, data: dict) -> None:
        if self._plan is None:
            return
        self._set_name()
        super()._update_from_coordinator(data)


class JackerySchedulePower(JackeryScheduleEntity, NumberEntity):
    """Signed power: positive discharges into the house, negative charges from the grid."""

    _suffix = "power"
    _attr_icon = "mdi:transmission-tower"
    _attr_native_min_value = -MAX_POWER
    _attr_native_max_value = MAX_POWER
    _attr_native_step = 10
    _attr_native_unit_of_measurement = UnitOfPower.WATT
    _attr_mode = NumberMode.BOX

    @property
    def native_value(self) -> float | None:
        return None if self._plan is None else self._plan["power"]

    async def async_set_native_value(self, value: float) -> None:
        await self._coordinator.schedules.async_save(self._plan_id, power=int(value))


class JackeryScheduleSwitch(JackeryScheduleEntity, SwitchEntity):
    """Whether the schedule is executed."""

    _suffix = "enabled"
    _attr_icon = "mdi:calendar-check"

    @property
    def is_on(self) -> bool | None:
        return None if self._plan is None else self._plan["enabled"]

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._coordinator.schedules.async_save(self._plan_id, enabled=True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._coordinator.schedules.async_save(self._plan_id, enabled=False)


def follow_schedules(
    coordinator: Any,
    config_entry_id: str,
    platform: str,
    create: Callable[[str], Entity],
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Keep one entity of this platform for every schedule the device reports."""
    created: dict[str, str] = {}

    def sync() -> None:
        registry = er.async_get(coordinator.hass)
        suffix = "power" if platform == "number" else "enabled"
        device_sn = coordinator._device_sn or config_entry_id
        prefix = f"jackery_{device_sn}_schedule_"
        wanted = {f"{prefix}{plan['id']}_{suffix}": plan["id"] for plan in coordinator.schedules.plans}
        # also removes entities of schedules which were deleted while HA was not running
        for entry in er.async_entries_for_config_entry(registry, config_entry_id):
            if entry.domain == platform and entry.unique_id.startswith(prefix) and entry.unique_id not in wanted:
                registry.async_remove(entry.entity_id)
                created.pop(entry.unique_id, None)
        new = {unique_id: plan_id for unique_id, plan_id in wanted.items() if unique_id not in created}
        if new:
            created.update(new)
            async_add_entities([create(plan_id) for plan_id in new.values()])

    coordinator.schedules.add_change_listener(sync)


__all__ = ["JackerySchedulePower", "JackeryScheduleSwitch", "follow_schedules"]
