# Implementation Plan: Area-Based Smart Lighting Automation

**Branch**: `001-area-light-automation` | **Date**: 2026-06-13 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `specs/001-area-light-automation/spec.md`

## Summary

A self-contained Home Assistant **custom integration** (`lightmanager`) that performs
area-based, sensor-driven lighting automation entirely in async Python, configured 100% through
the UI (config flow + options flow). Each configured area becomes a virtual HA device grouping a
controller `light`, 14+ diagnostic `sensor`s, 13+ runtime `number`s, and a `button`. The
integration embeds a per-area state machine (`idle → active → warning → temp_override /
perm_override / suspended`) handling motion/occupancy/lux logic, warning-dim, failsafe,
no-motion fallback, adaptive timeout, brightness profiles, physical-click override detection, and
suspend mode. A bundled custom Lovelace card (auto-registered as a frontend resource) provides
the primary UI in five languages. The component carries **zero third-party runtime dependencies**
and targets the Home Assistant Integration Quality Scale **Platinum** tier and full **HACS**
distribution compliance per the project constitution (Articles XVII–XVIII).

## Technical Context

**Language/Version**: Python 3.13 (minimum required by Home Assistant 2025.1)

**Primary Dependencies**: Home Assistant Core ≥ 2025.1; **zero** third-party runtime packages
(`manifest.json` → `requirements: []`). Frontend card is vanilla JavaScript (no build step).

**Storage**:
- Config Entry `data`/`options` — area configuration and persisted `number` values
  (FR-052, written via `async_update_entry`)
- `homeassistant.helpers.storage.Store` — override state + last-manual-action timestamp that must
  survive restarts (FR-053)

**Testing**: `pytest` + `pytest-homeassistant-custom-component`, `pytest-cov` (≥95% Silver gate,
100% Platinum goal), `mypy --strict` (P-01 adapted), `ruff` (lint/format)

**Target Platform**: Home Assistant OS / Container / Core, version ≥ 2025.1 (per Clarifications
2026-06-13). Constitution best-practices (2026.x) followed where backward-compatible.

**Project Type**: HA custom integration (HACS "integration" category) + bundled custom Lovelace
card (HACS "plugin"-style frontend module shipped inside the same repository).

**Performance Goals**: Light activation < 1 s after qualifying motion (SC-001); deactivation
(post warning-dim) < 2 s after occupancy timeout (SC-002); card first render < 2 s (SC-006).
Event-driven (no polling) — reaction latency bounded by HA event bus.

**Constraints**: Fully async, **no blocking I/O in the event loop** (P-02); strict typing (P-01);
zero external dependencies (spec §1); UI-only configuration, no YAML setup (FR-054, B-01);
`entity_id` references only, never `device_id` (Article VIII).

**Scale/Scope**: Multiple independent areas per HA instance (one config entry each); ~29 entities
per area (1 light + 14+ sensors + 13+ numbers + 1 button); 5 locales (EN/IT/FR/ES/DE).

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

The constitution (v4.0) governs HA work. Below, each relevant article is evaluated against this
feature. **Result: PASS** — no violations; documented exemptions are intrinsic to the integration
class (a "calculated"/event-driven helper integration with no remote device or auth).

### Article XVII — Integration Quality Scale (target: 🏆 Platinum)

| Rule(s) | Status | Notes |
|---|---|---|
| B-01 config-flow | ✅ Plan | 5-step config flow + options flow (FR-054–FR-057) |
| B-02 test-before-configure | ✅ Plan | Validate ≥1 actuator + selected entities exist before entry create |
| B-03 test-before-setup | ✅ Plan | `async_setup_entry` verifies referenced entities; `ConfigEntryNotReady` if missing |
| B-04 unique-config-entry | ✅ Plan | Unique ID = selected HA area_id (one entry per area) |
| B-05 entity-unique-id | ✅ Plan | All ~29 entities get deterministic unique_id from entry_id + key |
| B-06 has-entity-name | ✅ Plan | `has_entity_name = True` + `translation_key` for every entity |
| B-07 runtime-data | ✅ Plan | `entry.runtime_data` holds the per-area engine; no `hass.data[DOMAIN]` dicts |
| B-08 entity-event-setup | ✅ Plan | State listeners registered in `async_added_to_hass`, removed in `async_will_remove_from_hass` |
| B-09 action-setup | ✅ Plan | "Set lux threshold from sensor" registered as service in `async_setup` (also exposed via button) |
| B-10 appropriate-polling | ✅ Exempt | Event-driven; `should_poll = False`, no `SCAN_INTERVAL` |
| B-11 common-modules | ✅ Plan | `engine.py`/`coordinator.py`, `const.py`, `entity.py` shared; no logic in platform files |
| B-12 dependency-transparency | ✅ Plan | `requirements: []` — nothing imported beyond HA core |
| B-13 config-flow-test-coverage | ✅ Plan | Tests cover all 5 steps, errors, aborts, options flow |
| B-14 brands | ✅ Plan | `brand/icon.png` (256×256) in repo |
| B-15..B-18 docs | ✅ Plan | README.md + README.it.md: description, install, removal, actions |
| S-01 integration-owner | ✅ Plan | `codeowners` in manifest + CODEOWNERS |
| S-02 config-entry-unloading | ✅ Plan | `async_unload_entry` cancels all timers/listeners, removes service |
| S-03 entity-unavailable | ✅ Plan | Entities go `unavailable` if a referenced source entity is unavailable |
| S-04 log-when-unavailable | ✅ Plan | Log once on source loss / once on recovery |
| S-05 reauthentication-flow | ✅ Exempt | No authentication (purely local, no credentials) |
| S-06 action-exceptions | ✅ Plan | Set-lux service raises `ServiceValidationError` on invalid source |
| S-07 parallel-updates | ✅ Plan | `PARALLEL_UPDATES = 0` per platform (no I/O contention; event-driven) |
| S-08 test-coverage | ✅ Plan | ≥95% (target 100%) |
| S-09/S-10 docs params | ✅ Plan | All config-flow fields + options documented (params table) |
| G-01 devices | ✅ Plan | One `DeviceInfo` per area groups all entities (FR-051) |
| G-02/G-03/G-04/G-05 discovery & device lifecycle | ✅ Exempt | No physical/remote device to discover; area is user-selected. Recorded in `quality_scale.yaml`. |
| G-06 diagnostics | ✅ Plan | `diagnostics.py` dumps redacted config + live state-machine snapshot |
| G-07 entity-category | ✅ Plan | Numbers = `CONFIG`; timer/click/state sensors = `DIAGNOSTIC` |
| G-08 entity-device-class | ✅ Plan | Lux sensor = `illuminance`; durations use appropriate units/`device_class` |
| G-09 entity-disabled-by-default | ✅ Plan | Noisy diagnostics (click_count, interaction_type, raw timers) disabled by default |
| G-10/G-11/G-12 translations | ✅ Plan | `strings.json` + `translations/*.json` (5 langs); `icons.json` state icons |
| G-13 reconfiguration-flow | ✅ Plan | Options flow doubles as reconfigure |
| G-14 repair-issues | ✅ Plan | `ir.async_create_issue` when a referenced source entity is permanently removed |
| G-15..G-21 docs | ✅ Plan | Data-update model, supported entities, limitations, troubleshooting, use cases, examples |
| P-01 strict-typing | ✅ Plan (adapted) | `mypy --strict` in CI. `.strict-typing` listing is core-only → N/A for custom component |
| P-02 async-dependency | ✅ Plan | All code async; no blocking I/O. No third-party dep, so "async dependency" is vacuous |
| P-03 inject-websession | ✅ Exempt | No HTTP/network library (local event-driven). Recorded in `quality_scale.yaml`. |

### Article XVIII — HACS Compliance

| Rule(s) | Status | Notes |
|---|---|---|
| GEN-01..GEN-07 | ✅ Plan | Public repo, description, topics, README, `hacs.json`, GitHub Releases, My-HA badge |
| INT-01..INT-04 | ✅ Plan | Single integration under `custom_components/lightmanager/`; full `manifest.json`; `brand/icon.png` |
| PLG-01/PLG-02 | ✅ Plan | Bundled `.js` card; registered via `customElements.define` + `window.customCards.push` |
| CI-01..CI-04 | ✅ Plan | HACS Action + Hassfest + pytest/mypy/ruff workflows; release after green |

### Other Articles

- **Article VIII (entity_id over device_id)**: ✅ All config-flow selectors store `entity_id`; the
  monitored-switch override detection keys on the entity, never `device_id`.
- **Article XII (Lovelace card)**: ✅ Card implements `setConfig` validation, graceful missing-entity
  handling in `set hass`, `getCardSize`, Shadow DOM scoped styles, picker registration.
- **Article VI (helpers)**: ✅ N/A as a constraint — this integration *is* a first-class component
  exposing native entities; it does not generate `template:` YAML.
- **Articles XIV/XV (YAML style / naming)**: ✅ Python constants in `const.py`; entity IDs derived
  in English from the area slug per naming conventions.

**Initial Constitution Check: PASS.** No entries in Complexity Tracking required.

## Project Structure

### Documentation (this feature)

```text
specs/001-area-light-automation/
├── plan.md              # This file
├── research.md          # Phase 0 output
├── data-model.md        # Phase 1 output
├── quickstart.md        # Phase 1 output
├── contracts/           # Phase 1 output
│   ├── config-flow.md       # Config/options flow steps, fields, validation
│   ├── entities.md          # Entity inventory: ids, types, categories, attributes
│   ├── service.md           # set_lux_threshold service contract
│   └── lovelace-card.md     # Card config schema + behavior contract
└── tasks.md             # Phase 2 output (/speckit-tasks — NOT created here)
```

### Source Code (repository root)

```text
custom_components/lightmanager/
├── __init__.py            # async_setup, async_setup_entry, async_unload_entry, service reg, card resource reg
├── manifest.json          # domain, name, version, codeowners, requirements:[], config_flow:true, iot_class: calculated
├── const.py               # DOMAIN, CONF_*, defaults, state/profile enums, entity keys
├── config_flow.py         # 5-step ConfigFlow + OptionsFlow (area, sensors, actuators, timings, profiles)
├── coordinator.py         # AreaEngine: per-area state machine, timers, all behavioral logic
├── entity.py              # LightManagerEntity base (shared DeviceInfo, engine reference)
├── light.py               # Controller light platform
├── sensor.py              # 14+ diagnostic sensors (state, timers, profile, click, lux, adaptive)
├── number.py              # 13+ runtime-adjustable parameter numbers (persisted)
├── button.py              # "Set lux threshold from sensor" button
├── diagnostics.py         # Redacted config + live state snapshot
├── icons.json             # State-based icon translations
├── strings.json           # Source translatable strings (config flow, entities, services, exceptions)
├── quality_scale.yaml     # IQS rule tracking (done/exempt+comment)
├── translations/
│   ├── en.json
│   ├── it.json
│   ├── fr.json
│   ├── es.json
│   └── de.json
└── frontend/
    └── lightmanager-card.js   # Custom Lovelace card (vanilla JS, 5-lang dictionaries)

brand/
└── icon.png               # 256×256 integration icon

tests/
├── conftest.py
├── test_config_flow.py
├── test_init.py
├── test_engine_core.py        # US1: motion/lux/occupancy + warning dim
├── test_engine_override.py     # US2: click detection + temp/perm override
├── test_engine_profiles.py     # US3: normal/soft, time/entity, soft actuators
├── test_engine_failsafe.py     # US4: failsafe + no-motion fallback
├── test_engine_suspend.py      # US5: suspend mode
├── test_engine_adaptive.py     # US6: adaptive timeout
├── test_entities.py            # entity inventory, categories, unique_ids, persistence
├── test_service.py             # set_lux_threshold service
└── test_diagnostics.py

# Repository root (HACS distribution)
.github/workflows/{hacs.yaml,hassfest.yaml,tests.yaml,lint.yaml}
hacs.json
README.md
README.it.md
CHANGELOG.md
LICENSE
```

**Structure Decision**: Single HA custom-integration package under `custom_components/lightmanager/`
following the constitution's Platinum-compliant canonical layout (Article XVII §17.8) wrapped in the
HACS-compliant repository structure (Article XVIII §18.10). The Lovelace card lives in
`frontend/lightmanager-card.js` inside the same package and is auto-registered as a frontend resource
at setup (FR-058), so the repository ships as a single HACS "integration" rather than two separate
repos. All behavioral logic is centralized in `coordinator.py` (`AreaEngine`); platform files are thin
entity wrappers reading engine state (B-11 common-modules).

## Complexity Tracking

> No constitution violations — section intentionally empty.
