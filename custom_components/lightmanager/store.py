"""Restart-safe persistence for per-area engine state (FR-053 / research R5).

Runtime state that is neither user configuration nor reconstructable after a
restart (current override mode, frozen light state, last-manual timestamp,
adaptive activation history) is persisted through ``helpers.storage.Store``.
User-tunable parameters live in the config entry instead (number entities).
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .const import (
    STORAGE_KEY_TEMPLATE,
    STORAGE_VERSION,
    BrightnessProfile,
    EngineState,
)


@dataclass
class EngineData:
    """Snapshot of the per-area state machine that must survive restarts.

    Mirrors ``data-model.md`` §2 (EngineState table).
    """

    state: EngineState = EngineState.IDLE
    # True if the managed light was ON when an override froze it (FR-033/035).
    frozen_on: bool = False
    # Brightness to restore if a warning dim is cancelled (FR-022).
    pre_dim_brightness: int | None = None
    # Last physical-click action (§14 / last_manual sensor).
    last_manual_time: datetime | None = None
    # idle->active timestamps for the rolling adaptive window (R6).
    activation_times: list[datetime] = field(default_factory=list)
    # Profile in force when the light last activated (drives soft/primary off).
    active_profile_at_on: BrightnessProfile = BrightnessProfile.NORMAL

    def to_dict(self) -> dict[str, Any]:
        """Serialise to JSON-safe primitives for the Store."""
        data = asdict(self)
        data["state"] = self.state.value
        data["active_profile_at_on"] = self.active_profile_at_on.value
        data["last_manual_time"] = (
            self.last_manual_time.isoformat() if self.last_manual_time else None
        )
        data["activation_times"] = [t.isoformat() for t in self.activation_times]
        return data

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> EngineData:
        """Rebuild from a previously stored dict, tolerant of missing keys."""
        if not raw:
            return cls()
        last_manual_raw = raw.get("last_manual_time")
        return cls(
            state=EngineState(raw.get("state", EngineState.IDLE.value)),
            frozen_on=bool(raw.get("frozen_on", False)),
            pre_dim_brightness=raw.get("pre_dim_brightness"),
            last_manual_time=(dt_util.parse_datetime(last_manual_raw) if last_manual_raw else None),
            activation_times=[
                parsed
                for ts in raw.get("activation_times", [])
                if (parsed := dt_util.parse_datetime(ts)) is not None
            ],
            active_profile_at_on=BrightnessProfile(
                raw.get("active_profile_at_on", BrightnessProfile.NORMAL.value)
            ),
        )


class EngineStore:
    """Thin async wrapper around ``Store`` scoped to one config entry."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._store: Store[dict[str, Any]] = Store(
            hass,
            STORAGE_VERSION,
            STORAGE_KEY_TEMPLATE.format(entry_id=entry_id),
        )

    async def async_load(self) -> EngineData:
        """Load persisted engine state (returns defaults if absent)."""
        return EngineData.from_dict(await self._store.async_load())

    async def async_save(self, data: EngineData) -> None:
        """Persist engine state."""
        await self._store.async_save(data.to_dict())

    async def async_remove(self) -> None:
        """Delete the store on integration removal (FR-066)."""
        await self._store.async_remove()
