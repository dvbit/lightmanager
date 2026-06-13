"""The per-area state machine engine for Light Manager.

One :class:`AreaEngine` instance lives in ``entry.runtime_data`` (B-07) and
owns *all* behavioural logic and timers for a single area (research R2/R3).
Platform entities are thin observers that read engine state and refresh on the
``SIGNAL_ENGINE_UPDATED`` dispatcher signal.

The engine implements:
  * automatic on/off with lux gating + warning dim (US1, FR-009..026, FR-009a)
  * physical-click override detection (US2, FR-027..038, research R4)
  * normal/soft brightness profiles + soft actuators (US3, FR-014..019, R7)
  * failsafe + no-motion fallback with deactivation precedence (US4, FR-039..046a)
  * suspend mode (US5, FR-041..043)
  * stateless adaptive timeout (US6, FR-047..050, R6)
  * runtime resilience: unavailable sources, log-once, repair issues (FR-064/065)
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import timedelta
import logging
from typing import TYPE_CHECKING, Any

from homeassistant.components.light import ATTR_BRIGHTNESS, DOMAIN as LIGHT_DOMAIN
from homeassistant.const import (
    ATTR_ENTITY_ID,
    SERVICE_TURN_OFF,
    SERVICE_TURN_ON,
    STATE_ON,
    STATE_UNAVAILABLE,
    STATE_UNKNOWN,
)
from homeassistant.core import CALLBACK_TYPE, Event, EventStateChangedData, HomeAssistant, callback
from homeassistant.helpers import entity_registry as er, issue_registry as ir
from homeassistant.helpers.dispatcher import async_dispatcher_send
from homeassistant.helpers.event import async_call_later, async_track_state_change_event
from homeassistant.util import dt as dt_util

from .const import (
    CONF_ADAPTIVE_MAX_FACTOR,
    CONF_ADAPTIVE_MULTIPLIER,
    CONF_ADAPTIVE_THRESHOLD,
    CONF_ADAPTIVE_WINDOW,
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
    OVERRIDE_STATES,
    PROFILE_MODE_ENTITY,
    SIGNAL_ENGINE_UPDATED,
    BrightnessProfile,
    EngineState,
    InteractionType,
)
from .store import EngineData, EngineStore

if TYPE_CHECKING:
    from homeassistant.config_entries import ConfigEntry

_LOGGER = logging.getLogger(f"custom_components.{DOMAIN}")

# Treat these source states as "no signal" (FR-064).
_DEAD_STATES = (STATE_UNAVAILABLE, STATE_UNKNOWN)


class AreaEngine:
    """Owns the state machine, timers and actuation for one configured area."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.entry_id = entry.entry_id
        self._store = EngineStore(hass, entry.entry_id)
        self._data = EngineData()

        # Managed light bookkeeping (the engine's own notion of on/off + level).
        self._is_on = False
        self._current_brightness = 0

        # Timer cancel handles (research R3 — never stack timers).
        self._timers: dict[str, CALLBACK_TYPE] = {}

        # Click detection (research R4).
        self._click_count = 0
        self._interaction_type: InteractionType | None = None
        self._acting_user: str | None = None

        # Source availability tracking (FR-064/065).
        self._unavailable_sources: set[str] = set()

        self._listeners: list[CALLBACK_TYPE] = []
        self._started = False
        # Timestamps not part of the persisted snapshot (e.g. last_motion).
        self._timers_meta: dict[str, Any] = {}

    # ----------------------------------------------------------------- #
    # Config accessors
    # ----------------------------------------------------------------- #
    @property
    def area_name(self) -> str:
        return str(self.entry.data.get(CONF_NAME, "Light Manager"))

    def _conf(self, key: str) -> Any:
        """Wiring value from entry.data."""
        return self.entry.data.get(key)

    def param(self, key: str) -> float:
        """Runtime parameter from entry.options, falling back to defaults."""
        return float(self.entry.options.get(key, DEFAULTS[key]))

    @property
    def _motion_sensors(self) -> list[str]:
        return list(self._conf(CONF_MOTION_SENSORS) or [])

    @property
    def _bulbs(self) -> list[str]:
        return list(self._conf(CONF_BULBS) or [])

    @property
    def _soft_bulbs(self) -> list[str]:
        return list(self._conf(CONF_SOFT_BULBS) or [])

    @property
    def _all_source_entities(self) -> list[str]:
        """Every referenced source entity (for availability + repair checks)."""
        singles = [
            self._conf(CONF_OCCUPANCY_SENSOR),
            self._conf(CONF_LUX_SENSOR),
            self._conf(CONF_RELAY),
            self._conf(CONF_SOFT_RELAY),
            self._conf(CONF_MONITORED_SWITCH),
            self._conf(CONF_SUSPEND_ENTITY),
            self._conf(CONF_SOFT_ENTITY),
        ]
        return [e for e in [*self._motion_sensors, *self._bulbs, *self._soft_bulbs, *singles] if e]

    @property
    def _required_sensors(self) -> list[str]:
        """Sensors whose loss makes the area's entities unavailable (S-03)."""
        return [
            e
            for e in [
                *self._motion_sensors,
                self._conf(CONF_OCCUPANCY_SENSOR),
                self._conf(CONF_LUX_SENSOR),
            ]
            if e
        ]

    # ----------------------------------------------------------------- #
    # Public state read API (consumed by entities)
    # ----------------------------------------------------------------- #
    @property
    def state(self) -> EngineState:
        return self._data.state

    @property
    def is_on(self) -> bool:
        return self._is_on

    @property
    def brightness(self) -> int:
        return self._current_brightness

    @property
    def available(self) -> bool:
        """False when any required sensor is unavailable (S-03)."""
        return not any(e in self._unavailable_sources for e in self._required_sensors)

    @property
    def click_count(self) -> int:
        return self._click_count

    @property
    def interaction_type(self) -> InteractionType | None:
        return self._interaction_type

    @property
    def acting_user(self) -> str | None:
        return self._acting_user

    @property
    def last_motion(self) -> Any:
        return self._timers_meta.get("last_motion")

    @property
    def last_manual(self) -> Any:
        return self._data.last_manual_time

    @property
    def current_profile(self) -> BrightnessProfile:
        """Resolve the active profile on demand (research R7)."""
        if self._is_soft_active():
            return BrightnessProfile.SOFT
        return BrightnessProfile.NORMAL

    @property
    def lux_current(self) -> float:
        return self._lux_value()

    @property
    def lux_effective_threshold(self) -> float:
        """The hysteresis trip used for natural auto-off (FR-025)."""
        threshold = self.param(CONF_LUX_THRESHOLD)
        return threshold * (1 + self.param(CONF_LUX_HYSTERESIS_PCT) / 100)

    @property
    def adaptive_count(self) -> int:
        return self._count_recent_activations()

    @property
    def adaptive_factor(self) -> float:
        return self._adaptive_factor()

    @property
    def effective_timeout(self) -> float:
        return self.param(CONF_OCCUPANCY_TIMEOUT) * self._adaptive_factor()

    # ----------------------------------------------------------------- #
    # Lifecycle (T011 / FR-066 / S-02)
    # ----------------------------------------------------------------- #
    async def async_start(self) -> None:
        """Load persisted state, register listeners, evaluate initial conditions."""
        self._timers_meta = {}
        self._data = await self._store.async_load()
        # If we restored an automatic state, re-derive on/off from conditions;
        # override/suspend states are restored verbatim (FR-053).
        if self._data.state in (EngineState.IDLE, EngineState.ACTIVE, EngineState.WARNING):
            self._data.state = EngineState.IDLE
            self._is_on = False
        elif self._data.state in OVERRIDE_STATES:
            self._is_on = self._data.frozen_on
        # Track every referenced source for state changes.
        watched = list(dict.fromkeys(self._all_source_entities))
        if watched:
            self._listeners.append(
                async_track_state_change_event(self.hass, watched, self._handle_source_event)
            )
        self._refresh_unavailable_sources()
        self._started = True
        if self._data.state == EngineState.SUSPENDED and not self._suspend_on():
            # Suspend source cleared while we were down — resume.
            await self._exit_to_reevaluation()
        elif self._data.state not in OVERRIDE_STATES:
            await self._arm_failsafe()
            await self._reevaluate()
        self._notify()

    async def async_unload(self) -> None:
        """Cancel timers and remove listeners on unload (FR-066 / S-02)."""
        self._cancel_all_timers()
        for unsub in self._listeners:
            unsub()
        self._listeners.clear()
        await self._persist()

    async def async_remove(self) -> None:
        """Remove persisted state on integration removal (FR-066)."""
        await self._store.async_remove()

    async def async_options_updated(self) -> None:
        """Re-evaluate after the options flow / a number entity changed a value."""
        if self._data.state not in (*OVERRIDE_STATES, EngineState.SUSPENDED):
            await self._reevaluate()
        self._notify()

    # ----------------------------------------------------------------- #
    # Source-event dispatch
    # ----------------------------------------------------------------- #
    async def _handle_source_event(self, event: Event[EventStateChangedData]) -> None:
        entity_id = event.data["entity_id"]
        self._track_availability(entity_id, event.data["new_state"])

        if entity_id in self._motion_sensors:
            await self._on_motion_event(event)
        elif entity_id == self._conf(CONF_OCCUPANCY_SENSOR):
            await self._on_occupancy_event()
        elif entity_id == self._conf(CONF_LUX_SENSOR):
            await self._on_lux_event()
        elif entity_id == self._conf(CONF_MONITORED_SWITCH):
            self._on_monitored_switch_event(event)
        elif entity_id == self._conf(CONF_SUSPEND_ENTITY):
            await self._on_suspend_event()
        elif entity_id == self._conf(CONF_SOFT_ENTITY):
            await self._on_soft_entity_event()
        self._notify()

    # ----------------------------------------------------------------- #
    # Motion handling — deterministic order of operations (FR-009a)
    # ----------------------------------------------------------------- #
    async def _on_motion_event(self, event: Event[EventStateChangedData]) -> None:
        new = event.data["new_state"]
        # Only a transition to motion-detected drives the sequence.
        if new is None or new.state != STATE_ON:
            # Motion cleared — occupancy timeout governs deactivation, nothing now.
            return
        # (1) record last_motion.
        self._timers_meta["last_motion"] = dt_util.utcnow()
        # (2) reset failsafe timer unconditionally, in every state (FR-039).
        await self._arm_failsafe()
        # (3) suspended or override -> stop, no light control (FR-037/042).
        if self._data.state in (*OVERRIDE_STATES, EngineState.SUSPENDED):
            return
        # (4) reset occupancy + no-motion timers.
        self._cancel_timer("occupancy")
        self._cancel_timer("no_motion")
        # (5) if warning -> cancel warning, restore brightness, go active (FR-022).
        if self._data.state == EngineState.WARNING:
            self._cancel_timer("warning")
            await self._restore_from_warning()
            return
        # (6) if idle and lux <= threshold -> activate (FR-009).
        if self._data.state == EngineState.IDLE and self._lux_ok_to_activate():
            await self._activate()
        elif self._data.state == EngineState.ACTIVE:
            # Already active: refresh occupancy + no-motion guard timers.
            self._arm_no_motion()

    async def _on_occupancy_event(self) -> None:
        """Occupancy clearing starts the occupancy-timeout countdown (FR-010)."""
        if self._data.state != EngineState.ACTIVE:
            return
        if self._occupancy_on():
            self._cancel_timer("occupancy")
        else:
            self._arm_occupancy()

    async def _on_lux_event(self) -> None:
        """Natural auto-off when the room brightens past the hysteresis trip."""
        if self._data.state != EngineState.ACTIVE:
            return
        # Gated to normal profile + no override (FR-025 / SC-009).
        if self.current_profile != BrightnessProfile.NORMAL:
            self._cancel_timer("lux_hysteresis")
            return
        if self._lux_value() > self.lux_effective_threshold:
            if "lux_hysteresis" not in self._timers:
                self._arm_lux_hysteresis()
        else:
            self._cancel_timer("lux_hysteresis")

    async def _on_suspend_event(self) -> None:
        """Enter/exit suspend (FR-042/043)."""
        if self._suspend_on():
            if self._data.state != EngineState.SUSPENDED:
                self._cancel_all_timers()
                self._data.state = EngineState.SUSPENDED
                await self._persist()
        elif self._data.state == EngineState.SUSPENDED:
            await self._exit_to_reevaluation()

    async def _on_soft_entity_event(self) -> None:
        """A soft-profile entity flip may require swapping the active actuators."""
        if self._is_on and self._data.state in (EngineState.ACTIVE, EngineState.WARNING):
            await self._apply_profile_change()

    # ----------------------------------------------------------------- #
    # Click / override detection (US2, research R4, FR-027..038)
    # ----------------------------------------------------------------- #
    @callback
    def _on_monitored_switch_event(self, event: Event[EventStateChangedData]) -> None:
        old = event.data["old_state"]
        new = event.data["new_state"]
        if new is None or new.state in _DEAD_STATES:
            return
        if old is not None and old.state == new.state:
            return  # attribute-only change, not a toggle
        # Classify via event context (FR-028).
        ctx = event.context
        if ctx.user_id is None:
            interaction = InteractionType.PHYSICAL
        elif ctx.parent_id is not None:
            interaction = InteractionType.AUTOMATION
        else:
            interaction = InteractionType.UI
        self._interaction_type = interaction
        self._acting_user = "physical" if ctx.user_id is None else ctx.user_id
        if interaction is not InteractionType.PHYSICAL:
            return  # only physical presses count (FR-029)
        # Accumulate within the click window (FR-030).
        self._click_count += 1
        self._cancel_timer("click_window")
        self._timers["click_window"] = async_call_later(
            self.hass,
            self.param(CONF_CLICK_TIME_WINDOW),
            self._resolve_click_window,
        )
        self._notify()

    @callback
    def _resolve_click_window(self, _now: Any) -> None:
        """On window close: 1=temp, 2=perm, 3+=ignored (FR-031)."""
        self._timers.pop("click_window", None)
        count = self._click_count
        self._click_count = 0
        self.hass.async_create_task(self._apply_click_result(count))

    async def _apply_click_result(self, count: int) -> None:
        if count == 1:
            await self._enter_override(EngineState.TEMP_OVERRIDE)
        elif count == 2:
            await self._enter_override(EngineState.PERM_OVERRIDE)
        # count >= 3 -> ignored (FR-031).
        self._notify()

    async def _enter_override(self, target: EngineState) -> None:
        """Toggle all managed actuators and freeze (FR-033/035)."""
        # If already in an override, a matching press exits it (FR-034/035).
        if self._data.state == EngineState.TEMP_OVERRIDE and target == EngineState.TEMP_OVERRIDE:
            await self._exit_to_reevaluation()
            return
        if self._data.state == EngineState.PERM_OVERRIDE and target == EngineState.PERM_OVERRIDE:
            await self._exit_to_reevaluation()
            return
        self._cancel_timer("occupancy")
        self._cancel_timer("warning")
        self._cancel_timer("no_motion")
        self._cancel_timer("lux_hysteresis")
        # Re-command ALL managed actuators to the toggled state (FR-033).
        new_on = not self._is_on
        if new_on:
            await self._activate(record_activation=False, set_state=False)
        else:
            await self._turn_off_managed()
        self._data.frozen_on = self._is_on
        self._data.state = target
        self._data.last_manual_time = dt_util.utcnow()
        # Arm the override timeout (FR-034/035), 0 = never.
        timeout_key = (
            CONF_TEMP_OVERRIDE_TIMEOUT
            if target == EngineState.TEMP_OVERRIDE
            else CONF_PERM_OVERRIDE_TIMEOUT
        )
        timeout = self.param(timeout_key)
        if timeout > 0:
            self._timers["override"] = async_call_later(
                self.hass, timeout, self._on_override_timeout
            )
        await self._persist()

    @callback
    def _on_override_timeout(self, _now: Any) -> None:
        self._timers.pop("override", None)
        self.hass.async_create_task(self._exit_to_reevaluation())

    # ----------------------------------------------------------------- #
    # Re-evaluation (FR-038/043) — used on override/suspend exit
    # ----------------------------------------------------------------- #
    async def _exit_to_reevaluation(self) -> None:
        self._cancel_timer("override")
        self._data.state = EngineState.IDLE
        await self._arm_failsafe()
        await self._reevaluate()
        await self._persist()

    async def _reevaluate(self) -> None:
        """Re-derive light state from current conditions (FR-038, not ON-only)."""
        if self._data.state in (*OVERRIDE_STATES, EngineState.SUSPENDED):
            return
        should_be_on = self._motion_detected() and self._lux_ok_to_activate()
        if should_be_on and not self._is_on:
            await self._activate()
        elif not should_be_on and self._is_on:
            await self._turn_off_managed()
            self._data.state = EngineState.IDLE
        elif self._is_on:
            self._data.state = EngineState.ACTIVE
            if not self._occupancy_on():
                self._arm_occupancy()
            self._arm_no_motion()
        else:
            self._data.state = EngineState.IDLE

    # ----------------------------------------------------------------- #
    # Activation / deactivation + warning dim (US1)
    # ----------------------------------------------------------------- #
    async def _activate(self, *, record_activation: bool = True, set_state: bool = True) -> None:
        """Turn the area on at the active profile brightness (FR-009)."""
        profile = self.current_profile
        brightness = self._profile_brightness(profile)
        await self._command_on(profile, brightness)
        self._current_brightness = brightness
        self._is_on = True
        self._data.active_profile_at_on = profile
        if set_state:
            self._data.state = EngineState.ACTIVE
        if record_activation:
            self._record_activation()
        # Arm guard timers only for normal activation — not when toggling into a
        # frozen override (set_state=False), where all timers stay cancelled.
        if set_state:
            self._arm_no_motion()
            if not self._occupancy_on():
                self._arm_occupancy()

    def _arm_occupancy(self) -> None:
        """Arm the (adaptive) occupancy timeout -> warning dim (FR-010/048)."""
        self._cancel_timer("occupancy")
        timeout = self.effective_timeout
        self._timers["occupancy"] = async_call_later(self.hass, timeout, self._on_occupancy_timeout)

    @callback
    def _on_occupancy_timeout(self, _now: Any) -> None:
        self._timers.pop("occupancy", None)
        self.hass.async_create_task(self._begin_warning())

    def _arm_no_motion(self) -> None:
        """No-motion fallback — only in active (FR-044/045/046a)."""
        self._cancel_timer("no_motion")
        timeout = self.param(CONF_NO_MOTION_TIMEOUT)
        if timeout <= 0:  # 0 disables (FR-045)
            return
        self._timers["no_motion"] = async_call_later(self.hass, timeout, self._on_no_motion_timeout)

    @callback
    def _on_no_motion_timeout(self, _now: Any) -> None:
        self._timers.pop("no_motion", None)
        # Only meaningful while active + occupancy still ON (FR-044/046a).
        if self._data.state == EngineState.ACTIVE and self._occupancy_on():
            self.hass.async_create_task(self._begin_warning())

    def _arm_lux_hysteresis(self) -> None:
        self._cancel_timer("lux_hysteresis")
        self._timers["lux_hysteresis"] = async_call_later(
            self.hass, self.param(CONF_LUX_HYSTERESIS_TIME), self._on_lux_hysteresis
        )

    @callback
    def _on_lux_hysteresis(self, _now: Any) -> None:
        self._timers.pop("lux_hysteresis", None)
        if (
            self._data.state == EngineState.ACTIVE
            and self.current_profile == BrightnessProfile.NORMAL
            and self._lux_value() > self.lux_effective_threshold
        ):
            self.hass.async_create_task(self._begin_warning())

    async def _begin_warning(self) -> None:
        """Dim to the warning level then deactivate (FR-020/021/023, FR-040a)."""
        if self._data.state != EngineState.ACTIVE or not self._is_on:
            return
        self._cancel_timer("occupancy")
        self._cancel_timer("no_motion")
        self._cancel_timer("lux_hysteresis")
        self._data.pre_dim_brightness = self._current_brightness
        dim_pct = self.param(CONF_WARNING_DIM_PCT) / 100
        dim_level = max(1, int(self._current_brightness * dim_pct))
        self._data.state = EngineState.WARNING
        await self._command_on(self.current_profile, dim_level, dim_only=True)
        self._current_brightness = dim_level
        duration = self.param(CONF_WARNING_DIM_DURATION)
        self._timers["warning"] = async_call_later(self.hass, duration, self._on_warning_complete)
        await self._persist()
        self._notify()

    @callback
    def _on_warning_complete(self, _now: Any) -> None:
        self._timers.pop("warning", None)
        self.hass.async_create_task(self._complete_deactivation())

    async def _complete_deactivation(self) -> None:
        if self._data.state != EngineState.WARNING:
            return
        await self._turn_off_managed()
        self._data.state = EngineState.IDLE
        self._data.pre_dim_brightness = None
        await self._persist()
        self._notify()

    async def _restore_from_warning(self) -> None:
        """Cancel warning, restore pre-dim brightness, go active (FR-022)."""
        restore = self._data.pre_dim_brightness or self._profile_brightness(self.current_profile)
        await self._command_on(self.current_profile, restore)
        self._current_brightness = restore
        self._data.pre_dim_brightness = None
        self._data.state = EngineState.ACTIVE
        self._arm_no_motion()
        if not self._occupancy_on():
            self._arm_occupancy()
        await self._persist()

    # ----------------------------------------------------------------- #
    # Failsafe (US4, FR-039/040/040a/036)
    # ----------------------------------------------------------------- #
    async def _arm_failsafe(self) -> None:
        self._cancel_timer("failsafe")
        timeout = self.param(CONF_FAILSAFE_TIMEOUT)
        if timeout <= 0:
            return
        self._timers["failsafe"] = async_call_later(self.hass, timeout, self._on_failsafe)

    @callback
    def _on_failsafe(self, _now: Any) -> None:
        self._timers.pop("failsafe", None)
        self.hass.async_create_task(self._fire_failsafe())

    async def _fire_failsafe(self) -> None:
        """Hard cutoff: force everything off incl. relay, unless perm override."""
        if self._data.state == EngineState.PERM_OVERRIDE:
            return  # perm override is immune (FR-036)
        # Preempt any in-progress warning dim (FR-040a precedence).
        self._cancel_all_timers()
        await self._turn_off_all(include_relay=True)  # overrides FR-011 (FR-040)
        self._data.state = EngineState.IDLE
        self._data.pre_dim_brightness = None
        await self._persist()
        self._notify()

    # ----------------------------------------------------------------- #
    # Profiles (US3, FR-014..019, research R7)
    # ----------------------------------------------------------------- #
    def _is_soft_active(self) -> bool:
        if self._conf(CONF_PROFILE_MODE) == PROFILE_MODE_ENTITY:
            soft_entity = self._conf(CONF_SOFT_ENTITY)
            if not soft_entity:
                return False
            state = self.hass.states.get(soft_entity)
            return state is not None and state.state == STATE_ON
        # time mode (midnight-crossing aware).
        start = self._parse_time(self._conf(CONF_SOFT_TIME_START))
        end = self._parse_time(self._conf(CONF_SOFT_TIME_END))
        if start is None or end is None:
            return False
        now = dt_util.now().time()
        if start <= end:
            return start <= now < end
        return now >= start or now < end  # crosses midnight

    @staticmethod
    def _parse_time(value: Any) -> Any:
        if not value:
            return None
        try:
            return dt_util.parse_time(str(value))
        except (ValueError, TypeError):
            return None

    def _profile_brightness(self, profile: BrightnessProfile) -> int:
        if profile == BrightnessProfile.SOFT:
            return int(self.param(CONF_SOFT_BRIGHTNESS))
        return int(self.param(CONF_NORMAL_BRIGHTNESS))

    def _target_actuators(self, profile: BrightnessProfile) -> tuple[list[str], str | None]:
        """Return (bulbs, relay) for the active profile (FR-018)."""
        if profile == BrightnessProfile.SOFT and self._soft_bulbs:
            return self._soft_bulbs, self._conf(CONF_SOFT_RELAY) or self._conf(CONF_RELAY)
        if profile == BrightnessProfile.SOFT and self._conf(CONF_SOFT_RELAY):
            return self._bulbs, self._conf(CONF_SOFT_RELAY)
        return self._bulbs, self._conf(CONF_RELAY)

    async def _apply_profile_change(self) -> None:
        """Profile flipped while active: avoid ghost-on (FR-019, edge case).

        While in ``warning`` the dim continues on the warning-start profile and
        the timer is NOT restarted (spec edge case / clarification).
        """
        if self._data.state == EngineState.WARNING:
            return  # do not disturb an in-progress warning sequence
        # Turn off BOTH primary and soft actuator sets, then re-activate primary.
        await self._turn_off_all(include_relay=False)
        await self._activate(record_activation=False)
        await self._persist()

    # ----------------------------------------------------------------- #
    # Actuation primitives (FR-011/012/013/040)
    # ----------------------------------------------------------------- #
    async def _command_on(
        self, profile: BrightnessProfile, brightness: int, *, dim_only: bool = False
    ) -> None:
        bulbs, relay = self._target_actuators(profile)
        if relay:
            await self._call(SERVICE_TURN_ON, [relay])
        if bulbs:
            await self.hass.services.async_call(
                LIGHT_DOMAIN,
                SERVICE_TURN_ON,
                {ATTR_ENTITY_ID: bulbs, ATTR_BRIGHTNESS: brightness},
                blocking=False,
            )

    async def _turn_off_managed(self) -> None:
        """Normal deactivation honouring keep-relay-on (FR-011/012/013)."""
        bulbs, relay = self._target_actuators(self._data.active_profile_at_on)
        if bulbs:
            await self._call(SERVICE_TURN_OFF, bulbs)
        if relay and not bulbs:
            # relay-only area -> relay follows on/off (FR-013).
            await self._call(SERVICE_TURN_OFF, [relay])
        # both configured -> relay stays ON (FR-011): no relay-off call.
        self._is_on = False
        self._current_brightness = 0

    async def _turn_off_all(self, *, include_relay: bool) -> None:
        """Turn off primary AND soft actuators (FR-019 / failsafe FR-040)."""
        bulbs = [*self._bulbs, *self._soft_bulbs]
        if bulbs:
            await self._call(SERVICE_TURN_OFF, bulbs)
        if include_relay:
            relays = [r for r in (self._conf(CONF_RELAY), self._conf(CONF_SOFT_RELAY)) if r]
            if relays:
                await self._call(SERVICE_TURN_OFF, relays)
        self._is_on = False
        self._current_brightness = 0

    async def _call(self, service: str, entity_ids: Iterable[str]) -> None:
        """Dispatch a turn_on/off to the right domain per entity (FR-064 safe)."""
        ids = [e for e in entity_ids if e]
        if not ids:
            return
        for entity_id in ids:
            domain = entity_id.split(".", 1)[0]
            await self.hass.services.async_call(
                domain,
                service,
                {ATTR_ENTITY_ID: entity_id},
                blocking=False,
            )

    # ----------------------------------------------------------------- #
    # Controller light entity hooks (treated as automatic commands)
    # ----------------------------------------------------------------- #
    async def async_controller_turn_on(self, brightness: int | None = None) -> None:
        if self._data.state in (*OVERRIDE_STATES, EngineState.SUSPENDED):
            return
        profile = self.current_profile
        level = brightness if brightness is not None else self._profile_brightness(profile)
        await self._command_on(profile, level)
        self._current_brightness = level
        self._is_on = True
        self._data.active_profile_at_on = profile
        self._data.state = EngineState.ACTIVE
        self._arm_no_motion()
        if not self._occupancy_on():
            self._arm_occupancy()
        await self._persist()
        self._notify()

    async def async_controller_turn_off(self) -> None:
        if self._data.state in (*OVERRIDE_STATES, EngineState.SUSPENDED):
            return
        self._cancel_timer("occupancy")
        self._cancel_timer("warning")
        self._cancel_timer("no_motion")
        await self._turn_off_managed()
        self._data.state = EngineState.IDLE
        await self._persist()
        self._notify()

    # ----------------------------------------------------------------- #
    # Adaptive timeout (US6, research R6, FR-047..050)
    # ----------------------------------------------------------------- #
    def _record_activation(self) -> None:
        now = dt_util.utcnow()
        self._data.activation_times.append(now)
        self._prune_activations(now)

    def _prune_activations(self, now: Any) -> None:
        window = self.param(CONF_ADAPTIVE_WINDOW)
        cutoff = now - timedelta(seconds=window)
        self._data.activation_times = [t for t in self._data.activation_times if t >= cutoff]

    def _count_recent_activations(self) -> int:
        self._prune_activations(dt_util.utcnow())
        return len(self._data.activation_times)

    def _adaptive_factor(self) -> float:
        """Stateless recompute from the live window (FR-050)."""
        count = self._count_recent_activations()
        threshold = self.param(CONF_ADAPTIVE_THRESHOLD)
        excess = max(0, count - int(threshold))
        if excess == 0:
            return 1.0
        factor = self.param(CONF_ADAPTIVE_MULTIPLIER) ** excess
        return min(self.param(CONF_ADAPTIVE_MAX_FACTOR), factor)

    # ----------------------------------------------------------------- #
    # set_lux_threshold logic (T052 / service + button, contracts/service.md)
    # ----------------------------------------------------------------- #
    async def async_set_lux_threshold_from_sensor(self) -> None:
        """Set lux_threshold to the current lux reading; persist + re-evaluate."""
        from homeassistant.exceptions import ServiceValidationError

        lux_entity = self._conf(CONF_LUX_SENSOR)
        state = self.hass.states.get(lux_entity) if lux_entity else None
        if state is None or state.state in _DEAD_STATES:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="lux_source_unavailable",
            )
        try:
            value = float(state.state)
        except (ValueError, TypeError) as err:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="lux_source_unavailable",
            ) from err
        await self.async_update_param(CONF_LUX_THRESHOLD, value)

    async def async_update_param(self, key: str, value: float) -> None:
        """Persist a runtime parameter through the config entry (FR-052)."""
        new_options = {**self.entry.options, key: value}
        self.hass.config_entries.async_update_entry(self.entry, options=new_options)
        await self.async_options_updated()

    # ----------------------------------------------------------------- #
    # Source value helpers (FR-064 — unavailable treated as inactive)
    # ----------------------------------------------------------------- #
    def _motion_detected(self) -> bool:
        for entity_id in self._motion_sensors:
            state = self.hass.states.get(entity_id)
            if state is not None and state.state == STATE_ON:
                return True
        return False

    def _occupancy_on(self) -> bool:
        entity_id = self._conf(CONF_OCCUPANCY_SENSOR)
        state = self.hass.states.get(entity_id) if entity_id else None
        return state is not None and state.state == STATE_ON

    def _lux_value(self) -> float:
        entity_id = self._conf(CONF_LUX_SENSOR)
        state = self.hass.states.get(entity_id) if entity_id else None
        if state is None or state.state in _DEAD_STATES:
            return 0.0
        try:
            return float(state.state)
        except (ValueError, TypeError):
            return 0.0

    def _suspend_on(self) -> bool:
        entity_id = self._conf(CONF_SUSPEND_ENTITY)
        if not entity_id:
            return False
        state = self.hass.states.get(entity_id)
        return state is not None and state.state == STATE_ON

    def _lux_ok_to_activate(self) -> bool:
        """Inclusive boundary (FR-009/024): lux <= threshold."""
        return self._lux_value() <= self.param(CONF_LUX_THRESHOLD)

    # ----------------------------------------------------------------- #
    # Availability + resilience (FR-064/065, S-03/S-04, G-14)
    # ----------------------------------------------------------------- #
    def _refresh_unavailable_sources(self) -> None:
        for entity_id in self._all_source_entities:
            self._track_availability(entity_id, self.hass.states.get(entity_id))

    def _track_availability(self, entity_id: str, new_state: Any) -> None:
        dead = new_state is None or new_state.state in _DEAD_STATES
        was_dead = entity_id in self._unavailable_sources
        if dead and not was_dead:
            self._unavailable_sources.add(entity_id)
            _LOGGER.warning(
                "Light Manager '%s': source %s became unavailable; treating as inactive",
                self.area_name,
                entity_id,
            )
        elif not dead and was_dead:
            self._unavailable_sources.discard(entity_id)
            _LOGGER.info("Light Manager '%s': source %s recovered", self.area_name, entity_id)

    def check_for_removed_sources(self) -> None:
        """Raise a repair issue for any referenced entity removed from HA (G-14)."""
        registry = er.async_get(self.hass)
        for entity_id in self._all_source_entities:
            if registry.async_get(entity_id) is None and self.hass.states.get(entity_id) is None:
                ir.async_create_issue(
                    self.hass,
                    DOMAIN,
                    f"missing_source_{self.entry_id}_{entity_id}",
                    is_fixable=False,
                    severity=ir.IssueSeverity.WARNING,
                    translation_key="missing_source",
                    translation_placeholders={
                        "entity_id": entity_id,
                        "area": self.area_name,
                    },
                )

    # ----------------------------------------------------------------- #
    # Timer + signalling helpers
    # ----------------------------------------------------------------- #
    def _cancel_timer(self, name: str) -> None:
        cancel = self._timers.pop(name, None)
        if cancel is not None:
            cancel()

    def _cancel_all_timers(self) -> None:
        for cancel in self._timers.values():
            cancel()
        self._timers.clear()

    async def _persist(self) -> None:
        await self._store.async_save(self._data)

    @callback
    def _notify(self) -> None:
        async_dispatcher_send(self.hass, SIGNAL_ENGINE_UPDATED.format(entry_id=self.entry_id))

    # ----------------------------------------------------------------- #
    # Card support — source entity ids + live values (FR-059/060)
    # ----------------------------------------------------------------- #
    def card_attributes(self) -> dict[str, Any]:
        """Source wiring + live signal states for the custom card to render."""
        return {
            "area_name": self.area_name,
            "motion_entities": self._motion_sensors,
            "occupancy_entity": self._conf(CONF_OCCUPANCY_SENSOR),
            "lux_entity": self._conf(CONF_LUX_SENSOR),
            "monitored_switch": self._conf(CONF_MONITORED_SWITCH),
            "suspend_entity": self._conf(CONF_SUSPEND_ENTITY),
            "motion": self._motion_detected(),
            "occupancy": self._occupancy_on(),
            "lux": round(self._lux_value(), 1),
            "profile": self.current_profile.value,
            "is_on": self._is_on,
            "brightness": self._current_brightness,
            "timer_active": bool(self._timers.keys() & {"occupancy", "warning", "no_motion"}),
        }

    # ----------------------------------------------------------------- #
    # Diagnostics snapshot (G-06)
    # ----------------------------------------------------------------- #
    def as_diagnostics(self) -> dict[str, Any]:
        return {
            "state": self._data.state.value,
            "is_on": self._is_on,
            "brightness": self._current_brightness,
            "profile": self.current_profile.value,
            "active_timers": sorted(self._timers.keys()),
            "click_count": self._click_count,
            "interaction_type": (self._interaction_type.value if self._interaction_type else None),
            "adaptive_count": self.adaptive_count,
            "adaptive_factor": self.adaptive_factor,
            "effective_timeout": self.effective_timeout,
            "unavailable_sources": sorted(self._unavailable_sources),
            "available": self.available,
        }
