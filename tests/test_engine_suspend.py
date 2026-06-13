"""US5 suspend-mode tests (T043, FR-041..043)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.lightmanager.const import EngineState

from .conftest import LUX, MOTION, SUSPEND


async def test_suspend_ignores_events(hass: HomeAssistant, setup_engine) -> None:
    """AC US5-1: suspend ON -> motion ignored, state suspended (FR-042)."""
    engine, _ = setup_engine
    hass.states.async_set(SUSPEND, "on")
    await hass.async_block_till_done()
    assert engine.state is EngineState.SUSPENDED
    hass.states.async_set(LUX, "10")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    assert engine.state is EngineState.SUSPENDED
    assert not engine.is_on


async def test_resume_reevaluates(hass: HomeAssistant, setup_engine) -> None:
    """AC US5-2: suspend OFF -> re-evaluate conditions (FR-043)."""
    engine, _ = setup_engine
    hass.states.async_set(LUX, "10")
    hass.states.async_set(MOTION, "on")
    await hass.async_block_till_done()
    hass.states.async_set(SUSPEND, "on")
    await hass.async_block_till_done()
    assert engine.state is EngineState.SUSPENDED
    hass.states.async_set(SUSPEND, "off")
    await hass.async_block_till_done()
    # Motion + dark still hold -> re-activates.
    assert engine.state is EngineState.ACTIVE
