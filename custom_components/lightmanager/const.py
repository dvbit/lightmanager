"""Constants for the Light Manager integration.

All domain-wide constants live here so platform files stay free of literals
(constitution Article XVII B-11 common-modules). Values map directly to
``data-model.md`` §1 (runtime parameters) and ``contracts/entities.md``.
"""

from __future__ import annotations

from enum import StrEnum
from typing import Final

DOMAIN: Final = "lightmanager"

# Platforms forwarded from the config entry (one device per area groups them).
PLATFORMS: Final = ["light", "sensor", "number", "button"]

# Dispatcher signal template — entities subscribe to engine-state refreshes
# (research R2: thin observer entities, no per-entity logic).
SIGNAL_ENGINE_UPDATED: Final = f"{DOMAIN}_engine_updated_{{entry_id}}"

# Store (helpers.storage.Store) for runtime state that must survive restarts
# (research R5 / FR-053). Versioned for forward migrations.
STORAGE_VERSION: Final = 1
STORAGE_KEY_TEMPLATE: Final = f"{DOMAIN}.{{entry_id}}"

# Service (registered in async_setup, B-09 / contracts/service.md).
SERVICE_SET_LUX_THRESHOLD: Final = "set_lux_threshold"

# Frontend card resource (FR-058 / research R9).
CARD_FILENAME: Final = "lightmanager-card.js"
CARD_URL_PATH: Final = f"/{DOMAIN}/{CARD_FILENAME}"

# --------------------------------------------------------------------------- #
# Config-entry wiring keys (entry.data — config-flow steps 1-3, data-model §1)
# --------------------------------------------------------------------------- #
CONF_AREA_ID: Final = "area_id"
CONF_NAME: Final = "name"
CONF_MOTION_SENSORS: Final = "motion_sensors"
CONF_OCCUPANCY_SENSOR: Final = "occupancy_sensor"
CONF_LUX_SENSOR: Final = "lux_sensor"
CONF_BULBS: Final = "bulbs"
CONF_RELAY: Final = "relay"
CONF_SOFT_BULBS: Final = "soft_bulbs"
CONF_SOFT_RELAY: Final = "soft_relay"
CONF_MONITORED_SWITCH: Final = "monitored_switch"
CONF_SUSPEND_ENTITY: Final = "suspend_entity"
CONF_PROFILE_MODE: Final = "profile_mode"
CONF_SOFT_ENTITY: Final = "soft_entity"
CONF_SOFT_TIME_START: Final = "soft_time_start"
CONF_SOFT_TIME_END: Final = "soft_time_end"

# --------------------------------------------------------------------------- #
# Runtime parameter keys (entry.options — config-flow steps 4-5 + number
# entities, data-model §1). Each is mirrored by a number entity (FR-051/052).
# --------------------------------------------------------------------------- #
CONF_LUX_THRESHOLD: Final = "lux_threshold"
CONF_LUX_HYSTERESIS_PCT: Final = "lux_hysteresis_pct"
CONF_LUX_HYSTERESIS_TIME: Final = "lux_hysteresis_time"
CONF_NORMAL_BRIGHTNESS: Final = "normal_brightness"
CONF_SOFT_BRIGHTNESS: Final = "soft_brightness"
CONF_OCCUPANCY_TIMEOUT: Final = "occupancy_timeout"
CONF_WARNING_DIM_PCT: Final = "warning_dim_pct"
CONF_WARNING_DIM_DURATION: Final = "warning_dim_duration"
CONF_FAILSAFE_TIMEOUT: Final = "failsafe_timeout"
CONF_NO_MOTION_TIMEOUT: Final = "no_motion_timeout"
CONF_TEMP_OVERRIDE_TIMEOUT: Final = "temp_override_timeout"
CONF_PERM_OVERRIDE_TIMEOUT: Final = "perm_override_timeout"
CONF_CLICK_TIME_WINDOW: Final = "click_time_window"
CONF_ADAPTIVE_WINDOW: Final = "adaptive_window"
CONF_ADAPTIVE_THRESHOLD: Final = "adaptive_threshold"
CONF_ADAPTIVE_MULTIPLIER: Final = "adaptive_multiplier"
CONF_ADAPTIVE_MAX_FACTOR: Final = "adaptive_max_factor"

# Profile-mode enum values.
PROFILE_MODE_TIME: Final = "time"
PROFILE_MODE_ENTITY: Final = "entity"

# --------------------------------------------------------------------------- #
# Defaults (data-model §1). Surfaced here so config-flow, number entities and
# the engine share one authoritative source (CHK003 traceability).
# --------------------------------------------------------------------------- #
DEFAULTS: Final[dict[str, float]] = {
    CONF_LUX_THRESHOLD: 50,
    CONF_LUX_HYSTERESIS_PCT: 10,
    CONF_LUX_HYSTERESIS_TIME: 5,
    CONF_NORMAL_BRIGHTNESS: 255,
    CONF_SOFT_BRIGHTNESS: 64,
    CONF_OCCUPANCY_TIMEOUT: 300,
    CONF_WARNING_DIM_PCT: 30,
    CONF_WARNING_DIM_DURATION: 10,
    CONF_FAILSAFE_TIMEOUT: 7200,
    CONF_NO_MOTION_TIMEOUT: 1800,
    CONF_TEMP_OVERRIDE_TIMEOUT: 0,
    CONF_PERM_OVERRIDE_TIMEOUT: 3600,
    CONF_CLICK_TIME_WINDOW: 1.5,
    CONF_ADAPTIVE_WINDOW: 3600,
    CONF_ADAPTIVE_THRESHOLD: 5,
    CONF_ADAPTIVE_MULTIPLIER: 1.5,
    CONF_ADAPTIVE_MAX_FACTOR: 4.0,
}

# Number-entity ranges: key -> (min, max, step, unit-key). Used by number.py
# and config-flow NumberSelectors (contracts/entities.md §Numbers).
NUMBER_RANGES: Final[dict[str, tuple[float, float, float]]] = {
    CONF_LUX_THRESHOLD: (0, 10000, 1),
    CONF_LUX_HYSTERESIS_PCT: (0, 100, 1),
    CONF_LUX_HYSTERESIS_TIME: (0, 300, 1),
    CONF_NORMAL_BRIGHTNESS: (1, 255, 1),
    CONF_SOFT_BRIGHTNESS: (1, 255, 1),
    CONF_OCCUPANCY_TIMEOUT: (0, 86400, 1),
    CONF_WARNING_DIM_PCT: (1, 100, 1),
    CONF_WARNING_DIM_DURATION: (0, 600, 1),
    CONF_FAILSAFE_TIMEOUT: (0, 86400, 1),
    CONF_NO_MOTION_TIMEOUT: (0, 86400, 1),
    CONF_TEMP_OVERRIDE_TIMEOUT: (0, 86400, 1),
    CONF_PERM_OVERRIDE_TIMEOUT: (0, 86400, 1),
    CONF_CLICK_TIME_WINDOW: (0.5, 10, 0.1),
    CONF_ADAPTIVE_WINDOW: (0, 86400, 1),
    CONF_ADAPTIVE_THRESHOLD: (0, 100, 1),
    CONF_ADAPTIVE_MULTIPLIER: (1.0, 10.0, 0.1),
    CONF_ADAPTIVE_MAX_FACTOR: (1.0, 20.0, 0.1),
}

# Ordered list of runtime params (stable iteration for entities/flow).
RUNTIME_PARAMS: Final = tuple(DEFAULTS.keys())


class EngineState(StrEnum):
    """Per-area state machine values (spec Key Entities / data-model §2)."""

    IDLE = "idle"
    ACTIVE = "active"
    WARNING = "warning"
    TEMP_OVERRIDE = "temp_override"
    PERM_OVERRIDE = "perm_override"
    SUSPENDED = "suspended"


# States in which automatic light control is frozen and motion/occupancy are
# ignored for control (FR-037).
OVERRIDE_STATES: Final = (EngineState.TEMP_OVERRIDE, EngineState.PERM_OVERRIDE)


class BrightnessProfile(StrEnum):
    """Active lighting preset for an area (spec Key Entities / data-model §4)."""

    NORMAL = "normal"
    SOFT = "soft"


class InteractionType(StrEnum):
    """Classification of a monitored-switch state change (FR-028 / research R4)."""

    PHYSICAL = "physical"
    AUTOMATION = "automation"
    UI = "ui"


# --------------------------------------------------------------------------- #
# Entity unique_id key suffixes (B-05: unique_id = f"{entry_id}_{key}").
# --------------------------------------------------------------------------- #
# Light
KEY_CONTROLLER: Final = "controller"

# Sensors (contracts/entities.md §Sensors)
KEY_STATE: Final = "state"
KEY_PROFILE: Final = "profile"
KEY_OCCUPANCY_TIMER: Final = "occupancy_timer"
KEY_WARNING_TIMER: Final = "warning_timer"
KEY_FAILSAFE_TIMER: Final = "failsafe_timer"
KEY_NO_MOTION_TIMER: Final = "no_motion_timer"
KEY_LUX_CURRENT: Final = "lux_current"
KEY_LUX_EFFECTIVE_THRESHOLD: Final = "lux_effective_threshold"
KEY_ADAPTIVE_FACTOR: Final = "adaptive_factor"
KEY_ADAPTIVE_COUNT: Final = "adaptive_count"
KEY_EFFECTIVE_TIMEOUT: Final = "effective_timeout"
KEY_CLICK_COUNT: Final = "click_count"
KEY_INTERACTION_TYPE: Final = "interaction_type"
KEY_ACTING_USER: Final = "acting_user"
KEY_CLICK_WINDOW: Final = "click_window"
KEY_LAST_MOTION: Final = "last_motion"
KEY_LAST_MANUAL: Final = "last_manual"

# Button
KEY_SET_LUX_THRESHOLD: Final = "set_lux_threshold"

# Logger child name (S-04 log-when-unavailable).
LOGGER_NAME: Final = f"custom_components.{DOMAIN}"
