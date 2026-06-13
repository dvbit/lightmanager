"""US2 manual override tests (T028, FR-027..038, SC-003/004)."""

from __future__ import annotations

from datetime import timedelta

from pytest_homeassistant_custom_component.common import async_fire_time_changed

from homeassistant.core import Context, HomeAssistant
from homeassistant.util import dt as dt_util

from custom_components.lightmanager.const import (
    CONF_CLICK_TIME_WINDOW,
    EngineState,
    InteractionType,
)

from .conftest import SWITCH


async def _press(hass: HomeAssistant, *, physical: bool, n: int = 1) -> None:
    """Toggle the monitored switch n times with the given context."""
    for _ in range(n):
        ctx = Context() if physical else Context(user_id="user1")
        cur = hass.states.get(SWITCH).state
        hass.states.async_set(SWITCH, "on" if cur == "off" else "off", context=ctx)
        await hass.async_block_till_done()


async def _close_window(hass: HomeAssistant) -> None:
    async_fire_time_changed(hass, dt_util.utcnow() + timedelta(seconds=3))
    await hass.async_block_till_done()


async def test_single_physical_click_temp_override(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US2-1: one physical press -> temp override (FR-033)."""
    engine, _ = setup_engine
    await _press(hass, physical=True, n=1)
    await _close_window(hass)
    assert engine.state is EngineState.TEMP_OVERRIDE
    assert engine.interaction_type is InteractionType.PHYSICAL


async def test_double_physical_click_perm_override(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US2-4: two physical presses -> perm override (FR-035)."""
    engine, _ = setup_engine
    await _press(hass, physical=True, n=2)
    await _close_window(hass)
    assert engine.state is EngineState.PERM_OVERRIDE


async def test_three_clicks_ignored(hass: HomeAssistant, setup_engine) -> None:
    """AC US2-7: 3+ clicks -> ignored (FR-031)."""
    engine, _ = setup_engine
    await _press(hass, physical=True, n=3)
    await _close_window(hass)
    assert engine.state is EngineState.IDLE


async def test_ui_interaction_ignored(hass: HomeAssistant, setup_engine) -> None:
    """AC US2-6: UI/automation events do not trigger override (FR-029)."""
    engine, _ = setup_engine
    await _press(hass, physical=False, n=1)
    await _close_window(hass)
    assert engine.state is EngineState.IDLE
    assert engine.interaction_type is InteractionType.UI


async def test_second_single_click_exits_temp(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US2-3: another single click exits temp override (FR-034)."""
    engine, _ = setup_engine
    await _press(hass, physical=True, n=1)
    await _close_window(hass)
    assert engine.state is EngineState.TEMP_OVERRIDE
    await _press(hass, physical=True, n=1)
    await _close_window(hass)
    assert engine.state is EngineState.IDLE


async def test_override_survives_restart(hass: HomeAssistant, setup_engine) -> None:
    """SC-004: override state persists across reload (FR-053)."""
    engine, entry = setup_engine
    await _press(hass, physical=True, n=2)
    await _close_window(hass)
    assert engine.state is EngineState.PERM_OVERRIDE
    # Reload the entry -> a fresh engine restores from the store.
    assert await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.runtime_data.state is EngineState.PERM_OVERRIDE
