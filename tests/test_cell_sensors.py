"""Cell temperature and voltage extremes from type-2 messages."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jackery import DOMAIN

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

_SN = "TESTSN001"


@asynccontextmanager
async def _running(hass):
    """Set up a real config entry and yield (send, state, publish mock, coordinator)."""
    hass.config.components.add("mqtt")
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=_SN, data={"device_sn": _SN, "token": "tok", "topic_prefix": "hb"}
    )
    entry.add_to_hass(hass)
    # disabled for new installations; these tests stand for a user who has them
    for key in ("max_cell_voltage", "min_cell_voltage"):
        er.async_get(hass).async_get_or_create("sensor", DOMAIN, f"jackery_{_SN}_{key}", config_entry=entry)
    publish = AsyncMock()
    with (
        patch("homeassistant.components.mqtt.async_wait_for_mqtt_client", return_value=True),
        patch("homeassistant.components.mqtt.async_subscribe", return_value=MagicMock()),
        patch("homeassistant.components.mqtt.async_publish", publish),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]

        async def send(msg_type, body):
            msg = MagicMock()
            msg.topic = f"hb/device/{_SN}/event"
            msg.payload = json.dumps({"type": msg_type, "body": body})
            coordinator._handle_message(msg)
            await hass.async_block_till_done()

        def state(key):
            entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"jackery_{_SN}_{key}")
            return None if entity_id is None else hass.states.get(entity_id).state

        yield send, state, publish, coordinator
        await hass.config_entries.async_unload(entry.entry_id)


async def test_cell_values_are_scaled(hass):
    async with _running(hass) as (send, state, _, _coordinator):
        await send(2, {"maxCellTemp": 226, "minCellTemp": 165, "maxCellVolt": 33500, "minCellVolt": 33450})
        assert float(state("max_cell_temperature")) == pytest.approx(22.6)
        assert float(state("min_cell_temperature")) == pytest.approx(16.5)
        assert float(state("max_cell_voltage")) == pytest.approx(3.35)
        assert float(state("min_cell_voltage")) == pytest.approx(3.345)


async def test_firmware_without_cell_fields_stays_unknown(hass):
    async with _running(hass) as (send, state, _, _coordinator):
        await send(2, {"soc": 50, "cellTemp": 200})
        assert state("max_cell_temperature") == "unknown"
        assert state("min_cell_voltage") == "unknown"
