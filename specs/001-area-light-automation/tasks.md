---
description: "Task list for Area-Based Smart Lighting Automation"
---

# Tasks: Area-Based Smart Lighting Automation

**Input**: Design documents from `/specs/001-area-light-automation/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/

**Tests**: INCLUDED — the plan defines a `tests/` suite and the constitution mandates
≥95% coverage (Article XVII B-13/S-08, Platinum goal 100%). Test tasks are first-class here.

**Organization**: Tasks are grouped by user story (P1–P7) so each story can be implemented and
tested independently. All paths are relative to the repository root.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: User story the task serves (US1…US7); omitted for Setup/Foundational/Polish

## Path Conventions

- Integration package: `custom_components/lightmanager/`
- Tests: `tests/`
- HACS/repo root: `manifest`-adjacent files, `.github/workflows/`, `brand/`, READMEs

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Repository scaffolding, packaging, and CI required by HACS + IQS Platinum.

- [x] T001 Create the integration package skeleton: `custom_components/lightmanager/` with empty
  `__init__.py`, `const.py`, `entity.py`, `coordinator.py`, `config_flow.py`, `light.py`,
  `sensor.py`, `number.py`, `button.py`, `diagnostics.py`, plus `translations/` and `frontend/`
  subfolders, and the `tests/` and `brand/` directories per plan.md "Project Structure".
- [x] T002 Author `custom_components/lightmanager/manifest.json` with `domain: lightmanager`,
  `name`, `version`, `codeowners`, `requirements: []`, `config_flow: true`,
  `iot_class: calculated`, `integration_type: hub`, `documentation`/`issue_tracker` URLs,
  `min_ha_version` aligned to HA Core ≥ 2025.1 (INT-02, B-12).
- [x] T003 [P] Create `hacs.json` (name, `render_readme: true`, integration content) and
  `brand/icon.png` placeholder note (256×256, GEN-05/INT-04, B-14).
- [x] T004 [P] Add CI workflows in `.github/workflows/`: `hacs.yaml` (HACS Action),
  `hassfest.yaml`, `tests.yaml` (pytest + coverage gate), `lint.yaml` (ruff + mypy --strict)
  (CI-01..CI-04).
- [x] T005 [P] Add `pyproject.toml` (ruff + mypy strict config), `requirements-test.txt`
  (`pytest-homeassistant-custom-component`, `pytest-cov`), and `LICENSE` at repo root.
- [x] T006 [P] Create `tests/conftest.py` with `pytest_homeassistant_custom_component` fixtures,
  `auto_enable_custom_integrations`, and a reusable mock-area/config-entry fixture.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Core modules every user story depends on — constants, persistence, entity base,
engine skeleton, setup/unload lifecycle, UI config flow, and platform registration.

**⚠️ CRITICAL**: No user-story work can begin until this phase is complete.

- [x] T007 Define all constants in `custom_components/lightmanager/const.py`: `DOMAIN`, platform
  list, `CONF_*` wiring keys, runtime-param keys + defaults + ranges (data-model §1), the
  `EngineState` enum (`idle, active, warning, temp_override, perm_override, suspended`),
  `BrightnessProfile` enum (`normal, soft`), and entity `unique_id` key constants
  (contracts/entities.md).
- [x] T008 Create source translations `custom_components/lightmanager/strings.json` and seed
  `translations/en.json` with config/options-flow steps, all entity `translation_key` names,
  service text, and exception/error keys (`already_configured`, `entity_not_found`,
  `no_actuator`, `required`, `invalid_range`, `lux_source_unavailable`, `area_not_found`)
  (G-10/G-11, FR-068).
- [x] T009 Implement the restart-safe persistence layer in
  `custom_components/lightmanager/coordinator.py` (or `store.py`): a `Store`-backed
  `EngineState` snapshot (state, frozen_on, pre_dim_brightness, last_manual_time,
  activation_times, active_profile_at_on) with async load/save (FR-053, data-model §2, R5).
- [x] T010 Implement `custom_components/lightmanager/entity.py` `LightManagerEntity` base:
  shared `DeviceInfo` (one per area, G-01), `has_entity_name = True`, `should_poll = False`,
  engine reference, and source-driven `available` property (S-03).
- [x] T011 Implement the `AreaEngine` skeleton in `coordinator.py`: source-entity state listeners
  registered/removed via entity lifecycle, unavailable/unknown handling (motion→none,
  occupancy→clear, lux→0, FR-064), a generic timer registry with cancel-all, a
  `re_evaluate(motion, lux)` scaffold (FR-038), and `async_unload` cleanup (FR-066, S-02).
- [x] T012 Implement `custom_components/lightmanager/__init__.py`: `async_setup` (service
  registration B-09), `async_setup_entry` (build engine into `entry.runtime_data` B-07,
  verify referenced entities → `ConfigEntryNotReady` B-03, forward platforms, register the
  frontend card resource FR-058), options-update reload listener, and `async_unload_entry`
  (cancel timers/listeners/service, deregister card resource, FR-066/S-02).
- [x] T013 Implement `custom_components/lightmanager/config_flow.py`: 5-step `ConfigFlow`
  (area, sensors, actuators, timings, profiles) with area-filtered selectors (FR-057),
  `unique_id = area_id` + `already_configured` abort (B-04), ≥1-actuator and entity-exists
  validation (B-02), conditional `soft_entity`; plus an `OptionsFlow` mirroring steps 2–5
  (FR-054–FR-057, G-13, contracts/config-flow.md).
- [x] T014 [P] Implement `custom_components/lightmanager/light.py`: platform setup +
  `controller` light entity skeleton (`supported_color_modes={BRIGHTNESS}`,
  `PARALLEL_UPDATES=0`, unique_id, translation_key) wired to engine state (contracts/entities.md).
- [x] T015 [P] Implement `custom_components/lightmanager/sensor.py`: platform setup + base
  diagnostic sensor entities (`state`, `profile`, `lux_current`, `lux_effective_threshold`,
  timer sensors) with `EntityCategory.DIAGNOSTIC`, device classes/units, and
  `entity_registry_enabled_default` flags per contracts/entities.md (G-07/G-08/G-09).
- [x] T016 [P] Implement `custom_components/lightmanager/number.py`: all 17 runtime-param number
  entities (`EntityCategory.CONFIG`, min/max/step per contracts/entities.md) whose
  `async_set_native_value` persists via `async_update_entry(options=...)` and triggers engine
  re-read (FR-052).
- [x] T017 [P] Implement `custom_components/lightmanager/button.py`: `set_lux_threshold` button
  (`EntityCategory.CONFIG`) that invokes the shared set-lux logic (contracts/entities.md §Button).
  ⚠️ The shared set-lux logic is implemented in T052 (Phase 10); until then the button wires to a
  stub. Pull T052 forward if the button must be functional at MVP.
- [x] T018 [P] Write `tests/test_config_flow.py`: happy path (all 5 steps), each validation error,
  duplicate-area abort, and full options-flow round-trip (B-13, contracts/config-flow.md).
- [x] T019 [P] Write `tests/test_init.py`: setup → entities created, `runtime_data` populated,
  card resource registered, `ConfigEntryNotReady` on missing source, clean unload (S-02).

**Checkpoint**: Foundation ready — an area can be configured via UI and exposes its device/entities.

---

## Phase 3: User Story 1 - Automatic Light Control (Priority: P1) 🎯 MVP

**Goal**: Hands-free, lux-aware on/off — motion + dark → on; empty timeout → warning dim → off;
natural daylight auto-off; correct bulb/relay actuation.

**Independent Test**: One area with one motion sensor, one lux sensor, one light. Light turns on
when motion is detected in a dark room and off after the occupancy timeout (with warning dim);
no activation in a bright room (quickstart V1).

### Tests for User Story 1

- [x] T020 [P] [US1] Write `tests/test_engine_core.py` covering AC US1-1..US1-6: activation at
  `lux<=threshold` (inclusive boundary), occupancy-timeout→warning→off, warning cancel on
  motion, lux natural auto-off with hysteresis, no activation when bright, and bulb/relay
  actuation rules.

### Implementation for User Story 1

- [x] T021 [US1] Implement activation logic in `coordinator.py`: `idle→active` on motion AND
  `lux <= lux_threshold` (FR-009/024), commanding bulbs/relay at the active profile brightness
  within < 1 s (SC-001).
- [x] T022 [US1] Implement the occupancy-timeout → warning-dim → off sequence in `coordinator.py`:
  dim to `warning_dim_pct` of current brightness for `warning_dim_duration`, then deactivate
  (FR-010/020/021/023, SC-002).
- [x] T023 [US1] Implement warning cancel/restore: motion or occupancy during warning restores
  `pre_dim_brightness` and returns to `active` (FR-022, AC US1-3).
- [x] T024 [US1] Implement lux natural auto-off in `coordinator.py`: deactivate when
  `lux > threshold × (1 + hysteresis_pct/100)` for `lux_hysteresis_time`, only in normal profile
  and no override (FR-024/025/026, SC-009), funneled through the warning-dim sequence (FR-040a).
- [x] T025 [US1] Implement actuation rules in `coordinator.py`: both → bulbs off / relay stays ON;
  bulbs-only → all off; relay-only → relay off (FR-011/012/013).
- [x] T026 [US1] Wire the `controller` light entity in `light.py` to engine activate/deactivate
  (turn_on/turn_off/brightness treated as automatic commands per contracts/entities.md).
- [x] T027 [US1] Populate US1 sensors in `sensor.py`: `state`, `profile`, `lux_current`,
  `lux_effective_threshold`, `occupancy_timer`, `warning_timer`, and `last_motion` from live
  engine state.

**Checkpoint**: US1 fully functional and independently testable — the MVP.

---

## Phase 4: User Story 2 - Manual Override via Physical Switch (Priority: P2)

**Goal**: Distinguish physical presses from app/automation events; single press → temporary
override, double press → permanent override; exit re-evaluates conditions; survives restart.

**Independent Test**: Configure a monitored switch. One physical press toggles + freezes in
temporary override; press again resumes automation; two rapid presses → permanent override
(quickstart V2).

### Tests for User Story 2

- [x] T028 [P] [US2] Write `tests/test_engine_override.py` covering AC US2-1..US2-7: physical vs
  automation/UI classification, 1/2/3-click outcomes, temp/perm toggle+freeze, exit+re-evaluate,
  perm-override failsafe immunity, and restart persistence (SC-003/SC-004).

### Implementation for User Story 2

- [x] T029 [US2] Implement event-context classification in `coordinator.py`: Physical (no user_id),
  Automation (user_id + parent_id), UI (user_id, no parent_id); only Physical counts (FR-028/029).
- [x] T030 [US2] Implement click accumulation within `click_time_window` and window-close
  resolution (1→temp, 2→perm, 3+→ignored) (FR-030/031).
- [x] T031 [US2] Implement override entry in `coordinator.py`: re-command ALL managed actuators to
  the toggled state then freeze; `temp_override` vs `perm_override`; ignore motion/occupancy for
  control (FR-033/035/037).
- [x] T032 [US2] Implement override exit + re-evaluation: single click / `temp_override_timeout`
  for temp; double click / `perm_override_timeout` for perm; on exit re-evaluate motion+lux and
  turn ON or OFF accordingly (FR-034/035/038).
- [x] T033 [US2] Persist override state (state, frozen_on, last_manual_time) to `Store` and
  restore on `async_setup_entry` (FR-053, SC-004).
- [x] T034 [US2] Populate click sensors in `sensor.py`: `click_count`, `interaction_type`,
  `acting_user`, `click_window`, `last_manual` (FR-032).

**Checkpoint**: US1 + US2 both work independently.

---

## Phase 5: User Story 3 - Brightness Profiles: Normal and Soft (Priority: P3)

**Goal**: Time- or entity-driven soft profile with optional alternate soft actuators; clean
hand-off between profiles without ghost-on states.

**Independent Test**: Normal 80% / soft 20% with a time window covering now → activates at 20%;
switch to entity mode and toggle the entity → brightness follows (quickstart V3).

### Tests for User Story 3

- [x] T035 [P] [US3] Write `tests/test_engine_profiles.py` covering AC US3-1..US3-4: time-window
  soft, entity soft, soft-with-alternate-actuators off→normal re-activation, and soft with no
  alternate actuators using primary at soft brightness; plus the mid-warning edge case — a profile
  change during the warning-dim sub-state does NOT reset/restart the warning timer and the dim
  continues to apply to the actuator set of the profile active when the warning started
  (spec.md edge cases).

### Implementation for User Story 3

- [x] T036 [US3] Implement profile resolution in `coordinator.py`: `profile_mode` time
  (`soft_time_start`–`soft_time_end`) or entity (`soft_entity` ON), recomputed on demand
  (FR-015/016/017, R7); expose via `profile` sensor.
- [x] T037 [US3] Implement profile-aware actuator + brightness selection: soft actuators when
  configured else primary at soft brightness (FR-018, AC US3-4).
- [x] T038 [US3] Implement profile-change deactivation: turn off BOTH primary and soft actuators
  then re-activate primary at normal brightness, avoiding ghost-on (FR-019, AC US3-3, edge cases).
  When a profile change occurs while in `warning`, keep the warning timer and the original
  profile's actuator/dim target unchanged (do not restart the sequence) (spec.md edge cases).

**Checkpoint**: US1–US3 independently functional.

---

## Phase 6: User Story 4 - Failsafe & No-Motion Fallback (Priority: P4)

**Goal**: Guarantee lights turn off despite stuck occupancy sensors — no-motion fallback plus an
absolute failsafe cutoff with correct precedence.

**Independent Test**: Hold occupancy ON with no motion → no-motion fallback fires; failsafe fires
after its timeout regardless of occupancy; both reset on motion (quickstart V4).

### Tests for User Story 4

- [x] T039 [P] [US4] Write `tests/test_engine_failsafe.py` covering AC US4-1..US4-5: no-motion
  fallback, no-motion disabled at 0, failsafe force-off incl. relay, failsafe reset on motion in
  all states, and perm-override failsafe immunity + deactivation precedence (FR-040a).

### Implementation for User Story 4

- [x] T040 [US4] Implement the failsafe timer in `coordinator.py` that resets on every motion in
  every state, including overrides (FR-039).
- [x] T041 [US4] Implement failsafe firing: force bulbs AND relay OFF unconditionally (overriding
  keep-relay-on), immune only in `perm_override`; preempt any in-progress warning dim
  (FR-040/040a/036).
- [x] T042 [US4] Implement no-motion fallback: when active + occupancy ON + no motion for
  `no_motion_timeout`, run the warning-dim sequence; `0` disables; ignored in overrides
  (FR-044/045/046). Also populate the `failsafe_timer` and `no_motion_timer` diagnostic sensors
  in `sensor.py` from the live engine timers.

**Checkpoint**: US1–US4 independently functional.

---

## Phase 7: User Story 5 - Suspend Mode (Priority: P5)

**Goal**: Freeze the automation (timers + events) without altering current light state while a
suspend entity is ON; re-evaluate on resume.

**Independent Test**: Turn suspend entity ON while lights on → motion/occupancy ignored, timers
cancelled; turn OFF → re-evaluate (quickstart V5).

### Tests for User Story 5

- [x] T043 [P] [US5] Write `tests/test_engine_suspend.py` covering AC US5-1..US5-3: events ignored
  + timers cancelled while suspended, re-evaluate on resume, and no-error when no suspend entity
  configured (incl. suspend entity unavailable→treated OFF, edge case).

### Implementation for User Story 5

- [x] T044 [US5] Implement suspend handling in `coordinator.py`: on suspend ON → `suspended`,
  cancel all timers, ignore sensor events; on OFF → re-evaluate motion+lux (FR-041/042/043);
  treat unavailable suspend entity as OFF (FR-064).

**Checkpoint**: US1–US5 independently functional.

---

## Phase 8: User Story 6 - Adaptive Timeout (Priority: P6)

**Goal**: Reduce on/off cycling in high-traffic areas by extending the occupancy timeout based on
a rolling activation count, decaying back to normal as traffic eases.

**Independent Test**: Exceed `adaptive_threshold` activations within `adaptive_window` → effective
timeout increases; let activations age out → factor decays toward 1.0 (quickstart V6).

### Tests for User Story 6

- [x] T045 [P] [US6] Write `tests/test_engine_adaptive.py` covering AC US6-1..US6-2 and SC-010:
  multiplier `adaptive_multiplier^(count−threshold)` capped at `adaptive_max_factor × base`, and
  recompute-from-window decay toward 1.0.

### Implementation for User Story 6

- [x] T046 [US6] Implement adaptive timeout in `coordinator.py`: record idle→active timestamps in
  `activation_times`, count those within the rolling `adaptive_window`, compute the effective
  occupancy timeout with cap, recomputed live each evaluation (no stored decay) (FR-047–050).
- [x] T047 [US6] Populate adaptive sensors in `sensor.py`: `adaptive_factor`, `adaptive_count`,
  `effective_timeout` (contracts/entities.md).

**Checkpoint**: All engine user stories (US1–US6) independently functional.

---

## Phase 9: User Story 7 - Custom Lovelace Card (Priority: P7)

**Goal**: A single auto-registered, 5-language card showing mode, timers, and sensor status with a
settings popup for runtime parameters.

**Independent Test**: Add `custom:lightmanager-card` with `entity: light.<area>_controller` →
renders < 2 s without manual resource setup; mode/timer/icons correct; settings persist across
refresh (quickstart V7).

### Implementation for User Story 7

- [x] T048 [US7] Implement `custom_components/lightmanager/frontend/lightmanager-card.js` core:
  `customElements.define` + `window.customCards.push`, `setConfig` validation (throw on missing
  `entity`), `getCardSize`, Shadow-DOM-scoped styles, and `set hass` graceful missing-entity
  handling (PLG-02, Article XII, contracts/lovelace-card.md).
- [x] T049 [US7] Implement card display: center profile icon (`icon_main`/`icon_soft`) + area name,
  mode indicator mapped 1:1 from `state` (Idle/Automatic/Warning/Manual/Override/Suspended),
  timer progress bar with type icon, and motion/occupancy/lux status icons (FR-059/062).
- [x] T050 [US7] Implement card interactions: status-icon click → `hass-more-info` of the source
  entity (FR-060); settings popup exposing all `number` entities + set-lux button with persistence
  (FR-061); keyboard-focusable controls with accessible labels (FR-067).
- [x] T051 [US7] Add embedded EN/IT/FR/ES/DE dictionaries selected by `hass.locale.language` with
  English fallback; verify auto-registration survives HA restart with no manual step
  (FR-058/063, SC-006/008).

**Checkpoint**: Full feature surface (US1–US7) available end-to-end.

---

## Phase 10: Polish & Cross-Cutting Concerns

**Purpose**: Service/diagnostics completeness, resilience, docs, translations, and quality gates.

- [x] T052 [P] Implement the `set_lux_threshold` service fully in `__init__.py`/`coordinator.py`:
  read target area `lux_sensor`, set `lux_threshold` number (persist + re-evaluate),
  `ServiceValidationError` on unavailable source / unknown target; wire the button to it
  (FR-051, S-06, contracts/service.md).
- [x] T053 [P] Write `tests/test_service.py`: success (threshold updated + persisted),
  unavailable-source error, unknown-target error (contracts/service.md).
- [x] T054 [P] Implement `custom_components/lightmanager/diagnostics.py`: redacted config dump +
  live state-machine snapshot (G-06).
- [x] T055 [P] Write `tests/test_diagnostics.py` asserting redaction and snapshot shape.
- [x] T056 [P] Write `tests/test_entities.py`: full inventory counts (1 light / 14+ sensors /
  13+ numbers / 1 button), asserting every sensor key in contracts/entities.md is registered
  (incl. `failsafe_timer`, `no_motion_timer`, `last_motion`, `last_manual`), categories,
  deterministic unique_ids, number persistence, and source-unavailable → `unavailable` behavior
  (FR-051/052, S-03).
- [x] T057 [P] Implement runtime resilience in `coordinator.py`: log once on source loss / once on
  recovery, mark dependent entities unavailable, and `ir.async_create_issue` on permanent removal
  (FR-065, S-04, G-14).
- [x] T058 [P] Author `custom_components/lightmanager/icons.json` with state-based entity icons
  (G-12).
- [x] T059 Complete `translations/it.json`, `fr.json`, `es.json`, `de.json` (and finalize
  `en.json`) covering config/options flow, entities, services, and exceptions — no untranslated
  strings (FR-068, SC-008, G-10/G-11).
- [x] T060 [P] Author `custom_components/lightmanager/quality_scale.yaml` tracking every IQS rule
  as done/exempt with the exemption comments from plan.md Constitution Check (Article XVII).
- [x] T061 [P] Add the final `brand/icon.png` (256×256) (B-14, INT-04).
- [x] T062 [P] Write `README.md` and `README.it.md` (description, requirements, HACS + manual
  install, removal, config params table, services, usage examples, verbatim Specification section)
  (B-15..B-18, G-15..G-21, repo CLAUDE.md).
- [x] T063 [P] Add `CHANGELOG.md` and the My-HA badge/GitHub release notes prep (GEN-06/07).
- [x] T064 Run the `quickstart.md` validation (V1–V7) and the quality gates: `ruff check`,
  `mypy --strict`, `pytest --cov` ≥95% (target 100%) — all green (SC-001..SC-010).

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies — start immediately.
- **Foundational (Phase 2)**: Depends on Setup — BLOCKS all user stories.
- **User Stories (Phases 3–9)**: All depend on Foundational. US1–US6 share `coordinator.py` and
  `sensor.py`, so they serialize on those files in priority order unless split by careful merge;
  US7 (card, separate file) can run in parallel with any engine story.
- **Polish (Phase 10)**: Depends on the user stories it touches; quality gate (T064) is last.

### User Story Dependencies

- **US1 (P1)**: Foundational only — the MVP loop.
- **US2 (P2)**: Foundational; re-evaluate/actuation built in US1 but independently testable.
- **US3 (P3)**: Foundational; reuses US1 activation; independently testable.
- **US4 (P4)**: Foundational; reuses US1 warning-dim sequence; independently testable.
- **US5 (P5)**: Foundational; independently testable.
- **US6 (P6)**: Foundational; extends US1 occupancy timeout; independently testable.
- **US7 (P7)**: Foundational; reads engine sensors but lives in its own JS file — fully parallel.

### Within Each User Story

- Write the story's test task first (it should fail), then implement.
- Engine logic (`coordinator.py`) before the entities that surface it (`sensor.py`/`light.py`).

### Parallel Opportunities

- Setup: T003, T004, T005, T006 in parallel.
- Foundational: platform skeletons T014–T017 in parallel after T010/T011; tests T018/T019 in
  parallel.
- Across stories: US7 (T048–T051) runs in parallel with US1–US6.
- Polish: T052–T058, T060–T063 are largely parallel ([P]); T059 and T064 serialize at the end.

---

## Parallel Example: Foundational platform skeletons

```bash
# After entity.py (T010) and the engine skeleton (T011):
Task: "Implement light.py controller skeleton"      # T014
Task: "Implement sensor.py base sensors"            # T015
Task: "Implement number.py runtime params"          # T016
Task: "Implement button.py set_lux button"          # T017
```

---

## Implementation Strategy

### MVP First (User Story 1 Only)

1. Phase 1 Setup → 2. Phase 2 Foundational → 3. Phase 3 US1 → **STOP and VALIDATE** (quickstart V1)
→ demo the core automatic-lighting loop.

### Incremental Delivery

Add US2 → US3 → US4 → US5 → US6 → US7, validating each via its quickstart scenario before moving
on. Finish with Phase 10 polish + the full quality gate (T064).

### Parallel Team Strategy

After Foundational: one developer drives the `coordinator.py` engine stories in priority order
(US1→US6) while a second developer builds the Lovelace card (US7) and a third prepares Polish
artifacts (docs, translations, diagnostics, quality_scale).

---

## Notes

- [P] = different files, no incomplete dependencies.
- US1–US6 concentrate in `coordinator.py`; treat them as sequential edits to that file even though
  each is an independent, separately testable increment.
- Verify each story's test fails before implementing; keep coverage ≥95% toward the 100% goal.
- `entity_id` references only — never `device_id` (Article VIII).
