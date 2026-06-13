"""Diagnostics tests (T055, G-06)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.lightmanager.const import CONF_AREA_ID, CONF_NAME
from custom_components.lightmanager.diagnostics import (
    async_get_config_entry_diagnostics,
)


async def test_diagnostics_redacts_and_snapshots(
    hass: HomeAssistant, setup_engine
) -> None:
    """Config is redacted and a live engine snapshot is included."""
    _engine, entry = setup_engine
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["data"][CONF_AREA_ID] == "**REDACTED**"
    assert diag["entry"]["data"][CONF_NAME] == "**REDACTED**"
    engine_snap = diag["engine"]
    assert "state" in engine_snap
    assert "active_timers" in engine_snap
    assert "available" in engine_snap
