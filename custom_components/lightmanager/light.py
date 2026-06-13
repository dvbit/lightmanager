"""Controller light platform — the area's main on/off + brightness entity.

Turning this entity on/off is treated as an automatic command and drives the
managed actuators through the engine (contracts/entities.md §Light).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar

from homeassistant.components.light import ColorMode, LightEntity
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import KEY_CONTROLLER
from .entity import LightManagerEntity

if TYPE_CHECKING:
    from . import LightManagerConfigEntry

# Event-driven; no I/O contention between entity updates (S-07).
PARALLEL_UPDATES = 0


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LightManagerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the controller light for the area."""
    async_add_entities([ControllerLight(entry.runtime_data)])


class ControllerLight(LightManagerEntity, LightEntity):
    """Reflects the engine's target light state for the area."""

    _attr_supported_color_modes: ClassVar[set[ColorMode]] = {ColorMode.BRIGHTNESS}
    _attr_color_mode = ColorMode.BRIGHTNESS

    def __init__(self, engine: Any) -> None:
        super().__init__(engine, KEY_CONTROLLER)

    @property
    def is_on(self) -> bool:
        return self._engine.is_on

    @property
    def brightness(self) -> int | None:
        return self._engine.brightness if self._engine.is_on else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        from homeassistant.components.light import ATTR_BRIGHTNESS

        await self._engine.async_controller_turn_on(kwargs.get(ATTR_BRIGHTNESS))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._engine.async_controller_turn_off()
