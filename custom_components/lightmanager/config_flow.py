"""Config & options flow for Light Manager (FR-054..057, B-01, contracts/config-flow.md).

UI-only setup: a 5-step config flow (area, sensors, actuators, timings, profiles)
plus an options flow that mirrors steps 2-5 for reconfiguration (G-13). All entity
selectors are restricted to entities belonging to the chosen area (FR-057) via
``include_entities``.
"""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.selector import (
    AreaSelector,
    EntitySelector,
    EntitySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    SelectSelector,
    SelectSelectorConfig,
    SelectSelectorMode,
    TextSelector,
    TimeSelector,
)
import voluptuous as vol

from .const import (
    CONF_ADAPTIVE_MAX_FACTOR,
    CONF_ADAPTIVE_MULTIPLIER,
    CONF_ADAPTIVE_THRESHOLD,
    CONF_ADAPTIVE_WINDOW,
    CONF_AREA_ID,
    CONF_BULBS,
    CONF_CLICK_TIME_WINDOW,
    CONF_FAILSAFE_TIMEOUT,
    CONF_LUX_HYSTERESIS_PCT,
    CONF_LUX_HYSTERESIS_TIME,
    CONF_LUX_SENSOR,
    CONF_LUX_THRESHOLD,
    CONF_MONITORED_SWITCH,
    CONF_MOTION_SENSORS,
    CONF_NAME,
    CONF_NO_MOTION_TIMEOUT,
    CONF_NORMAL_BRIGHTNESS,
    CONF_OCCUPANCY_SENSOR,
    CONF_OCCUPANCY_TIMEOUT,
    CONF_PERM_OVERRIDE_TIMEOUT,
    CONF_PROFILE_MODE,
    CONF_RELAY,
    CONF_SOFT_BRIGHTNESS,
    CONF_SOFT_BULBS,
    CONF_SOFT_ENTITY,
    CONF_SOFT_RELAY,
    CONF_SOFT_TIME_END,
    CONF_SOFT_TIME_START,
    CONF_SUSPEND_ENTITY,
    CONF_TEMP_OVERRIDE_TIMEOUT,
    CONF_WARNING_DIM_DURATION,
    CONF_WARNING_DIM_PCT,
    DEFAULTS,
    DOMAIN,
    NUMBER_RANGES,
    PROFILE_MODE_ENTITY,
    PROFILE_MODE_TIME,
)

# Wiring keys persisted in entry.data (steps 1-3 + step-5 profile wiring).
_WIRING_KEYS = (
    CONF_AREA_ID,
    CONF_NAME,
    CONF_MOTION_SENSORS,
    CONF_OCCUPANCY_SENSOR,
    CONF_LUX_SENSOR,
    CONF_BULBS,
    CONF_RELAY,
    CONF_SOFT_BULBS,
    CONF_SOFT_RELAY,
    CONF_MONITORED_SWITCH,
    CONF_SUSPEND_ENTITY,
    CONF_PROFILE_MODE,
    CONF_SOFT_ENTITY,
    CONF_SOFT_TIME_START,
    CONF_SOFT_TIME_END,
)

# Runtime params persisted in entry.options (steps 4-5).
_OPTION_KEYS = (
    CONF_LUX_THRESHOLD,
    CONF_LUX_HYSTERESIS_PCT,
    CONF_LUX_HYSTERESIS_TIME,
    CONF_OCCUPANCY_TIMEOUT,
    CONF_WARNING_DIM_PCT,
    CONF_WARNING_DIM_DURATION,
    CONF_FAILSAFE_TIMEOUT,
    CONF_NO_MOTION_TIMEOUT,
    CONF_TEMP_OVERRIDE_TIMEOUT,
    CONF_PERM_OVERRIDE_TIMEOUT,
    CONF_CLICK_TIME_WINDOW,
    CONF_NORMAL_BRIGHTNESS,
    CONF_SOFT_BRIGHTNESS,
    CONF_ADAPTIVE_WINDOW,
    CONF_ADAPTIVE_THRESHOLD,
    CONF_ADAPTIVE_MULTIPLIER,
    CONF_ADAPTIVE_MAX_FACTOR,
)


def _area_entities(hass: HomeAssistant, area_id: str, domains: list[str]) -> list[str]:
    """Entity IDs in the given area filtered by domain (FR-057)."""
    registry = er.async_get(hass)
    return [
        entry.entity_id
        for entry in er.async_entries_for_area(registry, area_id)
        if entry.domain in domains
    ]


def _number_selector(key: str) -> NumberSelector:
    low, high, step = NUMBER_RANGES[key]
    return NumberSelector(
        NumberSelectorConfig(min=low, max=high, step=step, mode=NumberSelectorMode.BOX)
    )


class LightManagerConfigFlow(ConfigFlow, domain=DOMAIN):
    """Five-step configuration flow."""

    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return LightManagerOptionsFlow()

    # --- Step 1: area ------------------------------------------------- #
    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            area_id = user_input[CONF_AREA_ID]
            await self.async_set_unique_id(area_id)
            self._abort_if_unique_id_configured()  # B-04
            self._data[CONF_AREA_ID] = area_id
            self._data[CONF_NAME] = user_input.get(CONF_NAME) or area_id
            return await self.async_step_sensors()
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_AREA_ID): AreaSelector(),
                    vol.Optional(CONF_NAME): TextSelector(),
                }
            ),
        )

    # --- Step 2: sensors ---------------------------------------------- #
    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_MOTION_SENSORS):
                errors["base"] = "entity_not_found"
            else:
                self._data.update(user_input)
                return await self.async_step_actuators()
        area_id = self._data[CONF_AREA_ID]
        binary = _area_entities(self.hass, area_id, [Platform.BINARY_SENSOR])
        sensors = _area_entities(self.hass, area_id, [Platform.SENSOR])
        return self.async_show_form(
            step_id="sensors",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_MOTION_SENSORS): EntitySelector(
                        EntitySelectorConfig(
                            domain=Platform.BINARY_SENSOR,
                            multiple=True,
                            include_entities=binary,
                        )
                    ),
                    vol.Required(CONF_OCCUPANCY_SENSOR): EntitySelector(
                        EntitySelectorConfig(domain=Platform.BINARY_SENSOR, include_entities=binary)
                    ),
                    vol.Required(CONF_LUX_SENSOR): EntitySelector(
                        EntitySelectorConfig(
                            domain=Platform.SENSOR,
                            device_class="illuminance",
                            include_entities=sensors,
                        )
                    ),
                }
            ),
        )

    # --- Step 3: actuators -------------------------------------------- #
    async def async_step_actuators(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_BULBS) and not user_input.get(CONF_RELAY):
                errors["base"] = "no_actuator"  # FR-004
            else:
                self._data.update(user_input)
                return await self.async_step_timings()
        area_id = self._data[CONF_AREA_ID]
        lights = _area_entities(self.hass, area_id, [Platform.LIGHT])
        switches = _area_entities(self.hass, area_id, [Platform.SWITCH])
        switch_lights = lights + switches
        binary = _area_entities(self.hass, area_id, [Platform.BINARY_SENSOR])
        helpers = _area_entities(self.hass, area_id, ["input_boolean"]) + binary
        return self.async_show_form(
            step_id="actuators",
            errors=errors,
            data_schema=vol.Schema(
                {
                    vol.Optional(CONF_BULBS): EntitySelector(
                        EntitySelectorConfig(
                            domain=Platform.LIGHT, multiple=True, include_entities=lights
                        )
                    ),
                    vol.Optional(CONF_RELAY): EntitySelector(
                        EntitySelectorConfig(domain=Platform.SWITCH, include_entities=switches)
                    ),
                    vol.Optional(CONF_SOFT_BULBS): EntitySelector(
                        EntitySelectorConfig(
                            domain=Platform.LIGHT, multiple=True, include_entities=lights
                        )
                    ),
                    vol.Optional(CONF_SOFT_RELAY): EntitySelector(
                        EntitySelectorConfig(domain=Platform.SWITCH, include_entities=switches)
                    ),
                    vol.Optional(CONF_MONITORED_SWITCH): EntitySelector(
                        EntitySelectorConfig(include_entities=switch_lights)
                    ),
                    vol.Optional(CONF_SUSPEND_ENTITY): EntitySelector(
                        EntitySelectorConfig(include_entities=helpers)
                    ),
                }
            ),
        )

    # --- Step 4: timings ---------------------------------------------- #
    async def async_step_timings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._options.update(user_input)
            return await self.async_step_profiles()
        return self.async_show_form(step_id="timings", data_schema=_timings_schema({}))

    # --- Step 5: profiles --------------------------------------------- #
    async def async_step_profiles(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            mode = user_input.get(CONF_PROFILE_MODE)
            if mode == PROFILE_MODE_ENTITY and not user_input.get(CONF_SOFT_ENTITY):
                errors[CONF_SOFT_ENTITY] = "required"
            else:
                # Split wiring vs runtime params.
                for key in (
                    CONF_PROFILE_MODE,
                    CONF_SOFT_ENTITY,
                    CONF_SOFT_TIME_START,
                    CONF_SOFT_TIME_END,
                ):
                    if key in user_input:
                        self._data[key] = user_input[key]
                for key in (
                    CONF_NORMAL_BRIGHTNESS,
                    CONF_SOFT_BRIGHTNESS,
                    CONF_ADAPTIVE_WINDOW,
                    CONF_ADAPTIVE_THRESHOLD,
                    CONF_ADAPTIVE_MULTIPLIER,
                    CONF_ADAPTIVE_MAX_FACTOR,
                ):
                    if key in user_input:
                        self._options[key] = user_input[key]
                return self.async_create_entry(
                    title=self._data[CONF_NAME],
                    data=self._data,
                    options=self._options,
                )
        return self.async_show_form(
            step_id="profiles",
            errors=errors,
            data_schema=_profiles_schema(self.hass, self._data, {}),
        )


class LightManagerOptionsFlow(OptionsFlow):
    """Reconfigure wiring + runtime params (mirrors steps 2-5, G-13)."""

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}
        self._options: dict[str, Any] = {}

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        self._data = dict(self.config_entry.data)
        self._options = dict(self.config_entry.options)
        return await self.async_step_sensors()

    async def async_step_sensors(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_MOTION_SENSORS):
                errors["base"] = "entity_not_found"
            else:
                self._data.update(user_input)
                return await self.async_step_actuators()
        area_id = self._data[CONF_AREA_ID]
        binary = _area_entities(self.hass, area_id, [Platform.BINARY_SENSOR])
        sensors = _area_entities(self.hass, area_id, [Platform.SENSOR])
        return self.async_show_form(
            step_id="sensors",
            errors=errors,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Required(CONF_MOTION_SENSORS): EntitySelector(
                            EntitySelectorConfig(
                                domain=Platform.BINARY_SENSOR,
                                multiple=True,
                                include_entities=binary,
                            )
                        ),
                        vol.Required(CONF_OCCUPANCY_SENSOR): EntitySelector(
                            EntitySelectorConfig(
                                domain=Platform.BINARY_SENSOR, include_entities=binary
                            )
                        ),
                        vol.Required(CONF_LUX_SENSOR): EntitySelector(
                            EntitySelectorConfig(
                                domain=Platform.SENSOR,
                                device_class="illuminance",
                                include_entities=sensors,
                            )
                        ),
                    }
                ),
                self._data,
            ),
        )

    async def async_step_actuators(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            if not user_input.get(CONF_BULBS) and not user_input.get(CONF_RELAY):
                errors["base"] = "no_actuator"
            else:
                # Clear optional keys not re-supplied, then apply.
                for key in (
                    CONF_BULBS,
                    CONF_RELAY,
                    CONF_SOFT_BULBS,
                    CONF_SOFT_RELAY,
                    CONF_MONITORED_SWITCH,
                    CONF_SUSPEND_ENTITY,
                ):
                    self._data.pop(key, None)
                self._data.update(user_input)
                return await self.async_step_timings()
        area_id = self._data[CONF_AREA_ID]
        lights = _area_entities(self.hass, area_id, [Platform.LIGHT])
        switches = _area_entities(self.hass, area_id, [Platform.SWITCH])
        switch_lights = lights + switches
        binary = _area_entities(self.hass, area_id, [Platform.BINARY_SENSOR])
        helpers = _area_entities(self.hass, area_id, ["input_boolean"]) + binary
        return self.async_show_form(
            step_id="actuators",
            errors=errors,
            data_schema=self.add_suggested_values_to_schema(
                vol.Schema(
                    {
                        vol.Optional(CONF_BULBS): EntitySelector(
                            EntitySelectorConfig(
                                domain=Platform.LIGHT,
                                multiple=True,
                                include_entities=lights,
                            )
                        ),
                        vol.Optional(CONF_RELAY): EntitySelector(
                            EntitySelectorConfig(domain=Platform.SWITCH, include_entities=switches)
                        ),
                        vol.Optional(CONF_SOFT_BULBS): EntitySelector(
                            EntitySelectorConfig(
                                domain=Platform.LIGHT,
                                multiple=True,
                                include_entities=lights,
                            )
                        ),
                        vol.Optional(CONF_SOFT_RELAY): EntitySelector(
                            EntitySelectorConfig(domain=Platform.SWITCH, include_entities=switches)
                        ),
                        vol.Optional(CONF_MONITORED_SWITCH): EntitySelector(
                            EntitySelectorConfig(include_entities=switch_lights)
                        ),
                        vol.Optional(CONF_SUSPEND_ENTITY): EntitySelector(
                            EntitySelectorConfig(include_entities=helpers)
                        ),
                    }
                ),
                self._data,
            ),
        )

    async def async_step_timings(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if user_input is not None:
            self._options.update(user_input)
            return await self.async_step_profiles()
        return self.async_show_form(step_id="timings", data_schema=_timings_schema(self._options))

    async def async_step_profiles(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            mode = user_input.get(CONF_PROFILE_MODE)
            if mode == PROFILE_MODE_ENTITY and not user_input.get(CONF_SOFT_ENTITY):
                errors[CONF_SOFT_ENTITY] = "required"
            else:
                for key in (
                    CONF_PROFILE_MODE,
                    CONF_SOFT_ENTITY,
                    CONF_SOFT_TIME_START,
                    CONF_SOFT_TIME_END,
                ):
                    self._data.pop(key, None)
                    if key in user_input:
                        self._data[key] = user_input[key]
                for key in (
                    CONF_NORMAL_BRIGHTNESS,
                    CONF_SOFT_BRIGHTNESS,
                    CONF_ADAPTIVE_WINDOW,
                    CONF_ADAPTIVE_THRESHOLD,
                    CONF_ADAPTIVE_MULTIPLIER,
                    CONF_ADAPTIVE_MAX_FACTOR,
                ):
                    if key in user_input:
                        self._options[key] = user_input[key]
                # Persist wiring changes to entry.data; options returned below.
                self.hass.config_entries.async_update_entry(self.config_entry, data=self._data)
                return self.async_create_entry(title="", data=self._options)
        merged = {**self._data, **self._options}
        return self.async_show_form(
            step_id="profiles",
            errors=errors,
            data_schema=_profiles_schema(self.hass, self._data, merged),
        )


def _timings_schema(current: dict[str, Any]) -> vol.Schema:
    keys = (
        CONF_LUX_THRESHOLD,
        CONF_OCCUPANCY_TIMEOUT,
        CONF_WARNING_DIM_PCT,
        CONF_WARNING_DIM_DURATION,
        CONF_FAILSAFE_TIMEOUT,
        CONF_NO_MOTION_TIMEOUT,
        CONF_TEMP_OVERRIDE_TIMEOUT,
        CONF_PERM_OVERRIDE_TIMEOUT,
        CONF_CLICK_TIME_WINDOW,
        CONF_LUX_HYSTERESIS_PCT,
        CONF_LUX_HYSTERESIS_TIME,
    )
    return vol.Schema(
        {
            vol.Required(key, default=current.get(key, DEFAULTS[key])): _number_selector(key)
            for key in keys
        }
    )


def _profiles_schema(
    hass: HomeAssistant, wiring: dict[str, Any], current: dict[str, Any]
) -> vol.Schema:
    area_id = wiring.get(CONF_AREA_ID)
    helpers: list[str] = []
    if area_id:
        helpers = _area_entities(hass, area_id, ["input_boolean", Platform.BINARY_SENSOR])
    schema: dict[Any, Any] = {
        vol.Required(
            CONF_PROFILE_MODE,
            default=current.get(CONF_PROFILE_MODE, PROFILE_MODE_TIME),
        ): SelectSelector(
            SelectSelectorConfig(
                options=[PROFILE_MODE_TIME, PROFILE_MODE_ENTITY],
                translation_key="profile_mode",
                mode=SelectSelectorMode.DROPDOWN,
            )
        ),
        vol.Required(
            CONF_NORMAL_BRIGHTNESS,
            default=current.get(CONF_NORMAL_BRIGHTNESS, DEFAULTS[CONF_NORMAL_BRIGHTNESS]),
        ): _number_selector(CONF_NORMAL_BRIGHTNESS),
        vol.Required(
            CONF_SOFT_BRIGHTNESS,
            default=current.get(CONF_SOFT_BRIGHTNESS, DEFAULTS[CONF_SOFT_BRIGHTNESS]),
        ): _number_selector(CONF_SOFT_BRIGHTNESS),
        vol.Optional(
            CONF_SOFT_TIME_START,
            default=current.get(CONF_SOFT_TIME_START, "22:00:00"),
        ): TimeSelector(),
        vol.Optional(
            CONF_SOFT_TIME_END,
            default=current.get(CONF_SOFT_TIME_END, "07:00:00"),
        ): TimeSelector(),
        vol.Optional(CONF_SOFT_ENTITY): EntitySelector(
            EntitySelectorConfig(include_entities=helpers) if helpers else EntitySelectorConfig()
        ),
        vol.Required(
            CONF_ADAPTIVE_WINDOW,
            default=current.get(CONF_ADAPTIVE_WINDOW, DEFAULTS[CONF_ADAPTIVE_WINDOW]),
        ): _number_selector(CONF_ADAPTIVE_WINDOW),
        vol.Required(
            CONF_ADAPTIVE_THRESHOLD,
            default=current.get(CONF_ADAPTIVE_THRESHOLD, DEFAULTS[CONF_ADAPTIVE_THRESHOLD]),
        ): _number_selector(CONF_ADAPTIVE_THRESHOLD),
        vol.Required(
            CONF_ADAPTIVE_MULTIPLIER,
            default=current.get(CONF_ADAPTIVE_MULTIPLIER, DEFAULTS[CONF_ADAPTIVE_MULTIPLIER]),
        ): _number_selector(CONF_ADAPTIVE_MULTIPLIER),
        vol.Required(
            CONF_ADAPTIVE_MAX_FACTOR,
            default=current.get(CONF_ADAPTIVE_MAX_FACTOR, DEFAULTS[CONF_ADAPTIVE_MAX_FACTOR]),
        ): _number_selector(CONF_ADAPTIVE_MAX_FACTOR),
    }
    return vol.Schema(schema)
