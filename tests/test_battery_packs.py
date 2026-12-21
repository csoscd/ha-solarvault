"""Live values of expansion batteries (type-101 "batteryPacks", type-100 devType=1)."""
from __future__ import annotations

import json
from contextlib import asynccontextmanager
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jackery import DOMAIN
from custom_components.jackery.sensor import OFFLINE_TIMEOUT

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

_SN = "TESTSN001"
_BP = "HQ2C00000001HP3"


@asynccontextmanager
async def _running(hass):
    """Set up a real config entry and yield (send, state, publish mock, coordinator)."""
    hass.config.components.add("mqtt")
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=_SN, data={"device_sn": _SN, "token": "tok", "topic_prefix": "hb"}
    )
    entry.add_to_hass(hass)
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
            entity_id = er.async_get(hass).async_get_entity_id("sensor", DOMAIN, f"jackery_battery_{_BP}_{key}")
            return None if entity_id is None else hass.states.get(entity_id).state

        yield send, state, publish, coordinator
        await hass.config_entries.async_unload(entry.entry_id)


def _packs(**values):
    pack = {"deviceSn": _BP, "devType": 1, "subType": 0, "commState": 1, "batSoc": 4, "inPw": 9, "outPw": 0}
    return {"cmd": 110, "devType": 1, "batteryPacks": [{**pack, **values}]}


async def test_no_answer_creates_no_sensors(hass):
    """Devices which do not answer the poll get no empty entities."""
    async with _running(hass) as (send, state, _, _coordinator):
        await send(2, {"soc": 50})
        await send(101, {"devType": 1, "batteryPacks": []})
        assert state("soc") is None


async def test_answer_creates_and_updates_sensors(hass):
    async with _running(hass) as (send, state, _, _coordinator):
        await send(101, _packs())
        assert float(state("soc")) == 4
        assert float(state("chargepower")) == 9
        assert float(state("dischargepower")) == 0

        await send(101, _packs(batSoc=5, inPw=0, outPw=120))
        assert float(state("soc")) == 5
        assert float(state("dischargepower")) == 120


async def test_idle_pack_without_power_fields_reports_zero(hass):
    """Observed on real hardware: an idle pack answers with batSoc and commState only."""
    idle = {"cmd": 110, "devType": 1,
            "batteryPacks": [{"deviceSn": _BP, "devType": 1, "subType": 0, "commState": 1, "batSoc": 4}]}
    async with _running(hass) as (send, state, _, _coordinator):
        await send(101, idle)
        assert float(state("chargepower")) == 0
        assert float(state("dischargepower")) == 0

        # the last power value must not stick once the fields disappear
        await send(101, _packs(inPw=250, outPw=0))
        assert float(state("chargepower")) == 250
        await send(101, idle)
        assert float(state("chargepower")) == 0
        assert float(state("soc")) == 4


async def test_disconnected_pack_is_unavailable(hass):
    async with _running(hass) as (send, state, _, _coordinator):
        await send(101, _packs())
        await send(101, _packs(commState=0))
        assert state("soc") == "unavailable"


async def test_silent_pack_becomes_unavailable_but_energy_stays(hass):
    """Live values expire; the ~10 min energy counters remain valid."""
    async with _running(hass) as (send, state, _, coordinator):
        await send(23, {"deviceSn": _BP, "devType": 1, "subType": 0, "inEgy": 196, "outEgy": 5})
        await send(101, _packs())
        coordinator._battery_pack_last_seen[_BP] -= OFFLINE_TIMEOUT + 1
        await send(2, {"soc": 50})
        assert state("soc") == "unavailable"
        assert float(state("chargeenergy")) == pytest.approx(1.96)

        await send(101, _packs())
        assert float(state("soc")) == 4


async def test_live_data_first_does_not_disturb_energy_sensors(hass):
    """The poll answer usually arrives before the first type-23 packet."""
    async with _running(hass) as (send, state, _, coordinator):
        await send(101, _packs())
        assert state("chargeenergy") is None
        await send(23, {"deviceSn": _BP, "devType": 1, "subType": 0, "inEgy": 196, "outEgy": 5})
        assert float(state("chargeenergy")) == pytest.approx(1.96)
        # never subject to the deletion timer of type-101 sub-devices
        assert _BP not in coordinator._subdevice_missing_since


async def test_poll_includes_battery_packs(hass):
    async with _running(hass) as (_send, _state, publish, coordinator):
        publish.reset_mock()
        await coordinator._send_poll_requests()
        bodies = [json.loads(call.args[2]).get("body") for call in publish.call_args_list]
        assert {"devType": 1} in bodies
