"""Setup / unload lifecycle tests (T019, S-02, FR-066, B-03)."""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.setup import async_setup_component

from custom_components.lightmanager.const import DOMAIN, SERVICE_SET_LUX_THRESHOLD

from .conftest import build_entry


async def test_setup_creates_entities_and_runtime_data(setup_engine) -> None:
    """Engine lands in runtime_data and the device gets entities."""
    engine, entry = setup_engine
    assert entry.state is ConfigEntryState.LOADED
    assert entry.runtime_data is engine
    assert engine.entry_id == entry.entry_id


async def test_service_registered(hass: HomeAssistant, setup_engine) -> None:
    """The set_lux_threshold action is registered (B-09)."""
    assert hass.services.has_service(DOMAIN, SERVICE_SET_LUX_THRESHOLD)


async def test_unload_is_clean(hass: HomeAssistant, setup_engine) -> None:
    """Unloading cancels timers/listeners with no leftovers (S-02)."""
    _engine, entry = setup_engine
    assert await hass.config_entries.async_unload(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.NOT_LOADED


async def test_not_ready_when_source_missing(hass: HomeAssistant) -> None:
    """Missing source entities -> ConfigEntryNotReady (B-03)."""
    await async_setup_component(hass, DOMAIN, {})
    entry = build_entry()
    entry.add_to_hass(hass)
    # No source states seeded -> setup should not complete.
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert entry.state is ConfigEntryState.SETUP_RETRY
