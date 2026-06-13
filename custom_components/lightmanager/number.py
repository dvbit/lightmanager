"""Number platform — runtime-adjustable parameters (contracts/entities.md §Numbers).

One ``EntityCategory.CONFIG`` number per runtime parameter (17, ≥13 required by
FR-051). Setting a value persists through the config entry options (FR-052) and
triggers the engine to re-read and re-evaluate.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import DEFAULTS, NUMBER_RANGES, RUNTIME_PARAMS
from .coordinator import AreaEngine
from .entity import LightManagerEntity

if TYPE_CHECKING:
    from . import LightManagerConfigEntry

PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LightManagerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create all runtime-parameter number entities."""
    engine = entry.runtime_data
    async_add_entities(ParameterNumber(engine, key) for key in RUNTIME_PARAMS)


class ParameterNumber(LightManagerEntity, NumberEntity):
    """A persisted, runtime-adjustable engine parameter."""

    _attr_entity_category = EntityCategory.CONFIG
    _attr_mode = NumberMode.BOX

    def __init__(self, engine: AreaEngine, key: str) -> None:
        super().__init__(engine, key)
        low, high, step = NUMBER_RANGES[key]
        self._attr_native_min_value = low
        self._attr_native_max_value = high
        self._attr_native_step = step

    @property
    def native_value(self) -> float:
        return self._engine.param(self._key)

    async def async_set_native_value(self, value: float) -> None:
        """Persist via config entry options, then re-evaluate (FR-052)."""
        await self._engine.async_update_param(self._key, value)


# Defaults referenced for completeness / parity checks in tests.
_DEFAULTS = DEFAULTS
