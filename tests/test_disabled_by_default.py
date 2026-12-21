"""Rarely needed sensors are disabled for new installations only."""
from __future__ import annotations

import pytest
from homeassistant.helpers import entity_registry as er

from custom_components.jackery import DOMAIN
from custom_components.jackery.sensor import (
    CT_3PHASE_DISABLED_BY_DEFAULT,
    DISABLED_BY_DEFAULT,
    SENSORS,
    SMARTMETER_HTTP_SENSOR_CONFIGS,
    SUBDEVICE_SENSORS,
)

from .test_schedules import _SN, _running

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")


def test_every_listed_sensor_exists():
    assert DISABLED_BY_DEFAULT <= set(SENSORS)
    assert CT_3PHASE_DISABLED_BY_DEFAULT <= set(SUBDEVICE_SENSORS["ct_3phase"])
    assert any(key.startswith("power_factor_") for key in SMARTMETER_HTTP_SENSOR_CONFIGS)


async def test_new_installation(hass):
    async with _running(hass) as (_send, entity_id, *_):
        registry = er.async_get(hass)
        assert registry.async_get(entity_id("sensor", "ethernet_mac")).disabled_by is er.RegistryEntryDisabler.INTEGRATION
        for key in ("solar_power", "pv_to_grid_energy", "bms_soc", "max_cell_temperature", "charge_plan_power"):
            assert registry.async_get(entity_id("sensor", key)).disabled_by is None, key


async def test_existing_entities_stay_enabled(hass):
    def existing(entry):
        er.async_get(hass).async_get_or_create("sensor", DOMAIN, f"jackery_{_SN}_ethernet_mac", config_entry=entry)

    async with _running(hass, existing) as (_send, entity_id, *_):
        assert er.async_get(hass).async_get(entity_id("sensor", "ethernet_mac")).disabled_by is None
