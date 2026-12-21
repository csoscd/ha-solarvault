"""Storm warning plans over local MQTT (firmware command types 40-43).

A plan is a time window in which the SolarVault charges fully from the grid, provided the
storm warning switch (``wps``) is on. Verified with firmware 1.6.0, see docs/LOCAL_PROTOCOL.md.
"""
from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

if TYPE_CHECKING:
    from .sensor import JackeryDataCoordinator

_LOGGER = logging.getLogger(__name__)

TYPE_STORM_SET = 40
TYPE_STORM_DELETE = 41
TYPE_STORM_QUERY = 42
TYPE_STORM_LIST = 43

# Firmware limits: the ID is copied into a 24 byte buffer, the list takes about ten entries
MAX_ID_LENGTH = 23
MAX_PLANS = 10
STATUS_RUNNING = 1
# Time the device gets to store a change before the list is read back
REFRESH_DELAY = 1.0


def _error(key: str, **placeholders: str) -> ServiceValidationError:
    return ServiceValidationError(
        translation_domain="jackery", translation_key=key, translation_placeholders=placeholders or None
    )


def parse_plans(body: Any) -> list[dict[str, Any]] | None:
    """Return the plans of a type-43 body, sorted by start; None if it is not a plan list."""
    if not isinstance(body, dict) or not isinstance(body.get("storm"), list):
        return None
    plans = []
    for item in body["storm"]:
        try:
            plans.append(
                {
                    "id": str(item["alertId"]),
                    "start": int(item["startTs"]),
                    "end": int(item["endTs"]),
                    "status": int(item.get("status", 0)),
                }
            )
        except (KeyError, TypeError, ValueError, OverflowError):
            continue
    return sorted(plans, key=lambda plan: plan["start"])


class StormManager:
    """Plan list of one SolarVault. ``supported`` once the device has answered the query."""

    def __init__(self, coordinator: JackeryDataCoordinator) -> None:
        self._coordinator = coordinator
        self._listeners: list[Callable[[], None]] = []
        self.supported = False
        self.plans: list[dict[str, Any]] = []

    @property
    def hass(self) -> HomeAssistant:
        return self._coordinator.hass

    def add_listener(self, create_entities: Callable[[], None]) -> None:
        """Call ``create_entities`` once, as soon as the device is known to support plans."""
        if self.supported:
            create_entities()
        else:
            self._listeners.append(create_entities)

    def handle_list(self, body: Any) -> None:
        plans = parse_plans(body)
        if plans is None:
            return
        self._store(plans)
        if not self.supported:
            self.supported = True
            for create_entities in self._listeners:
                create_entities()
            self._listeners.clear()

    def _store(self, plans: list[dict[str, Any]]) -> None:
        self.plans = plans
        self._coordinator._data_cache["storm_plans"] = plans

    @property
    def switch_on(self) -> bool:
        return str(self._coordinator._data_cache.get("wps")) == "1"

    @property
    def running_plan(self) -> dict[str, Any] | None:
        """The plan which is charging now; without the switch a plan does nothing."""
        if not self.switch_on:
            return None
        return next((plan for plan in self.plans if plan["status"] == STATUS_RUNNING), None)

    async def async_query(self) -> None:
        await self._coordinator.async_publish_action(TYPE_STORM_QUERY, {})

    async def async_set(self, start: int, end: int, alert_id: str | None = None) -> str:
        """Create a plan, or change the one with the same ID. Turns the switch on."""
        self._require_support()
        alert_id = str(alert_id) if alert_id else str(int(time.time() * 10) % 100_000_000)
        if not alert_id.isascii() or len(alert_id) > MAX_ID_LENGTH:
            raise _error("storm_invalid_id", max=str(MAX_ID_LENGTH))
        if end <= start:
            raise _error("storm_end_before_start")
        if end <= time.time():
            raise _error("storm_end_in_past")
        others = [plan for plan in self.plans if plan["id"] != alert_id]
        if len(others) >= MAX_PLANS:
            raise _error("storm_too_many", max=str(MAX_PLANS))

        if not self.switch_on:
            self._coordinator._data_cache["wps"] = 1
            await self._coordinator.async_control_main_device({"wps": 1})
        await self._coordinator.async_publish_action(
            TYPE_STORM_SET, {"alertId": alert_id, "manual": 1, "startTs": start, "endTs": end}
        )
        status = STATUS_RUNNING if start <= time.time() else 0
        plan = {"id": alert_id, "start": start, "end": end, "status": status}
        await self._async_apply(sorted([*others, plan], key=lambda item: item["start"]))
        return alert_id

    async def async_delete(self, alert_id: str) -> None:
        self._require_support()
        if not any(plan["id"] == alert_id for plan in self.plans):
            raise _error("storm_unknown_id", id=alert_id)
        await self._coordinator.async_publish_action(TYPE_STORM_DELETE, {"alertId": alert_id})
        await self._async_apply([plan for plan in self.plans if plan["id"] != alert_id])

    def _require_support(self) -> None:
        if not self.supported:
            raise _error("storm_not_supported")

    async def _async_apply(self, plans: list[dict[str, Any]]) -> None:
        """Show the change at once, then read back what the device really stored."""
        self._store(plans)
        self._coordinator._distribute_data(self._coordinator._data_cache)
        await asyncio.sleep(REFRESH_DELAY)
        await self.async_query()
