# Phase 0 Research: Area-Based Smart Lighting Automation

All Technical Context items were resolvable from the spec, the four clarifications (2026-06-13),
and the project constitution. No open `NEEDS CLARIFICATION` remain. Decisions below capture the
non-obvious choices.

---

## R1 — Component class & `iot_class`

**Decision**: Ship as a single HA custom integration with `iot_class: "calculated"`, fully
event-driven (`should_poll = False`, no `SCAN_INTERVAL`).

**Rationale**: The integration owns no remote/physical device and performs no I/O; it reacts to
HA state-change events from user-selected source entities and computes light state. "calculated"
is the HA classification for derived/helper integrations. This makes IQS polling/discovery/auth
rules vacuous or exempt (B-10, G-02..G-05, S-05, P-03) — recorded in `quality_scale.yaml`.

**Alternatives considered**:
- *Blueprint / YAML automation package* — rejected: cannot expose entities, a device, persistent
  storage, or a custom card; violates the spec's UI-only, embedded-feature requirements.
- *`local_push` iot_class* — rejected: implies an external push source; this is purely internal.

---

## R2 — State machine architecture

**Decision**: One `AreaEngine` instance per config entry (stored in `entry.runtime_data`, B-07),
owning a single explicit state enum (`idle, active, warning, temp_override, perm_override,
suspended`) and all timers. Platform entities (light/sensor/number/button) are thin observers that
read engine state and register update callbacks via a dispatcher signal.

**Rationale**: Centralizing logic satisfies B-11 (common-modules) and keeps platform files free of
behavior. A single source of truth prevents race conditions between the many competing timers
(occupancy, warning, failsafe, no-motion, lux-hysteresis, override). Using `runtime_data` over
`hass.data[DOMAIN]` dicts is the Bronze requirement.

**Alternatives considered**:
- *`DataUpdateCoordinator`* — the canonical helper, but coordinators model periodic polling of an
  external source. Our triggers are event/timer based, so a purpose-built event-driven engine with
  `async_dispatcher_send` for entity refresh is a better fit while remaining Platinum-idiomatic.
- *Per-entity logic* — rejected: would duplicate state and break B-11.

---

## R3 — Timers & latency

**Decision**: Use `homeassistant.helpers.event.async_call_later` / `async_track_point_in_time`
for all timeouts, storing cancel handles on the engine and cancelling before re-arming (mirrors the
constitution's AppDaemon anti-pattern guidance — never stack timers). Motion handling resets the
occupancy, failsafe, and no-motion handles atomically.

**Rationale**: These are the standard async HA scheduling primitives, fully event-loop-safe.
Sub-second activation (SC-001) is achieved by acting synchronously inside the motion state-change
listener — no debounce on the ON path. Lux hysteresis (FR-025) and the click window (FR-030) use
`async_call_later` to evaluate after their respective durations.

**Alternatives considered**:
- `timer` helper entities — rejected: would multiply entity count and externalize control state
  that must be coordinated internally.
- `asyncio.sleep` tasks — rejected: harder to cancel cleanly on unload (S-02) and to introspect.

---

## R4 — Physical-click detection (override)

**Decision**: Listen to `state_changed` events for the monitored entity and classify via the
event `context`: `context.user_id is None` → **Physical**; `user_id` **and** `parent_id` →
**Automation** (ignored); `user_id` without `parent_id` → **UI** (ignored). Only Physical events
feed the click counter. Accumulate within `click_time_window` (default 1.5 s) using a single
`async_call_later`; on window close apply 1=temp / 2=perm / ≥3=ignore (FR-028–FR-031).

**Rationale**: This is the documented, reliable mechanism (confirmed in Clarifications) for
distinguishing a wall-switch press from app/automation actuation in HA. No polling or device_id
needed (Article VIII compliant).

**Alternatives considered**:
- `event` platform / `zha_event` — rejected: only works for specific button hardware; the spec
  monitors a generic switch/light entity.
- Debounce by state alone — rejected: cannot tell physical from automated changes.

**Click toggle semantics** (Clarification): on override entry, the engine **re-commands all
managed actuators** (bulbs + relay per actuation rules) to the toggled state, guaranteeing a
consistent managed state regardless of which actuator the physical switch directly drives.

---

## R5 — Persistence strategy

**Decision**: Two stores, by lifetime:
- **Config Entry** (`data`/`options`): area configuration + the 13+ runtime `number` values.
  Number `async_set_native_value` writes through with `hass.config_entries.async_update_entry`
  (FR-052).
- **`helpers.storage.Store`** (versioned, per entry): volatile-but-must-survive-restart runtime
  state — current override mode, frozen light state, last-manual-action timestamp, adaptive
  activation timestamps (FR-053, §14).

**Rationale**: Config Entry is the idiomatic home for user-tunable settings and is restored
automatically; `Store` is the idiomatic home for engine state that is neither user configuration
nor reconstructable after a restart (e.g., "we were in permanent override"). Splitting avoids
churny config-entry writes on every state transition.

**Alternatives considered**:
- Everything in config entry — rejected: frequent state writes would thrash the entry and pollute
  reconfigure diffs.
- `RestoreEntity` only — rejected: insufficient for cross-entity engine state and the
  last-manual timestamp; `RestoreEntity` may still supplement individual entity native values.

---

## R6 — Adaptive timeout computation (Clarification)

**Decision**: No stored decay multiplier. Keep a list of idle→active activation timestamps; on each
occupancy-timeout evaluation, count those within the rolling `adaptive_window`, compute
`excess = max(0, count − adaptive_threshold)`, and
`factor = min(adaptive_max_factor, adaptive_multiplier ** excess)`. Effective timeout =
`base_timeout × factor`. As old timestamps age out of the window, `factor` naturally relaxes
toward 1.0 (FR-047–FR-050).

**Rationale**: Stateless recomputation (chosen in Clarifications) removes a whole class of
decay-bookkeeping bugs and makes the value a pure function of recent traffic, trivially testable.

---

## R7 — Brightness profiles & soft actuators

**Decision**: Profile resolved on demand: `time` mode compares `now()` to
`soft_time_start`/`soft_time_end` (midnight-crossing aware); `entity` mode reads the soft entity
state. When soft is active **and** soft actuators are configured, the engine targets the soft
actuator set; otherwise it targets primary actuators at soft brightness. On deactivation while soft
is active, the engine turns off **both** primary and soft actuator sets to avoid ghost-on states
when a profile switches mid-active (FR-018, FR-019, §4).

**Rationale**: Directly encodes spec §4/§12 and the edge case; computing the profile lazily avoids
a stored-vs-actual drift.

---

## R8 — Lux boundary (Clarification) & natural auto-off

**Decision**: Activation eligibility uses **inclusive** comparison `lux <= lux_threshold`
(FR-009/FR-024). Natural auto-off uses a separate, higher trip point:
`lux > lux_threshold × (1 + lux_hysteresis_pct/100)` sustained ≥ `lux_hysteresis_time` seconds,
gated to `state == active AND profile == normal AND not in override` (FR-025, §9b). The hysteresis
band prevents flicker around the activation threshold.

**Rationale**: Resolves the prior FR-024↔edge-case contradiction (inclusive, per Clarification) and
keeps the "turn off because it got bright" trip clearly separated from the "don't turn on" gate.

---

## R9 — Custom card delivery & auto-registration

**Decision**: Bundle `frontend/lightmanager-card.js`; in `async_setup_entry`, register it as a
Lovelace resource via the frontend helper (`hass.http.register_static_path` for the file +
`add_extra_js_url` / `async_register_built_in_panel`-style resource registration) so no manual
copy or resource entry is required (FR-058). Card is vanilla JS (no build step) implementing
Article XII requirements; localized via embedded EN/IT/FR/ES/DE dictionaries keyed off
`hass.locale.language`.

**Rationale**: Auto-registration is the explicit spec requirement and the best UX. Vanilla JS keeps
the HACS "plugin" surface dependency-free and within inline/size guidance, and avoids a Node build
in CI.

**Alternatives considered**:
- Separate HACS plugin repo — rejected: spec wants a single zero-friction install; two repos doubles
  user setup steps.
- LitElement build — rejected: adds a toolchain/dependency for modest gain at this card complexity.

---

## R10 — Quality tooling & CI

**Decision**: `pytest` + `pytest-homeassistant-custom-component` for engine/flow/entity tests
(≥95% gate, 100% goal); `mypy --strict`; `ruff`. CI workflows: `hacs.yaml` (HACS Action),
`hassfest.yaml`, `tests.yaml`, `lint.yaml`; GitHub Release cut after green (Article XVIII §18.5).

**Rationale**: Exactly the constitution's recommended Platinum CI matrix (§18.5 CI-04, §17.9).
