"""set_lux_threshold action tests (T053, contracts/service.md, S-06)."""

from __future__ import annotations

import pytest

from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ServiceValidationError
from homeassistant.helpers import entity_registry as er

from custom_components.lightmanager.const import DOMAIN, SERVICE_SET_LUX_THRESHOLD

from .conftest import LUX


def _controller_entity(hass: HomeAssistant, entry_id: str) -> str:
    registry = er.async_get(hass)
    for e in er.async_entries_for_config_entry(registry, entry_id):
        if e.entity_id.startswith("light."):
            return e.entity_id
    raise AssertionError("controller not found")


async def test_set_lux_success(hass: HomeAssistant, setup_engine) -> None:
    """Threshold updated to current lux reading and persisted."""
    _engine, entry = setup_engine
    hass.states.async_set(LUX, "73")
    controller = _controller_entity(hass, entry.entry_id)
    await hass.services.async_call(
        DOMAIN, SERVICE_SET_LUX_THRESHOLD, {"entity_id": controller}, blocking=True
    )
    await hass.async_block_till_done()
    assert entry.options["lux_threshold"] == 73


async def test_set_lux_unavailable_source(hass: HomeAssistant, setup_engine) -> None:
    """Unavailable lux source -> ServiceValidationError (S-06)."""
    _engine, entry = setup_engine
    hass.states.async_set(LUX, "unavailable")
    controller = _controller_entity(hass, entry.entry_id)
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN, SERVICE_SET_LUX_THRESHOLD, {"entity_id": controller}, blocking=True
        )


async def test_set_lux_unknown_target(hass: HomeAssistant, setup_engine) -> None:
    """Unknown target -> ServiceValidationError (area_not_found)."""
    with pytest.raises(ServiceValidationError):
        await hass.services.async_call(
            DOMAIN,
            SERVICE_SET_LUX_THRESHOLD,
            {"entity_id": "light.does_not_exist"},
            blocking=True,
        )
