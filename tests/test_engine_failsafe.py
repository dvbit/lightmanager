"""US4 failsafe + no-motion fallback tests (T039, FR-039..046a)."""

from __future__ import annotations

from datetime import timedelta

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import Context, HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.lightmanager.const import (
    CONF_FAILSAFE_TIMEOUT,
    CONF_NO_MOTION_TIMEOUT,
    CONF_OCCUPANCY_TIMEOUT,
    EngineState,
)

from .conftest import LUX, MOTION, OCCUPANCY, RELAY, SWITCH


async def _advance(hass: HomeAssistant, seconds: float) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=seconds + 1))
    await hass.async_block_till_done()


async def test_no_motion_fallback(hass: HomeAssistant, setup_engine) -> None:
    """AC US4-1: occupancy held ON, no motion -> fallback fires (FR-044)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_NO_MOTION_TIMEOUT: 3,
            CONF_OCCUPANCY_TIMEOUT: 9999,
            "warning_dim_duration": 1,
        },
    )
    hass.states.async_set(LUX, "10")
    hass.states.async_set(OCCUPANCY, "on")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    hass.states.async_set(MOTION, "off")
    await hass.async_block_till_done()
    await _advance(hass, 3)
    assert engine.state is EngineState.WARNING


async def test_no_motion_zero_disables(hass: HomeAssistant, setup_engine) -> None:
    """AC US4-5: no_motion_timeout == 0 disables fallback (FR-045)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_NO_MOTION_TIMEOUT: 0, CONF_OCCUPANCY_TIMEOUT: 9999},
    )
    hass.states.async_set(LUX, "10")
    hass.states.async_set(OCCUPANCY, "on")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    await _advance(hass, 30)
    assert engine.state is EngineState.ACTIVE


async def test_failsafe_forces_relay_off(hass: HomeAssistant, setup_engine) -> None:
    """AC US4-3: failsafe forces everything off incl. relay (FR-040)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry,
        options={**entry.options, CONF_FAILSAFE_TIMEOUT: 3, CONF_OCCUPANCY_TIMEOUT: 9999},
    )
    hass.states.async_set(LUX, "10")
    hass.states.async_set(RELAY, "on")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    await _advance(hass, 3)
    assert engine.state is EngineState.IDLE
    assert hass.states.get(RELAY).state == "off"


async def test_perm_override_immune_to_failsafe(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US4-4: perm override survives failsafe (FR-036)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_FAILSAFE_TIMEOUT: 3}
    )
    # Two physical presses -> perm override.
    for _ in range(2):
        cur = hass.states.get(SWITCH).state
        hass.states.async_set(SWITCH, "on" if cur == "off" else "off", context=Context())
        await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
    await hass.async_block_till_done()
    assert engine.state is EngineState.PERM_OVERRIDE
    await _advance(hass, 3)
    assert engine.state is EngineState.PERM_OVERRIDE
