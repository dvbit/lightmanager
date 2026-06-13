"""Button platform — 'set lux threshold from sensor' (contracts/entities.md §Button).

Pressing invokes the same shared logic as the ``set_lux_threshold`` action
(contracts/service.md): read the area's lux sensor and store its value as the
new ``lux_threshold``.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from homeassistant.components.button import ButtonEntity
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KEY_SET_LUX_THRESHOLD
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
    """Create the set-lux-threshold button for the area."""
    async_add_entities([SetLuxThresholdButton(entry.runtime_data)])


class SetLuxThresholdButton(LightManagerEntity, ButtonEntity):
    """Sets lux_threshold to the current lux reading (FR-051 / §13)."""

    _attr_entity_category = EntityCategory.CONFIG

    def __init__(self, engine: AreaEngine) -> None:
        super().__init__(engine, KEY_SET_LUX_THRESHOLD)

    async def async_press(self) -> None:
        await self._engine.async_set_lux_threshold_from_sensor()
