"""US6 adaptive-timeout tests (T045, FR-047..050, SC-010)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant

from custom_components.lightmanager.const import (
    CONF_ADAPTIVE_MAX_FACTOR,
    CONF_ADAPTIVE_MULTIPLIER,
    CONF_ADAPTIVE_THRESHOLD,
    CONF_ADAPTIVE_WINDOW,
    CONF_OCCUPANCY_TIMEOUT,
)


async def test_factor_increases_with_traffic(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US6-1: excess activations raise the effective timeout (FR-048/049)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_ADAPTIVE_THRESHOLD: 2,
            CONF_ADAPTIVE_MULTIPLIER: 2.0,
            CONF_ADAPTIVE_MAX_FACTOR: 8.0,
            CONF_ADAPTIVE_WINDOW: 3600,
            CONF_OCCUPANCY_TIMEOUT: 100,
        },
    )
    # Simulate 4 activations in the window (excess = 2 -> factor 2^2 = 4).
    from homeassistant.util import dt as dt_util

    engine._data.activation_times = [dt_util.utcnow() for _ in range(4)]
    assert engine.adaptive_factor == 4.0
    assert engine.effective_timeout == 400


async def test_factor_capped(hass: HomeAssistant, setup_engine) -> None:
    """AC US6-1: factor is capped at adaptive_max_factor (FR-049)."""
    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry,
        options={
            **entry.options,
            CONF_ADAPTIVE_THRESHOLD: 1,
            CONF_ADAPTIVE_MULTIPLIER: 2.0,
            CONF_ADAPTIVE_MAX_FACTOR: 3.0,
        },
    )
    from homeassistant.util import dt as dt_util

    engine._data.activation_times = [dt_util.utcnow() for _ in range(8)]
    assert engine.adaptive_factor == 3.0


async def test_factor_decays_when_window_empties(
    hass: HomeAssistant, setup_engine
) -> None:
    """AC US6-2: ageing-out activations relax the factor toward 1.0 (FR-050)."""
    from datetime import timedelta

    from homeassistant.util import dt as dt_util

    engine, entry = setup_engine
    hass.config_entries.async_update_entry(
        entry, options={**entry.options, CONF_ADAPTIVE_WINDOW: 60, CONF_ADAPTIVE_THRESHOLD: 1}
    )
    old = dt_util.utcnow() - timedelta(seconds=120)
    engine._data.activation_times = [old, old, old]
    assert engine.adaptive_factor == 1.0
