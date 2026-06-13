"""Diagnostic sensor platform (contracts/entities.md §Sensors).

All sensors are ``EntityCategory.DIAGNOSTIC`` thin observers of the engine.
Noisy diagnostics (raw timers, click internals) are disabled by default (G-09).
Counts satisfy FR-051 (14+ sensors).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import LIGHT_LUX, EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .const import (
    CONF_CLICK_TIME_WINDOW,
    KEY_ACTING_USER,
    KEY_ADAPTIVE_COUNT,
    KEY_ADAPTIVE_FACTOR,
    KEY_CLICK_COUNT,
    KEY_CLICK_WINDOW,
    KEY_EFFECTIVE_TIMEOUT,
    KEY_FAILSAFE_TIMER,
    KEY_INTERACTION_TYPE,
    KEY_LAST_MANUAL,
    KEY_LAST_MOTION,
    KEY_LUX_CURRENT,
    KEY_LUX_EFFECTIVE_THRESHOLD,
    KEY_NO_MOTION_TIMER,
    KEY_OCCUPANCY_TIMER,
    KEY_PROFILE,
    KEY_STATE,
    KEY_WARNING_TIMER,
    BrightnessProfile,
    EngineState,
)
from .coordinator import AreaEngine
from .entity import LightManagerEntity

if TYPE_CHECKING:
    from . import LightManagerConfigEntry

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class LMSensorDescription(SensorEntityDescription):
    """Sensor description plus a value getter reading from the engine."""

    value_fn: Callable[[AreaEngine], Any]
    attributes_fn: Callable[[AreaEngine], dict[str, Any]] | None = None


SENSORS: tuple[LMSensorDescription, ...] = (
    LMSensorDescription(
        key=KEY_STATE,
        translation_key=KEY_STATE,
        device_class=SensorDeviceClass.ENUM,
        options=[s.value for s in EngineState],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda e: e.state.value,
        attributes_fn=lambda e: e.card_attributes(),
    ),
    LMSensorDescription(
        key=KEY_PROFILE,
        translation_key=KEY_PROFILE,
        device_class=SensorDeviceClass.ENUM,
        options=[p.value for p in BrightnessProfile],
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda e: e.current_profile.value,
    ),
    LMSensorDescription(
        key=KEY_LUX_CURRENT,
        translation_key=KEY_LUX_CURRENT,
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda e: round(e.lux_current, 1),
    ),
    LMSensorDescription(
        key=KEY_LUX_EFFECTIVE_THRESHOLD,
        translation_key=KEY_LUX_EFFECTIVE_THRESHOLD,
        device_class=SensorDeviceClass.ILLUMINANCE,
        native_unit_of_measurement=LIGHT_LUX,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda e: round(e.lux_effective_threshold, 1),
    ),
    LMSensorDescription(
        key=KEY_EFFECTIVE_TIMEOUT,
        translation_key=KEY_EFFECTIVE_TIMEOUT,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value_fn=lambda e: round(e.effective_timeout),
    ),
    # --- Disabled-by-default (noisy) diagnostics (G-09) --- #
    LMSensorDescription(
        key=KEY_OCCUPANCY_TIMER,
        translation_key=KEY_OCCUPANCY_TIMER,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: round(e.effective_timeout),
    ),
    LMSensorDescription(
        key=KEY_WARNING_TIMER,
        translation_key=KEY_WARNING_TIMER,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: round(e.param("warning_dim_duration")),
    ),
    LMSensorDescription(
        key=KEY_FAILSAFE_TIMER,
        translation_key=KEY_FAILSAFE_TIMER,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: round(e.param("failsafe_timeout")),
    ),
    LMSensorDescription(
        key=KEY_NO_MOTION_TIMER,
        translation_key=KEY_NO_MOTION_TIMER,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: round(e.param("no_motion_timeout")),
    ),
    LMSensorDescription(
        key=KEY_ADAPTIVE_FACTOR,
        translation_key=KEY_ADAPTIVE_FACTOR,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: round(e.adaptive_factor, 3),
    ),
    LMSensorDescription(
        key=KEY_ADAPTIVE_COUNT,
        translation_key=KEY_ADAPTIVE_COUNT,
        state_class=SensorStateClass.MEASUREMENT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: e.adaptive_count,
    ),
    LMSensorDescription(
        key=KEY_CLICK_COUNT,
        translation_key=KEY_CLICK_COUNT,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: e.click_count,
    ),
    LMSensorDescription(
        key=KEY_INTERACTION_TYPE,
        translation_key=KEY_INTERACTION_TYPE,
        device_class=SensorDeviceClass.ENUM,
        options=["physical", "automation", "ui"],
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: (e.interaction_type.value if e.interaction_type else None),
    ),
    LMSensorDescription(
        key=KEY_ACTING_USER,
        translation_key=KEY_ACTING_USER,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: e.acting_user,
    ),
    LMSensorDescription(
        key=KEY_CLICK_WINDOW,
        translation_key=KEY_CLICK_WINDOW,
        device_class=SensorDeviceClass.DURATION,
        native_unit_of_measurement=UnitOfTime.SECONDS,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: e.param(CONF_CLICK_TIME_WINDOW),
    ),
    LMSensorDescription(
        key=KEY_LAST_MOTION,
        translation_key=KEY_LAST_MOTION,
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: e.last_motion,
    ),
    LMSensorDescription(
        key=KEY_LAST_MANUAL,
        translation_key=KEY_LAST_MANUAL,
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_category=EntityCategory.DIAGNOSTIC,
        entity_registry_enabled_default=False,
        value_fn=lambda e: e.last_manual,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: LightManagerConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create all diagnostic sensors for the area."""
    engine = entry.runtime_data
    async_add_entities(LightManagerSensor(engine, desc) for desc in SENSORS)


class LightManagerSensor(LightManagerEntity, SensorEntity):
    """A single diagnostic sensor reading from the engine."""

    entity_description: LMSensorDescription

    def __init__(self, engine: AreaEngine, description: LMSensorDescription) -> None:
        super().__init__(engine, description.key)
        self.entity_description = description

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self._engine)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attributes_fn is None:
            return None
        return self.entity_description.attributes_fn(self._engine)
