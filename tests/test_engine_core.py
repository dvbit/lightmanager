"""US1 automatic control tests (T020, FR-009..026, FR-009a, SC-001/002/009)."""

from __future__ import annotations

from datetime import timedelta

from freezegun.api import FrozenDateTimeFactory
from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.lightmanager.const import (
    CONF_LUX_THRESHOLD,
    CONF_OCCUPANCY_TIMEOUT,
    CONF_WARNING_DIM_DURATION,
    EngineState,
)

from .conftest import BULB, LUX, MOTION, OCCUPANCY, RELAY


async def _advance(hass: HomeAssistant, seconds: float) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds + 1))
    await hass.async_block_till_done()


async def _motion(hass: HomeAssistant, on: bool) -> None:
    hass.states.async_set(MOTION, "on" if on else "off")
    await hass.async_block_till_done()


async def test_activates_when_dark_and_motion(hass: HomeAssistant, setup_engine) -> None:
    """AC US1-1: dark + motion -> active (FR-009)."""
    engine, _ = setup_engine
    hass.states.async_set(LUX, "10")  # below default threshold 50
    await _motion(hass, True)
    assert engine.state is EngineState.ACTIVE
    assert engine.is_on


async def test_inclusive_lux_boundary(hass: HomeAssistant, setup_engine) -> None:
    """AC US1: lux == threshold is eligible (FR-024 inclusive)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(entry, options={**entry.options, CONF_LUX_THRESHOLD: 50})
    hass.states.async_set(LUX, "50")
    await _motion(hass, True)
    assert engine.is_on


async def test_no_activation_when_bright(hass: HomeAssistant, setup_engine) -> None:
    """AC US1-5: bright room -> no activation (FR-024)."""
    engine, _ = setup_engine
    hass.states.async_set(LUX, "500")
    await _motion(hass, True)
    assert engine.state is EngineState.IDLE
    assert not engine.is_on


async def test_occupancy_timeout_warning_then_off(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US1-2: occupancy timeout -> warning dim -> off (FR-010/020/021)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_OCCUPANCY_TIMEOUT: 5, CONF_WARNING_DIM_DURATION: 3},
    )
    hass.states.async_set(LUX, "10")
    await _motion(hass, True)
    assert engine.is_on
    # Occupancy never turns on -> occupancy timeout armed at activation.
    await _advance(hass, 5)
    assert engine.state is EngineState.WARNING
    await _advance(hass, 3)
    assert engine.state is EngineState.IDLE
    assert not engine.is_on


async def test_motion_cancels_warning(hass: HomeAssistant, setup_engine) -> None:
    """AC US1-3: motion during warning restores brightness (FR-022)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_OCCUPANCY_TIMEOUT: 2}
    )
    hass.states.async_set(LUX, "10")
    await _motion(hass, True)
    await _motion(hass, False)
    await _advance(hass, 2)
    assert engine.state is EngineState.WARNING
    await _motion(hass, True)
    assert engine.state is EngineState.ACTIVE


async def test_keep_relay_on_when_both_configured(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US1-6: bulbs off but relay stays on (FR-011)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_OCCUPANCY_TIMEOUT: 1, CONF_WARNING_DIM_DURATION: 1}
    )
    hass.states.async_set(LUX, "10")
    hass.states.async_set(RELAY, "on")
    await _motion(hass, True)
    await _advance(hass, 1)  # occupancy timeout -> warning
    await _advance(hass, 1)  # warning -> off
    # Relay must not have been commanded off (still on).
    assert hass.states.get(RELAY).state == "on"
