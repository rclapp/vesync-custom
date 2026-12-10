"""Tests for the Levoit Superior Studio Smart 450S (LEH-S451S).

vesync-custom only: these run the requests through the pinned pyvesync build,
so they check the payloads the device would receive.
"""

from typing import Any

import pytest
from pytest_homeassistant.common import MockConfigEntry
from pytest_homeassistant.test_util.aiohttp import AiohttpClientMocker

from homeassistant.components.humidifier import (
    ATTR_AVAILABLE_MODES,
    DOMAIN as HUMIDIFIER_DOMAIN,
    MODE_AUTO,
    MODE_NORMAL,
    MODE_SLEEP,
    HumidifierEntityStateAttribute,
    HumidifierService,
    HumidifierServiceArgument,
)
from homeassistant.components.number import (
    ATTR_MAX,
    ATTR_MIN,
    ATTR_VALUE,
    DOMAIN as NUMBER_DOMAIN,
    SERVICE_SET_VALUE,
)
from homeassistant.const import ATTR_ENTITY_ID, TargetKey
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError

from .common import ALL_DEVICES, mock_devices_response

DEVICE_NAME = "Humidifier Studio 450S"
ENTITY_HUMIDIFIER = "humidifier.humidifier_studio_450s"
ENTITY_MIST_LEVEL = "number.humidifier_studio_450s_mist_level"
BYPASS_V2 = "/cloud/v2/deviceManaged/bypassV2"


def _bypass_payloads(aioclient_mock: AiohttpClientMocker) -> list[dict[str, Any]]:
    """Return the bypassV2 `payload` objects sent so far."""
    return [
        data["payload"]
        for _method, url, data, _headers in aioclient_mock.mock_calls
        if str(url).endswith(BYPASS_V2) and data and "payload" in data
    ]


@pytest.fixture(name="studio")
async def studio_fixture(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> AiohttpClientMocker:
    """Set up the integration with only the Studio 450S."""
    mock_devices_response(aioclient_mock, DEVICE_NAME)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    return aioclient_mock


async def test_state(hass: HomeAssistant, studio: AiohttpClientMocker) -> None:
    """The 450S is set up with fan mode and the device's readings."""
    state = hass.states.get(ENTITY_HUMIDIFIER)
    assert state is not None
    assert state.state == "on"
    assert sorted(state.attributes[ATTR_AVAILABLE_MODES]) == [
        MODE_AUTO,
        "fan",
        MODE_NORMAL,
        MODE_SLEEP,
    ]
    assert state.attributes[HumidifierEntityStateAttribute.MODE] == "fan"
    assert state.attributes[HumidifierEntityStateAttribute.CURRENT_HUMIDITY] == 42
    assert state.attributes[HumidifierEntityStateAttribute.HUMIDITY] == 50


@pytest.mark.parametrize(
    ("ha_mode", "work_mode"),
    [
        ("fan", "fan"),
        (MODE_AUTO, "autoPro"),
        (MODE_NORMAL, "manual"),
        (MODE_SLEEP, "sleep"),
    ],
)
async def test_set_mode(
    hass: HomeAssistant,
    studio: AiohttpClientMocker,
    ha_mode: str,
    work_mode: str,
) -> None:
    """Each HA mode sends the 450S's own workMode string."""
    await hass.services.async_call(
        HUMIDIFIER_DOMAIN,
        HumidifierService.SET_MODE,
        {
            TargetKey.ENTITY_ID: ENTITY_HUMIDIFIER,
            HumidifierServiceArgument.MODE: ha_mode,
        },
        blocking=True,
    )
    sent = [p for p in _bypass_payloads(studio) if p.get("method") == "setHumidityMode"]
    assert len(sent) == 1
    assert sent[0]["data"] == {"workMode": work_mode}


async def test_mist_level(hass: HomeAssistant, studio: AiohttpClientMocker) -> None:
    """The mist level number covers virtualLevel 1-34."""
    state = hass.states.get(ENTITY_MIST_LEVEL)
    assert state is not None
    assert float(state.state) == 18
    assert state.attributes[ATTR_MIN] == 1
    assert state.attributes[ATTR_MAX] == 34

    await hass.services.async_call(
        NUMBER_DOMAIN,
        SERVICE_SET_VALUE,
        {ATTR_ENTITY_ID: ENTITY_MIST_LEVEL, ATTR_VALUE: 34},
        blocking=True,
    )
    sent = [p for p in _bypass_payloads(studio) if p.get("method") == "setVirtualLevel"]
    assert len(sent) == 1
    assert sent[0]["data"] == {"levelIdx": 0, "virtualLevel": 34, "levelType": "mist"}


async def test_device_list_state_wins(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Live deviceProp values override the lagging getHumidifierStatus ones.

    On a real 450S, getHumidifierStatus kept reporting autoPro after a change
    to fan mode that the device and the VeSync app had already applied.
    """
    entry = next(
        d for d in ALL_DEVICES["result"]["list"] if d["deviceName"] == DEVICE_NAME
    )
    # The status fixture says workMode fan, virtualLevel 18, targetHumidity 50
    monkeypatch.setitem(
        entry,
        "deviceProp",
        {
            "powerSwitch": 1,
            "workMode": "manual",
            "virtualLevel": 20,
            "targetHumidity": 55,
            "humidity": 47,
            "connectionStatus": "online",
        },
    )
    mock_devices_response(aioclient_mock, DEVICE_NAME)
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()

    state = hass.states.get(ENTITY_HUMIDIFIER)
    assert state is not None
    assert state.attributes[HumidifierEntityStateAttribute.MODE] == MODE_NORMAL
    assert state.attributes[HumidifierEntityStateAttribute.HUMIDITY] == 55
    assert state.attributes[HumidifierEntityStateAttribute.CURRENT_HUMIDITY] == 47
    assert float(hass.states.get(ENTITY_MIST_LEVEL).state) == 20


async def test_mist_level_refused_in_auto(
    hass: HomeAssistant,
    config_entry: MockConfigEntry,
    aioclient_mock: AiohttpClientMocker,
) -> None:
    """In auto mode the 450S refuses a mist level, so HA says why up front."""
    mock_devices_response(
        aioclient_mock, DEVICE_NAME, details_override={"workMode": "autoPro"}
    )
    await hass.config_entries.async_setup(config_entry.entry_id)
    await hass.async_block_till_done()
    assert (
        hass.states.get(ENTITY_HUMIDIFIER).attributes[
            HumidifierEntityStateAttribute.MODE
        ]
        == MODE_AUTO
    )

    with pytest.raises(ServiceValidationError) as err:
        await hass.services.async_call(
            NUMBER_DOMAIN,
            SERVICE_SET_VALUE,
            {ATTR_ENTITY_ID: ENTITY_MIST_LEVEL, ATTR_VALUE: 20},
            blocking=True,
        )
    assert err.value.translation_key == "mist_level_auto_mode"
    assert not [
        p
        for p in _bypass_payloads(aioclient_mock)
        if p.get("method") == "setVirtualLevel"
    ]
