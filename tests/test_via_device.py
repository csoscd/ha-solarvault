"""Regression test for issue #36: sub-devices must link to the main device.

Runs a real config entry setup so that sub-device entities are added the same way
as in production (HA 2026.12 raises for the deprecated ``via_device`` parameter).
"""
from __future__ import annotations

import json
from unittest.mock import MagicMock, patch

import pytest
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.jackery import DOMAIN, find_device
from custom_components.jackery.sensor import sub_device_model, via_device_info

pytestmark = pytest.mark.usefixtures("enable_custom_integrations")

_SN = "TESTSN001"
_SM_SN = "ac1518779cb4"
_PLUG_SN = "PLUG0001"


def _message(payload: dict) -> MagicMock:
    msg = MagicMock()
    msg.topic = f"hb/device/{_SN}/event"
    msg.payload = json.dumps(payload)
    return msg


async def test_sub_devices_are_linked_to_main_device(hass, caplog):
    """SmartMeter and plug entities are registered below the main device."""
    hass.config.components.add("mqtt")
    entry = MockConfigEntry(
        domain=DOMAIN, unique_id=_SN, data={"device_sn": _SN, "token": "tok", "topic_prefix": "hb"}
    )
    entry.add_to_hass(hass)

    with (
        patch("homeassistant.components.mqtt.async_wait_for_mqtt_client", return_value=True),
        patch("homeassistant.components.mqtt.async_subscribe", return_value=MagicMock()),
        patch("homeassistant.components.mqtt.async_publish"),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        coordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
        coordinator._handle_message(_message({
            "type": 101,
            "body": {
                "cts": [{"deviceSn": _SM_SN, "devType": 3, "subType": 5, "commState": 1, "tPhasePw": 100}],
                "plugs": [{"deviceSn": _PLUG_SN, "devType": 6, "commState": 1, "outPw": 5, "sysSwitch": 1}],
            },
        }))
        await hass.async_block_till_done()

        dev_reg = dr.async_get(hass)
        ent_reg = er.async_get(hass)
        devices = {
            identifier[1]: device
            for device in dr.async_entries_for_config_entry(dev_reg, entry.entry_id)
            for identifier in device.identifiers
        }

        for sub_sn in (_SM_SN, _PLUG_SN):
            sub_device = devices.get(f"sub_{sub_sn}")
            assert sub_device is not None, f"sub-device {sub_sn} was not created"
            assert sub_device.via_device_id == devices[_SN].id
            assert er.async_entries_for_device(ent_reg, sub_device.id), f"no entities for {sub_sn}"

        # Reported by HA versions which know via_device_id (2026.8+)
        assert "deprecated `via_device` parameter" not in caplog.text

        # MQTT entities must report the same model as the HTTP entities of the SmartMeter
        assert devices[f"sub_{_SM_SN}"].model == "SmartMeter HTO907A"

        # Firmware update and unbinding use the device lookup
        coordinator._soft_ver = "1234"
        await coordinator._update_device_registry()
        coordinator._remove_subdevice_from_ha(_PLUG_SN)
        await hass.async_block_till_done()
        assert find_device(dev_reg, (DOMAIN, f"sub_{_PLUG_SN}"), entry.entry_id) is None
        assert find_device(dev_reg, (DOMAIN, _SN), entry.entry_id).sw_version == "1234"
        # None of this may use deprecated registry APIs
        assert "which is deprecated" not in caplog.text
        assert "uses `device_registry.devices`" not in caplog.text

        await hass.config_entries.async_unload(entry.entry_id)


def _registry(parent_id: str | None) -> MagicMock:
    registry = MagicMock(spec=["async_get_device_by_identifier"])
    registry.async_get_device_by_identifier.return_value = MagicMock(id=parent_id) if parent_id else None
    return registry


@pytest.mark.parametrize(
    ("registry", "expected"),
    [
        (_registry("abc123"), {"via_device_id": "abc123"}),
        # Never fall back to via_device on new HA: it would raise again
        (_registry(None), {}),
        # HA < 2026.8 has no lookup method and rejects via_device_id
        (MagicMock(spec=[]), {"via_device": (DOMAIN, _SN)}),
    ],
    ids=["new-ha", "new-ha-parent-missing", "old-ha"],
)
def test_via_device_info(registry, expected):
    """via_device_info picks the parameter the running HA understands."""
    with patch("custom_components.jackery.sensor.dr.async_get", return_value=registry):
        assert via_device_info(MagicMock(), "entry", _SN) == expected


def test_via_device_info_without_hass():
    """Unit-test coordinators have no hass instance."""
    assert via_device_info(None, "entry", _SN) == {"via_device": (DOMAIN, _SN)}


@pytest.mark.parametrize(
    ("dev_type", "sub_type", "model"),
    [
        (3, 5, "SmartMeter HTO907A"),
        (3, 4, "SmartMeter HTO906A"),
        (3, 2, "Sub-device Type 3"),
        (6, None, "Sub-device Type 6"),
        (3, [5], "Sub-device Type 3"),
    ],
)
def test_sub_device_model(dev_type, sub_type, model):
    """Known SmartMeters get their product name, everything else the generic one."""
    assert sub_device_model(dev_type, sub_type) == model
