"""Diagnostics support (G-06): redacted config + live engine snapshot."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.core import HomeAssistant

from .const import CONF_AREA_ID, CONF_NAME

if TYPE_CHECKING:
    from . import LightManagerConfigEntry

# Area id / display name can identify a home layout — redact.
TO_REDACT = {CONF_AREA_ID, CONF_NAME}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: LightManagerConfigEntry
) -> dict[str, Any]:
    """Return redacted config plus a live state-machine snapshot."""
    engine = entry.runtime_data
    return {
        "entry": {
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": dict(entry.options),
        },
        "engine": engine.as_diagnostics(),
    }
