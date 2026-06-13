"""The Light Manager integration.

Sets up the per-area :class:`AreaEngine` (stored in ``entry.runtime_data``,
B-07), registers the ``set_lux_threshold`` action (B-09), and auto-registers
the bundled Lovelace card as a frontend resource (FR-058 / research R9) so no
manual file copy is needed. Unloading cancels every timer/listener and
deregisters the card (FR-066 / S-02).
"""

from __future__ import annotations

from pathlib import Path

from homeassistant.components.frontend import add_extra_js_url
from homeassistant.components.http import StaticPathConfig
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import ATTR_ENTITY_ID
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import ConfigEntryNotReady, ServiceValidationError
from homeassistant.helpers import config_validation as cv, entity_registry as er
import voluptuous as vol

from .const import (
    CARD_FILENAME,
    CARD_URL_PATH,
    DOMAIN,
    KEY_CONTROLLER,
    PLATFORMS,
    SERVICE_SET_LUX_THRESHOLD,
)
from .coordinator import AreaEngine

# Typed config entry carrying the per-area engine (B-07).
LightManagerConfigEntry = ConfigEntry[AreaEngine]

_CARD_REGISTERED_KEY = f"{DOMAIN}_card_registered"


async def async_setup(hass: HomeAssistant, _config: dict) -> bool:
    """Register the integration-wide action (B-09 / contracts/service.md)."""

    async def _handle_set_lux_threshold(call: ServiceCall) -> None:
        engines = _engines_for_targets(hass, call)
        if not engines:
            raise ServiceValidationError(
                translation_domain=DOMAIN, translation_key="area_not_found"
            )
        for engine in engines:
            await engine.async_set_lux_threshold_from_sensor()

    hass.services.async_register(
        DOMAIN,
        SERVICE_SET_LUX_THRESHOLD,
        _handle_set_lux_threshold,
        schema=vol.Schema({vol.Required(ATTR_ENTITY_ID): cv.entity_ids}),
    )
    return True


def _engines_for_targets(hass: HomeAssistant, call: ServiceCall) -> list[AreaEngine]:
    """Resolve targeted controller light entities back to their engines."""
    registry = er.async_get(hass)
    wanted: set[str] = set()
    for entity_id in call.data[ATTR_ENTITY_ID]:
        entry = registry.async_get(entity_id)
        if entry is not None and entry.config_entry_id is not None:
            wanted.add(entry.config_entry_id)
    engines: list[AreaEngine] = []
    for config_entry in hass.config_entries.async_entries(DOMAIN):
        if config_entry.entry_id in wanted and config_entry.state.recoverable:
            engine = getattr(config_entry, "runtime_data", None)
            if engine is not None:
                engines.append(engine)
    return engines


async def _async_register_card(hass: HomeAssistant) -> None:
    """Serve and register the card once, for the whole HA instance (FR-058)."""
    if hass.data.get(_CARD_REGISTERED_KEY):
        return
    card_path = Path(__file__).parent / "frontend" / CARD_FILENAME
    await hass.http.async_register_static_paths(
        [StaticPathConfig(CARD_URL_PATH, str(card_path), cache_headers=False)]
    )
    add_extra_js_url(hass, CARD_URL_PATH)
    hass.data[_CARD_REGISTERED_KEY] = True


async def async_setup_entry(hass: HomeAssistant, entry: LightManagerConfigEntry) -> bool:
    """Set up one area from a config entry."""
    # B-03 test-before-setup: required source entities must exist.
    engine = AreaEngine(hass, entry)
    missing = [e for e in engine._required_sensors if hass.states.get(e) is None]
    if missing:
        raise ConfigEntryNotReady(f"Source entities not yet available: {missing}")

    await _async_register_card(hass)
    await engine.async_start()
    engine.check_for_removed_sources()
    entry.runtime_data = engine

    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: LightManagerConfigEntry) -> None:
    """Reload-light path: re-read options and re-evaluate (G-13)."""
    await entry.runtime_data.async_options_updated()


async def async_unload_entry(hass: HomeAssistant, entry: LightManagerConfigEntry) -> bool:
    """Unload an area, cancelling all timers/listeners (S-02 / FR-066)."""
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        await entry.runtime_data.async_unload()
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: LightManagerConfigEntry) -> None:
    """Delete persisted engine state when the entry is removed (FR-066)."""
    engine = AreaEngine(hass, entry)
    await engine.async_remove()


# Re-export so platform files can import the controller key conveniently.
__all__ = ["KEY_CONTROLLER"]
