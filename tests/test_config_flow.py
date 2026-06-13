"""Config + options flow tests (T018, B-13, contracts/config-flow.md)."""

from __future__ import annotations

from homeassistant.config_entries import SOURCE_USER
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.lightmanager.const import (
    CONF_AREA_ID,
    CONF_BULBS,
    CONF_LUX_SENSOR,
    CONF_MOTION_SENSORS,
    CONF_NORMAL_BRIGHTNESS,
    CONF_OCCUPANCY_SENSOR,
    CONF_PROFILE_MODE,
    CONF_RELAY,
    CONF_SOFT_BRIGHTNESS,
    DOMAIN,
    PROFILE_MODE_ENTITY,
    PROFILE_MODE_TIME,
)

from .conftest import BULB, LUX, MOTION, OCCUPANCY, RELAY, _seed_sources, build_entry


async def _run_to_actuators(hass: HomeAssistant, area="living_room"):
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_AREA_ID: area, "name": "Living Room"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_MOTION_SENSORS: [MOTION],
            CONF_OCCUPANCY_SENSOR: OCCUPANCY,
            CONF_LUX_SENSOR: LUX,
        },
    )
    return result


async def test_happy_path(hass: HomeAssistant) -> None:
    """All 5 steps create an entry (FR-055)."""
    _seed_sources(hass)
    result = await _run_to_actuators(hass)
    assert result["step_id"] == "actuators"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_BULBS: [BULB], CONF_RELAY: RELAY}
    )
    assert result["step_id"] == "timings"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {}
    )
    assert result["step_id"] == "profiles"
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_PROFILE_MODE: PROFILE_MODE_TIME,
            CONF_NORMAL_BRIGHTNESS: 255,
            CONF_SOFT_BRIGHTNESS: 64,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_AREA_ID] == "living_room"


async def test_no_actuator_error(hass: HomeAssistant) -> None:
    """At least one actuator required (FR-004)."""
    _seed_sources(hass)
    result = await _run_to_actuators(hass)
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    assert result["errors"] == {"base": "no_actuator"}


async def test_missing_motion_error(hass: HomeAssistant) -> None:
    """Empty motion sensors -> entity_not_found (FR-001)."""
    _seed_sources(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_AREA_ID: "living_room"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {CONF_MOTION_SENSORS: [], CONF_OCCUPANCY_SENSOR: OCCUPANCY, CONF_LUX_SENSOR: LUX},
    )
    assert result["errors"] == {"base": "entity_not_found"}


async def test_soft_entity_required(hass: HomeAssistant) -> None:
    """soft_entity required when profile_mode == entity (FR-016)."""
    _seed_sources(hass)
    result = await _run_to_actuators(hass)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_BULBS: [BULB]}
    )
    result = await hass.config_entries.flow.async_configure(result["flow_id"], {})
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_PROFILE_MODE: PROFILE_MODE_ENTITY,
            CONF_NORMAL_BRIGHTNESS: 255,
            CONF_SOFT_BRIGHTNESS: 64,
        },
    )
    assert result["errors"] == {"soft_entity": "required"}


async def test_duplicate_area_aborts(hass: HomeAssistant) -> None:
    """Duplicate area unique_id aborts (B-04)."""
    _seed_sources(hass)
    build_entry().add_to_hass(hass)
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_USER}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_AREA_ID: "living_room"}
    )
    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"


async def test_options_flow_roundtrip(hass: HomeAssistant, setup_engine) -> None:
    """Options flow re-runs steps 2-5 and updates the entry (G-13)."""
    _engine, entry = setup_engine
    result = await hass.config_entries.options.async_init(entry.entry_id)
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {CONF_MOTION_SENSORS: [MOTION], CONF_OCCUPANCY_SENSOR: OCCUPANCY, CONF_LUX_SENSOR: LUX},
    )
    result = await hass.config_entries.options.async_configure(
        result["flow_id"], {CONF_BULBS: [BULB], CONF_RELAY: RELAY}
    )
    result = await hass.config_entries.options.async_configure(result["flow_id"], {})
    result = await hass.config_entries.options.async_configure(
        result["flow_id"],
        {
            CONF_PROFILE_MODE: PROFILE_MODE_TIME,
            CONF_NORMAL_BRIGHTNESS: 200,
            CONF_SOFT_BRIGHTNESS: 50,
        },
    )
    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert entry.options[CONF_NORMAL_BRIGHTNESS] == 200
