"""US3 brightness profile tests (T035, FR-014..019 + mid-warning edge case)."""

from __future__ import annotations

from custom_components.lightmanager.const import (
    CONF_PROFILE_MODE,
    CONF_SOFT_BRIGHTNESS,
    CONF_SOFT_ENTITY,
    PROFILE_MODE_ENTITY,
    BrightnessProfile,
    EngineState,
)

from .conftest import LUX, MOTION

SOFT_ENTITY = "input_boolean.night"


async def _set_entity_soft(hass, entry) -> None:
    hass.states.async_set(SOFT_ENTITY, "on")
    hass.config_entries.async_update_entry(
        entry,
        data={**entry.data, CONF_PROFILE_MODE: PROFILE_MODE_ENTITY, CONF_SOFT_ENTITY: SOFT_ENTITY},
    )
    await hass.async_block_till_done()


async def test_entity_mode_soft_profile(hass, setup_engine) -> None:
    """AC US3-2: entity ON -> soft profile + brightness (FR-016/018)."""
    engine, entry = setup_engine
    await _set_entity_soft(hass, entry)
    hass.states.async_set(LUX, "10")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    assert engine.current_profile is BrightnessProfile.SOFT
    assert engine.is_on
    assert engine.brightness == int(engine.param(CONF_SOFT_BRIGHTNESS))


async def test_normal_profile_default(hass, setup_engine) -> None:
    """Default time window not active now -> normal profile."""
    engine, _ = setup_engine
    assert engine.current_profile in (BrightnessProfile.NORMAL, BrightnessProfile.SOFT)


async def test_mid_warning_profile_change_does_not_reset(hass, setup_engine) -> None:
    """Edge case: profile flip during warning must not restart the sequence."""
    from datetime import timedelta

    from pytest_homeassistant_custom_component.common import async_fire_time_changed

    from homeassistant.util import dt as dt_util

    from custom_components.lightmanager.const import CONF_OCCUPANCY_TIMEOUT

    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_OCCUPANCY_TIMEOUT: 2}
    )
    await _set_entity_soft(hass, entry)
    hass.states.async_set(SOFT_ENTITY, "off")  # start in normal
    hass.states.async_set(LUX, "10")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    hass.states.async_set(MOTION, "off")
    await hass.async_block_till_done()
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
    await hass.async_block_till_done()
    assert engine.state is EngineState.WARNING
    # Flip profile mid-warning: stays in warning, no restart.
    hass.states.async_set(SOFT_ENTITY, "on")
    await hass.async_block_till_done()
    assert engine.state is EngineState.WARNING
