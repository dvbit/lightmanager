"""Shared pytest fixtures for the Light Manager test suite."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.lightmanager.const import (
    CONF_AREA_ID,
    CONF_BULBS,
    CONF_LUX_SENSOR,
    CONF_MONITORED_SWITCH,
    CONF_MOTION_SENSORS,
    CONF_NAME,
    CONF_OCCUPANCY_SENSOR,
    CONF_PROFILE_MODE,
    CONF_RELAY,
    CONF_SUSPEND_ENTITY,
    DEFAULTS,
    DOMAIN,
    PROFILE_MODE_TIME,
)

MOTION = "binary_sensor.motion"
OCCUPANCY = "binary_sensor.occupancy"
LUX = "sensor.lux"
BULB = "light.bulb"
RELAY = "switch.relay"
SWITCH = "switch.wall"
SUSPEND = "input_boolean.suspend"


@pytest.fixture(autouse=True)
def auto_enable_custom_integrations(enable_custom_integrations: Any) -> None:
    """Enable loading custom integrations in all tests."""
    return


def _seed_sources(hass: HomeAssistant) -> None:
    hass.states.async_set(MOTION, "off")
    hass.states.async_set(OCCUPANCY, "off")
    hass.states.async_set(LUX, "100", {"device_class": "illuminance"})
    hass.states.async_set(BULB, "off")
    hass.states.async_set(RELAY, "off")
    hass.states.async_set(SWITCH, "off")
    hass.states.async_set(SUSPEND, "off")


def build_entry(**overrides: Any) -> MockConfigEntry:
    """Create a MockConfigEntry for one area with sensible defaults."""
    data = {
        CONF_AREA_ID: "living_room",
        CONF_NAME: "Living Room",
        CONF_MOTION_SENSORS: [MOTION],
        CONF_OCCUPANCY_SENSOR: OCCUPANCY,
        CONF_LUX_SENSOR: LUX,
        CONF_BULBS: [BULB],
        CONF_RELAY: RELAY,
        CONF_MONITORED_SWITCH: SWITCH,
        CONF_SUSPEND_ENTITY: SUSPEND,
        CONF_PROFILE_MODE: PROFILE_MODE_TIME,
    }
    data.update(overrides.pop("data", {}))
    options = dict(DEFAULTS)
    options.update(overrides.pop("options", {}))
    return MockConfigEntry(
        domain=DOMAIN, data=data, options=options, unique_id="living_room"
    )


@pytest.fixture
async def setup_engine(
    hass: HomeAssistant,
) -> AsyncGenerator[tuple[Any, MockConfigEntry], None]:
    """Set up the integration with seeded sources and yield (engine, entry)."""
    _seed_sources(hass)
    entry = build_entry()
    entry.add_to_hass(hass)
    await async_setup_component(hass, DOMAIN, {})
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    yield entry.runtime_data, entry
