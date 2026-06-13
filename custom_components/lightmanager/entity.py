"""Shared entity base for Light Manager platforms.

Every exposed entity is a thin observer of the per-area ``AreaEngine``
(research R2). The base wires the common ``DeviceInfo`` (one device per area,
G-01), ``has_entity_name``/``translation_key`` (B-06), unique_id (B-05),
``should_poll = False`` (B-10), source-driven availability (S-03), and the
dispatcher subscription that refreshes state on engine updates.
"""

from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.dispatcher import async_dispatcher_connect
from homeassistant.helpers.entity import Entity

from .const import DOMAIN, SIGNAL_ENGINE_UPDATED
from .coordinator import AreaEngine


class LightManagerEntity(Entity):
    """Base class shared by all Light Manager platform entities."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(self, engine: AreaEngine, key: str) -> None:
        """Bind the entity to its engine and a stable key suffix."""
        self._engine = engine
        self._key = key
        self._attr_unique_id = f"{engine.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, engine.entry_id)},
            name=engine.area_name,
            manufacturer="Light Manager",
            model="Area Light Automation",
            entry_type=None,
        )

    async def async_added_to_hass(self) -> None:
        """Subscribe to engine refresh signals (B-08 entity-event-setup)."""
        self.async_on_remove(
            async_dispatcher_connect(
                self.hass,
                SIGNAL_ENGINE_UPDATED.format(entry_id=self._engine.entry_id),
                self._handle_engine_update,
            )
        )

    def _handle_engine_update(self) -> None:
        """Write updated state when the engine signals a change."""
        if self.hass is not None:
            self.async_write_ha_state()

    @property
    def available(self) -> bool:
        """Entities go unavailable when a required source entity is lost (S-03)."""
        return self._engine.available
