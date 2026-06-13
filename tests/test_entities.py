"""Entity inventory + persistence tests (T056, FR-051/052, S-03)."""

from __future__ import annotations

from homeassistant.core import HomeAssistant
from homeassistant.helpers import entity_registry as er

from custom_components.lightmanager.const import (
    DOMAIN,
    KEY_FAILSAFE_TIMER,
    KEY_LAST_MANUAL,
    KEY_LAST_MOTION,
    KEY_NO_MOTION_TIMER,
    RUNTIME_PARAMS,
)
from custom_components.lightmanager.sensor import SENSORS

from .conftest import LUX


def _entities_for_entry(hass: HomeAssistant, entry_id: str) -> list[str]:
    registry = er.async_get(hass)
    return [e.entity_id for e in er.async_entries_for_config_entry(registry, entry_id)]


async def test_inventory_counts(hass: HomeAssistant, setup_engine) -> None:
    """1 light, 14+ sensors, 13+ numbers, 1 button (FR-051)."""
    _engine, entry = setup_engine
    ids = _entities_for_entry(hass, entry.entry_id)
    lights = [e for e in ids if e.startswith("light.")]
    sensors = [e for e in ids if e.startswith("sensor.")]
    numbers = [e for e in ids if e.startswith("number.")]
    buttons = [e for e in ids if e.startswith("button.")]
    assert len(lights) == 1
    assert len(sensors) >= 14
    assert len(numbers) >= 13
    assert len(buttons) == 1


async def test_all_contract_sensor_keys_present(
    hass: HomeAssistant, setup_engine
) -> None:
    """Every sensor key in the contract is registered (incl. timers)."""
    _engine, entry = setup_engine
    registry = er.async_get(hass)
    keys = {
        registry.async_get(e.entity_id).translation_key
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
        if e.entity_id.startswith("sensor.")
    }
    for required in (KEY_FAILSAFE_TIMER, KEY_NO_MOTION_TIMER, KEY_LAST_MOTION, KEY_LAST_MANUAL):
        assert required in keys
    # Description list matches what was created.
    assert {d.key for d in SENSORS}.issubset(keys)


async def test_number_count_matches_params(hass: HomeAssistant, setup_engine) -> None:
    """One number entity per runtime parameter (17)."""
    _engine, entry = setup_engine
    numbers = [e for e in _entities_for_entry(hass, entry.entry_id) if e.startswith("number.")]
    assert len(numbers) == len(RUNTIME_PARAMS)


async def test_number_change_persists(hass: HomeAssistant, setup_engine) -> None:
    """Setting a number persists through options (FR-052/SC-005)."""
    _engine, entry = setup_engine
    numbers = [e for e in _entities_for_entry(hass, entry.entry_id) if "lux_threshold" in e]
    assert numbers
    await hass.services.async_call(
        "number", "set_value", {"entity_id": numbers[0], "value": 123}, blocking=True
    )
    await hass.async_block_till_done()
    assert entry.options["lux_threshold"] == 123


async def test_entities_unavailable_when_source_lost(
    hass: HomeAssistant, setup_engine
) -> None:
    """Entities go unavailable when a required source is lost (S-03)."""
    engine, _ = setup_engine
    hass.states.async_set(LUX, "unavailable")
    await hass.async_block_till_done()
    assert not engine.available
