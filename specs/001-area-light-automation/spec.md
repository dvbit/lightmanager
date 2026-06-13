# Feature Specification: Area-Based Smart Lighting Automation

**Feature Branch**: `001-area-light-automation`

**Created**: 2026-06-13

**Status**: Draft

**Input**: User description: Smart Lighting Automation — Specification v3.7

---

## Clarifications

### Session 2026-06-13

- Q: When lux exactly equals the threshold, should the light be eligible to activate? → A: Inclusive — activate if `lux <= lux_threshold` (equality counts as "dark enough").
- Q: When a resident physically presses the monitored wall switch, what should the integration do to the managed actuators? → A: Re-command all managed actuators (bulbs + relay, per actuation rules) to the toggled state, then freeze in override — guaranteeing consistent state regardless of what the physical switch directly controls.
- Q: What minimum Home Assistant version should the integration target? → A: HA 2025.1+.
- Q: How should the adaptive timeout multiplier decay toward 1.0 on normal occupancy-timeout firings? → A: Recompute the factor from the live activation count in the rolling `adaptive_window` each time (no separate decay state).
- Q: When multiple deactivation paths are eligible at once, what precedence applies? → A: **Failsafe > immediate-off paths > warning-dim.** Failsafe forces OFF instantly, preempting any in-progress warning dim. Lux natural auto-off, occupancy timeout, and no-motion fallback all funnel through the warning-dim sequence.
- Q: Should failsafe also turn off the relay, even though normal OFF keeps the relay on for smart-bulb power? → A: **Yes** — failsafe is a hard safety cutoff that turns everything off including the relay, overriding the keep-relay-on rule (FR-011) for the failsafe path only.
- Q: How is "current brightness" defined for the warning dim? → A: The actuators' actual brightness at the moment the warning starts (i.e., the active profile's brightness — soft or normal), not a fixed reference.
- Q: How do the two override states map to the card's mode indicator? → A: 1:1 mapping — idle→Idle, active→Automatic, warning→Warning, `temp_override`→Manual, `perm_override`→Override, suspended→Suspended.
- Q: Is `temp_override` subject to the failsafe timer? → A: Yes; only `perm_override` is failsafe-immune (FR-036). `temp_override` is forced off by failsafe like the automatic states.
- Q: How should a source entity becoming unavailable/unknown at runtime be handled? → A: Treat motion as "no motion", occupancy as "not occupied", lux as `0`; mark affected exposed entities `unavailable`; log once on loss and once on recovery; raise a repair issue if a referenced entity is permanently removed. Never crash or force a spurious activation.
- Q: What should the card do when the HA UI language is outside the five supported locales? → A: Fall back to English.
- Q: Are removal/cleanup requirements in scope? → A: Yes — on removal/unload the integration MUST cancel all timers, remove all listeners/services, and deregister the frontend card resource.
- Q: Are card accessibility requirements in scope? → A: Yes — interactive card elements MUST be keyboard-focusable/operable and carry accessible labels.
- Q: What is the deterministic order of operations when a motion event arrives? → A: (1) record `last_motion`; (2) reset failsafe timer (always, every state); (3) if `suspended` or in override, stop—no light control; (4) reset occupancy + no-motion timers; (5) if `warning`, cancel warning + restore pre-dim brightness → `active`; (6) if `idle` and `lux ≤ threshold`, activate. (FR-009a)
- Q: How does the no-motion fallback behave in the `warning` and `suspended` states? → A: It applies only in `active`; inert in `warning` (sequence already running); disabled/cancelled in `suspended` and all override states. (FR-046a)
- Q: How is the card status-icon "visual feedback" quantified? → A: Three states per icon — active (full-opacity accent), inactive (dimmed/`--disabled-text-color`), unavailable/unknown (distinct muted style + accessible "unavailable" label). (FR-059a)
- Q: What are SC-001's measurement conditions? → A: From HA event-bus receipt of the qualifying motion event to the integration dispatching the actuator service call, excluding downstream device/network transition latency. (SC-001)
- Q: How is SC-006 made objectively verifiable? → A: Measured from the card's first `set hass()` (first data available) to first meaningful paint of mode + status icons on a typical desktop browser, excluding resource-download/network time. (SC-006)

---

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Automatic Light Control (Priority: P1)

A homeowner installs the integration for a room. When someone enters the room and the room
is dark enough, the lights turn on automatically. When the room has been empty long enough,
the lights give a visual warning (dim) and then turn off. If the room brightens naturally
(daylight), the lights also turn off without user intervention.

**Why this priority**: This is the core value proposition — hands-free, energy-aware lighting
with no manual intervention required. Everything else builds on this loop.

**Independent Test**: Install the integration for a single area with one motion sensor, one lux
sensor, and one light. Verify the light turns on when motion is detected in a dark room and off
after the occupancy timeout with a warning dim step. Verify the light does not turn on in a
bright room.

**Acceptance Scenarios**:

1. **Given** a dark room (lux < threshold) and the area is idle, **When** motion is detected,
   **Then** the light activates at the configured brightness immediately.
2. **Given** the light is on and occupancy clears, **When** the occupancy timeout elapses,
   **Then** the light dims to the warning level for the warning duration, then turns off.
3. **Given** the light is in the warning-dim phase, **When** motion is detected,
   **Then** the warning is cancelled and the light restores to full brightness.
4. **Given** the light is on and the room becomes bright (lux ≥ threshold with hysteresis),
   **When** the hysteresis period elapses with no override or soft profile active,
   **Then** the light turns off automatically.
5. **Given** a bright room (lux > threshold), **When** motion is detected,
   **Then** the light does NOT activate.
6. **Given** mixed actuators (bulbs + relay), **When** the light turns off,
   **Then** bulbs are switched off but the relay remains on to preserve smart-bulb power.

---

### User Story 2 - Manual Override via Physical Switch (Priority: P2)

A homeowner physically presses a wall switch linked to a monitored entity. The integration
distinguishes physical presses from app or automation actions and enters an override state
that freezes automatic control. One press toggles and holds (temporary), two presses hold
indefinitely (permanent). The override exits automatically after a timeout or on another
matching press sequence.

**Why this priority**: Manual override is essential for usability — residents must be able to
take control without fighting the automation. This also prevents the failsafe from interfering
with intentional permanent-override states.

**Independent Test**: Configure a monitored switch. Physically press it once and verify the
light toggles and freezes in temporary override. Press again to exit and verify the automation
resumes (re-evaluates motion + lux). Then press twice rapidly and verify permanent override.

**Acceptance Scenarios**:

1. **Given** the area is in any state, **When** the monitored switch is pressed once physically,
   **Then** the light toggles and the area enters temporary override mode.
2. **Given** temporary override is active, **When** `temp_override_timeout` elapses (if non-zero),
   **Then** override exits and the automation re-evaluates conditions.
3. **Given** temporary override is active, **When** the switch is pressed once physically again,
   **Then** override exits and the automation re-evaluates conditions.
4. **Given** the area is in any state, **When** the monitored switch is pressed twice within the
   click window, **Then** the light toggles and the area enters permanent override mode.
5. **Given** permanent override is active, **When** the failsafe timer fires,
   **Then** the override is NOT exited (permanent override is immune to failsafe).
6. **Given** a switch state change triggered by an automation or UI interaction,
   **When** the event is received, **Then** it is ignored for override purposes.
7. **Given** three or more clicks within the window, **When** the window closes,
   **Then** no override action is taken.

---

### User Story 3 - Brightness Profiles: Normal and Soft (Priority: P3)

A homeowner configures two lighting profiles: a bright "normal" profile for daytime activity
and a dim "soft" profile for evening/night use. The integration switches profiles automatically
based on a configured time window or the state of a helper entity. When soft mode is active
and alternate soft-profile lights are configured, those lights are used instead of the primary
lights.

**Why this priority**: Profile-based lighting is a key comfort feature — different times of day
call for different ambiance without manual dimming.

**Independent Test**: Configure normal brightness at 80% and soft brightness at 20% with a
time-based range covering the current time. Verify the light activates at 20% brightness.
Switch profile mode to entity-based, toggle the entity, and verify the brightness changes.

**Acceptance Scenarios**:

1. **Given** profile mode is "time" and the current time is within `soft_time_start`–`soft_time_end`,
   **When** the light activates, **Then** it uses soft brightness and soft-profile actuators
   (if configured).
2. **Given** profile mode is "entity" and the soft entity is ON,
   **When** the light activates, **Then** it uses soft brightness and soft-profile actuators.
3. **Given** soft mode is active with soft actuators configured and the light is on,
   **When** the profile deactivates (time window ends or entity turns off),
   **Then** both primary and soft bulbs are turned off, then the primary actuators are
   re-activated at normal brightness.
4. **Given** soft mode is active with no soft actuators configured,
   **When** the light is on, **Then** the primary actuators are used at soft brightness.

---

### User Story 4 - Failsafe & No-Motion Fallback (Priority: P4)

A homeowner's occupancy sensor gets stuck in the "occupied" state. The no-motion fallback
ensures the lights still turn off after a long period of no actual motion. Separately, the
failsafe guarantees lights turn off after an absolute maximum period of no motion, even if
a permanent override is not in effect.

**Why this priority**: Failsafe and fallback protect against sensor failures that would leave
lights on indefinitely, wasting energy and potentially causing safety issues.

**Independent Test**: With the occupancy sensor held ON and no motion events, verify the
no-motion fallback timer fires (warning dim → off). Verify the failsafe fires after its
configured timeout regardless of occupancy sensor state. Verify both timers reset on motion.

**Acceptance Scenarios**:

1. **Given** the light is active, occupancy is ON, and no motion has been detected for
   `no_motion_timeout` (when non-zero), **When** the timeout elapses,
   **Then** the warning dim sequence fires and the light turns off.
2. **Given** the failsafe timer is running, **When** motion is detected,
   **Then** the failsafe timer resets (even during override states).
3. **Given** no motion for `failsafe_timeout`, **When** the timer fires and the area is NOT in
   permanent override, **Then** the light and relay both turn off unconditionally.
4. **Given** permanent override is active and `failsafe_timeout` elapses,
   **When** the timer fires, **Then** the permanent override state is preserved (not exited).
5. **Given** `no_motion_timeout` is set to 0,
   **When** occupancy is held ON with no motion, **Then** the no-motion fallback is disabled.

---

### User Story 5 - Suspend Mode (Priority: P5)

A homeowner runs an external scene automation (e.g., movie mode) and needs to freeze the
lighting automation entirely without turning off the lights. Activating a configured suspend
entity pauses all timers and ignores all sensor events until the entity is deactivated.

**Why this priority**: Suspend mode enables coexistence with other automation layers without
conflicts or unwanted interruptions.

**Independent Test**: Activate the suspend entity while the light is on. Trigger motion events
and occupancy changes. Verify no state changes occur. Deactivate the suspend entity and verify
the automation resumes by re-evaluating current conditions.

**Acceptance Scenarios**:

1. **Given** the suspend entity turns ON, **When** any motion or occupancy event fires,
   **Then** the event is ignored and all timers are cancelled.
2. **Given** suspend is active and the light is on, **When** the suspend entity turns OFF,
   **Then** the automation re-evaluates current motion and lux conditions and acts accordingly.
3. **Given** no suspend entity is configured, **When** the automation runs,
   **Then** suspend mode is simply unavailable (no error).

---

### User Story 6 - Adaptive Timeout (Priority: P6)

In a high-traffic room (kitchen, hallway), the automation repeatedly cycles on and off in quick
succession. The adaptive timeout feature detects this pattern and automatically extends the
occupancy timeout to reduce cycling, decaying back to normal when traffic normalizes.

**Why this priority**: Reduces annoyance in high-traffic areas where the default timeout causes
rapid on/off cycling.

**Independent Test**: Trigger activations faster than `adaptive_threshold` within the
`adaptive_window` and verify the effective occupancy timeout increases. Wait for normal occupancy
timeouts to fire and verify the timeout decays back toward the configured value.

**Acceptance Scenarios**:

1. **Given** activations exceed `adaptive_threshold` within `adaptive_window`,
   **When** the next occupancy timeout is evaluated,
   **Then** the effective timeout is multiplied by `adaptive_multiplier^excess`, capped at
   `adaptive_max_factor × base_timeout`.
2. **Given** traffic normalizes so older activations age out of `adaptive_window`,
   **When** the multiplier is next recomputed, **Then** it decays toward 1.0 in proportion to
   the reduced activation count in the window.

---

### User Story 7 - Custom Lovelace Card (Priority: P7)

A homeowner wants a single card on their dashboard showing the full state of a managed area:
current mode, active timers, sensor status, and access to all runtime parameters. The card
is available in five languages and requires no manual file installation.

**Why this priority**: Without a dedicated card, monitoring and adjusting the integration
requires navigating multiple entity views. The card is the primary user interface.

**Independent Test**: Add the card to a Lovelace dashboard. Verify the area name, mode
indicator, timer bar, and sensor icons display correctly. Open the settings popup and adjust
a parameter. Verify the change persists after a browser refresh.

**Acceptance Scenarios**:

1. **Given** the card is added to a dashboard, **When** the page loads,
   **Then** the area name, current mode (Idle/Automatic/Warning/Manual/Override/Suspended),
   and sensor status icons (motion, occupancy, lux) are visible without additional setup.
2. **Given** a timer is active (warning dim, occupancy countdown),
   **When** the card renders, **Then** a progress bar with a type icon is displayed.
3. **Given** an icon on the card is clicked, **When** the click registers,
   **Then** a more-info popup for the underlying source entity opens.
4. **Given** the settings popup is opened, **When** any runtime parameter is changed,
   **Then** the value is persisted and survives a page/browser refresh.
5. **Given** the HA UI language is set to EN, IT, FR, ES, or DE,
   **When** the card renders, **Then** all labels and descriptions appear in that language.
6. **Given** HA is restarted, **When** the card is loaded,
   **Then** it is available without any manual resource registration step.

---

### Edge Cases

- Motion sensor reports flapping (rapid on/off): occupancy timer resets correctly each time
  without state thrashing.
- Lux sensor reports a value exactly equal to the threshold: treated as below threshold
  (lights eligible to activate).
- Both bulbs and relay configured; relay-only turn-off must leave relay ON.
- Profile switches while light is active and soft actuators are configured: both primary and
  soft bulbs must be addressed to avoid ghost-on states.
- Profile switches while in the warning-dim sub-state: the dim percentage continues to apply to
  the actuator set of the profile that was active when the warning started; a mid-warning profile
  change does not restart or reset the warning timer.
- `click_time_window` expires with exactly 3 clicks: no action taken (3+ = ignored).
- `perm_override_timeout` set to 0: permanent override never exits automatically.
- `temp_override_timeout` set to 0: temporary override never exits automatically.
- Suspend entity unavailable at HA startup: treated as OFF (automation runs normally).
- Area configured with relay only (no bulbs): relay follows full on/off logic.
- `no_motion_timeout` set to 0: no-motion fallback disabled entirely.

---

## Requirements *(mandatory)*

### Functional Requirements

**Area & Sensor Model**

- **FR-001**: The system MUST support one or more motion sensors per area, combining them with
  OR logic (any motion = motion detected).
- **FR-002**: The system MUST support exactly one occupancy sensor per area.
- **FR-003**: The system MUST support exactly one lux sensor per area.
- **FR-004**: The system MUST require at least one actuator (bulb or relay) to be configured
  per area.
- **FR-005**: The system MUST support zero or more primary smart bulbs per area.
- **FR-006**: The system MUST support zero or one relay actuator per area.
- **FR-007**: The system MUST support zero or more soft-profile bulbs per area (alternate
  actuators for soft mode).
- **FR-008**: The system MUST support zero or one soft-profile relay per area.

**Core Light Control**

- **FR-009**: The system MUST activate lights when motion is detected AND lux is at or below the
  configured threshold (`lux <= lux_threshold`).
- **FR-010**: The system MUST deactivate lights after the occupancy timeout elapses with no
  occupancy detected, preceded by a configurable warning-dim step.
- **FR-011**: When deactivating with both bulbs and relay configured, the system MUST turn off
  bulbs but keep the relay ON.
- **FR-012**: When deactivating with bulbs only, the system MUST turn all bulbs OFF.
- **FR-013**: When deactivating with relay only, the system MUST turn the relay OFF.

**Brightness & Profiles**

- **FR-014**: The system MUST support two brightness profiles: normal (1–255) and soft (1–255),
  both independently configurable.
- **FR-015**: The system MUST support time-based profile selection (soft active between
  `soft_time_start` and `soft_time_end`).
- **FR-016**: The system MUST support entity-based profile selection (soft active when a
  configured entity is ON).
- **FR-017**: Profile mode MUST be selectable per area as either "time" or "entity".
- **FR-018**: When soft mode is active and soft actuators are configured, the system MUST use
  the soft actuators instead of primary actuators.
- **FR-019**: When deactivating during an active soft profile, the system MUST turn off both
  primary and soft actuators.

**Warning Dim**

- **FR-020**: Before deactivation, the system MUST dim the active lights to
  `warning_dim_pct` percent of the actuators' **actual brightness at the moment the warning
  starts** (i.e., the currently active profile's brightness — soft or normal — not a fixed
  reference value).
- **FR-021**: After `warning_dim_duration` seconds in the warning state with no motion or
  occupancy, the system MUST complete deactivation.
- **FR-022**: If motion or occupancy is detected during the warning dim, the system MUST cancel
  the warning and restore the previous brightness.
- **FR-023**: Default warning dim: 30% brightness, 10-second duration.

**Lux Hysteresis & Natural Auto-Off**

- **FR-024**: The system MUST NOT activate lights when lux is strictly above `lux_threshold`
  (`lux > lux_threshold`); a lux value exactly equal to the threshold is eligible to activate.
- **FR-025**: The system MUST deactivate an active light when lux exceeds
  `lux_threshold × (1 + lux_hysteresis_pct / 100)` for at least `lux_hysteresis_time`
  consecutive seconds, provided the area is in normal profile and not in any override state.
- **FR-026**: Default lux hysteresis: 10% above threshold, 5-second window.

**Manual Override (Click Detection)**

- **FR-027**: The system MUST monitor a configurable switch or light entity for state changes.
- **FR-028**: The system MUST classify each state-change event as Physical, Automation, or UI
  based on the event context: no user ID = Physical; user ID + parent ID = Automation;
  user ID without parent ID = UI.
- **FR-029**: Only Physical interactions MUST count toward click detection.
- **FR-030**: The system MUST accumulate clicks within `click_time_window` (default 1.5s).
- **FR-031**: After the window expires: 1 click MUST enter temporary override; 2 clicks MUST
  enter permanent override; 3 or more clicks MUST be ignored.
- **FR-032**: The system MUST expose sensors for: `click_count`, `interaction_type`,
  `acting_user`, and `click_time_window`.

**Override Behavior**

- **FR-033**: Temporary override MUST toggle the current managed light state — re-commanding all
  managed actuators (bulbs + relay, per the actuation rules) to the opposite of their current
  managed state — and then freeze it, regardless of which actuator the physical switch directly
  controls.
- **FR-034**: Temporary override MUST exit on: another single physical click, OR
  `temp_override_timeout` elapsing (if non-zero).
- **FR-035**: Permanent override MUST toggle the current managed light state — re-commanding all
  managed actuators to the opposite of their current managed state, as in FR-033 — and freeze it
  indefinitely until a double click or `perm_override_timeout` elapses (default 3600s).
- **FR-036**: Permanent override MUST be immune to the failsafe timer. Temporary override is
  NOT immune — `temp_override` is forced off by failsafe like the automatic states.
- **FR-037**: Both override states MUST ignore occupancy and motion events for light control.
- **FR-038**: On exiting any override (or suspend), the system MUST re-evaluate current motion and
  lux conditions and act accordingly — activating if the ON conditions hold, **and turning the
  lights OFF if they no longer hold**. Re-evaluation is not ON-only.

**Motion Event Processing**

- **FR-009a**: On every motion event the system MUST process steps in this deterministic order:
  (1) record the `last_motion` timestamp; (2) reset the failsafe timer unconditionally in every
  state, including override and suspended (FR-039); (3) if the area is `suspended` or in any
  override state, stop here — perform no light control (FR-037/FR-042); (4) otherwise reset the
  occupancy and no-motion timers; (5) if in `warning`, cancel the warning timer and restore the
  pre-dim brightness, returning to `active` (FR-022); (6) if `idle` and `lux ≤ lux_threshold`,
  activate (FR-009).

**Failsafe**

- **FR-039**: The system MUST maintain a failsafe timer that resets on every motion detection,
  including during override states.
- **FR-040**: When the failsafe timer expires and the area is NOT in permanent override,
  the system MUST force all lights AND the relay OFF unconditionally. This is a hard safety
  cutoff that **overrides the keep-relay-on rule (FR-011) for the failsafe path only** — smart
  bulbs lose relay power until the next activation.
- **FR-040a**: When more than one deactivation path is eligible simultaneously, the system MUST
  apply this precedence: **(1) Failsafe** forces OFF immediately, preempting any in-progress
  warning dim; **(2) immediate-off paths** and **(3) the warning-dim sequence** otherwise apply.
  The occupancy timeout, no-motion fallback, and lux natural auto-off all deactivate via the
  warning-dim sequence (FR-020–FR-022); only failsafe bypasses it.

**Suspend**

- **FR-041**: The system MUST optionally accept a `suspend_entity` (binary sensor or input
  boolean).
- **FR-042**: While the suspend entity is ON, the system MUST cancel all active timers and
  ignore all sensor events.
- **FR-043**: When the suspend entity turns OFF, the system MUST re-evaluate current conditions.

**No-Motion Fallback**

- **FR-044**: When the area is active and occupancy is ON but no motion has been detected for
  `no_motion_timeout`, the system MUST trigger the warning-dim sequence and deactivate.
- **FR-045**: `no_motion_timeout` of 0 MUST disable the no-motion fallback entirely.
- **FR-046**: The no-motion fallback MUST be ignored during override states.
- **FR-046a**: The no-motion fallback MUST apply only in the `active` state. In `warning` it is
  inert (the warning-dim sequence is already in progress and MUST NOT be restarted by it). In
  `suspended` and all override states its timer MUST be cancelled/ignored along with the other
  timers (FR-042/FR-046).

**Adaptive Timeout**

- **FR-047**: The system MUST count idle→active transitions within a rolling `adaptive_window`.
- **FR-048**: When the transition count exceeds `adaptive_threshold`, the effective occupancy
  timeout MUST be multiplied by `adaptive_multiplier ^ (count − threshold)`.
- **FR-049**: The effective timeout MUST be capped at `adaptive_max_factor × base_timeout`.
- **FR-050**: The adaptive multiplier MUST be recomputed from the live activation count within
  the rolling `adaptive_window` whenever it is evaluated (no separate decay state is stored);
  as older activations age out of the window, the effective multiplier naturally decays toward
  1.0.

**Entities & Persistence**

- **FR-051**: Each managed area MUST expose: 1 light entity (main controller), 14+ sensor
  entities (state, timers, profile, click detection, lux, adaptive), 13+ number entities
  (all runtime-adjustable parameters), and 1 button entity (set lux threshold from sensor).
- **FR-052**: Number entity changes MUST be persisted so they survive HA restarts.
- **FR-053**: Override state MUST survive HA restarts.

**Configuration**

- **FR-054**: The integration MUST be configured entirely through the HA UI (config flow);
  no YAML configuration is required or supported.
- **FR-055**: Config flow MUST have 5 steps: area selection, sensors, actuators, timings,
  profiles.
- **FR-056**: An options flow MUST allow reconfiguration after initial setup.
- **FR-057**: Entity selectors in the config flow MUST be filtered to the selected HA area.

**Custom Lovelace Card**

- **FR-058**: The custom card MUST be automatically registered as a frontend resource;
  no manual file copy or resource registration is required.
- **FR-059**: The card MUST display: area name, current mode indicator, motion/occupancy/lux
  status icons, and a timer progress bar when a timer is active. The mode indicator MUST map
  engine state 1:1 as: `idle`→Idle, `active`→Automatic, `warning`→Warning,
  `temp_override`→Manual, `perm_override`→Override, `suspended`→Suspended.
- **FR-059a**: Each motion/occupancy/lux status icon MUST render three visually distinct states:
  **active** (source ON, or `lux ≤ lux_threshold`) — full-opacity accent color (theme
  `--primary-color` / state color); **inactive** (source OFF, or `lux > lux_threshold`) — dimmed
  (theme `--disabled-text-color`, reduced opacity); **unavailable/unknown** — a distinct muted
  style with an accessible label indicating "unavailable" (FR-064/FR-067).
- **FR-060**: Clicking a sensor icon MUST open the more-info popup for the underlying entity.
- **FR-061**: A settings popup MUST expose all runtime-adjustable parameters and the
  "set lux threshold from sensor" button.
- **FR-062**: The card MUST support configurable icons for the normal (`icon_main`) and soft
  (`icon_soft`) profile states.
- **FR-063**: The card MUST be fully localized in English, Italian, French, Spanish, and German,
  selected by the HA UI language. When the UI language is outside these five, the card MUST fall
  back to English.

**Runtime Resilience & Lifecycle**

- **FR-064**: When a referenced source entity (motion / occupancy / lux / actuator / monitored
  switch / suspend) is `unavailable` or `unknown` at runtime, the system MUST treat motion as
  "no motion", occupancy as "not occupied", and lux as `0`, and MUST NOT crash or force a
  spurious activation.
- **FR-065**: The system MUST mark the affected exposed entities `unavailable` when a source they
  depend on is unavailable, log once on loss and once on recovery, and raise a repair issue when a
  referenced entity has been permanently removed.
- **FR-066**: On integration removal or unload, the system MUST cancel all active timers, remove
  all event listeners and registered services, and deregister the frontend card resource.
- **FR-067**: Interactive elements of the custom card MUST be keyboard-focusable and operable and
  MUST expose accessible labels for assistive technologies.
- **FR-068**: All user-facing strings MUST be localized in the same five languages (EN/IT/FR/ES/DE),
  consistently across the config/options flow, entity names, and exception/error messages — not
  only the card (FR-063).

---

### Key Entities

- **Area Configuration**: The set of sensors, actuators, thresholds, and timing parameters
  associated with a single physical room or zone. One config entry per area.
- **Light State Machine**: The operational state of an area. States: `idle`, `active`,
  `warning`, `temp_override`, `perm_override`, `suspended`.
- **Brightness Profile**: The active lighting preset for an area. Values: `normal`, `soft`.
  Determines which actuators and brightness level are used.
- **Click Detection Record**: A transient record of physical switch interactions: accumulated
  click count within the active time window, interaction classification, and acting user.
- **Adaptive State**: The rolling activation count and computed effective timeout multiplier
  for an area, used to suppress rapid on/off cycling.

---

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Lights activate within 1 second of a qualifying motion event in a dark room under
  normal operating conditions. **Measured from HA event-bus receipt of the qualifying motion
  state-change event to the integration dispatching the actuator service call; downstream
  device/network transition latency is excluded (outside the integration's control).**
- **SC-002**: Lights deactivate (after warning dim) within 2 seconds of the occupancy timeout
  expiring, with no false negatives under normal sensor conditions.
- **SC-003**: Physical switch clicks are correctly classified (Physical vs. Automation/UI) in
  100% of cases based on the event context data provided by HA.
- **SC-004**: Override state (temporary and permanent) survives an HA restart with no loss of
  state in 100% of tested cases.
- **SC-005**: Runtime parameter changes made through number entities persist across HA restarts
  in 100% of tested cases.
- **SC-006**: The Lovelace card loads and displays correct state within 2 seconds of page load
  without any manual resource installation step. **Measured from the card's first `set hass()`
  (first data available) to first meaningful paint of the mode indicator and status icons on a
  typical desktop browser; resource-download/network time is excluded.**
- **SC-007**: The integration can be fully installed, configured, and operational for a new area
  in under 5 minutes using only the HA UI.
- **SC-008**: All five supported languages (EN, IT, FR, ES, DE) display correctly in the card
  and config flow UI with no untranslated strings.
- **SC-009**: The lux-based natural auto-off does not trigger during soft profile or any
  override state (0 false triggers in those conditions).
- **SC-010**: In a high-traffic scenario that exceeds `adaptive_threshold` activations within
  `adaptive_window`, adaptive timeout reduces the number of off→on cycles by at least 30% compared
  to the same scenario run with adaptive disabled (fixed-timeout baseline).

---

## Assumptions

- Minimum supported Home Assistant version is **2025.1**; the integration may rely on config
  entries, options flow, selector features, and frontend resource-registration APIs available
  in that release or later.
- The `context.user_id` and `context.parent_id` fields in HA state-change events are
  sufficient and reliable for classifying physical vs. automated interactions.
- "At least one actuator required" is enforced at config-flow validation time; the integration
  does not need to handle zero-actuator configurations at runtime.
- Lux, motion, and occupancy sensors are assumed to be functioning entities already registered
  in HA. Runtime unavailability is handled per FR-064/FR-065 (treat as inactive — no motion, not
  occupied, lux = 0 — mark dependent entities unavailable, log once, raise a repair issue on
  permanent removal).
- The `no_motion_timeout` default of 1800s (30 min) is appropriate for typical residential use;
  users can adjust via the number entity.
- Mobile support for the Lovelace card is out of scope for v1 beyond what the HA standard card
  container provides.
- The integration ships as a custom component (HACS-installable), not a core HA integration.
- All entity IDs follow HA naming conventions and are generated deterministically from the
  area name to avoid collisions.
