# Phase 1 Data Model: Area-Based Smart Lighting Automation

Derived from the spec's Key Entities and Functional Requirements. "Persisted in" indicates the
storage tier (Config Entry vs. `Store`) per research R5.

---

## 1. AreaConfig (Config Entry `data` + `options`)

One config entry per HA area (`unique_id = area_id`, B-04). Static-ish wiring lives in `data`;
user-tunable runtime parameters live in `options` and are mirrored by `number` entities.

### Wiring (config-flow steps 1–3, persisted in entry `data`)

| Field | Type | Req | Notes |
|---|---|---|---|
| `area_id` | str | yes | Selected HA area; entry unique_id; filters selectors (FR-057) |
| `name` | str | yes | Display name for device + card |
| `motion_sensors` | list[entity_id] | yes (≥1) | OR-combined (FR-001) |
| `occupancy_sensor` | entity_id | yes | Single (FR-002) |
| `lux_sensor` | entity_id | yes | Single (FR-003) |
| `bulbs` | list[entity_id] | opt | Primary smart bulbs (FR-005) |
| `relay` | entity_id | opt | Single relay (FR-006) |
| `soft_bulbs` | list[entity_id] | opt | Soft-profile alternate bulbs (FR-007) |
| `soft_relay` | entity_id | opt | Soft-profile relay (FR-008) |
| `monitored_switch` | entity_id | opt | Physical-click source (FR-027) |
| `suspend_entity` | entity_id | opt | binary_sensor / input_boolean (FR-041) |
| `profile_mode` | enum(`time`,`entity`) | yes | FR-017 |
| `soft_entity` | entity_id | cond | Required if `profile_mode == entity` (FR-016) |

**Validation**: ≥1 actuator across `bulbs`/`relay` (FR-004, B-02); all referenced entities must
exist at create time; `soft_entity` required when `profile_mode == entity`.

### Runtime parameters (config-flow steps 4–5 + `number` entities, persisted in entry `options`)

| Param key | Type | Default | Range | FR |
|---|---|---|---|---|
| `lux_threshold` | float | 50 | ≥0 | FR-024 |
| `lux_hysteresis_pct` | float | 10 | 0–100 | FR-026 |
| `lux_hysteresis_time` | int s | 5 | ≥0 | FR-026 |
| `normal_brightness` | int | 255 | 1–255 | FR-014 |
| `soft_brightness` | int | 64 | 1–255 | FR-014 |
| `occupancy_timeout` | int s | 300 | ≥0 | FR-010 |
| `warning_dim_pct` | int % | 30 | 1–100 | FR-020/023 |
| `warning_dim_duration` | int s | 10 | ≥0 | FR-021/023 |
| `failsafe_timeout` | int s | 7200 | ≥0 | FR-039 |
| `no_motion_timeout` | int s | 1800 | 0=off | FR-044/045 |
| `temp_override_timeout` | int s | 0 | 0=never | FR-034 |
| `perm_override_timeout` | int s | 3600 | 0=never | FR-035 |
| `click_time_window` | float s | 1.5 | >0 | FR-030 |
| `adaptive_window` | int s | 3600 | ≥0 | FR-047 |
| `adaptive_threshold` | int | 5 | ≥0 | FR-048 |
| `adaptive_multiplier` | float | 1.5 | ≥1.0 | FR-048 |
| `adaptive_max_factor` | float | 4.0 | ≥1.0 | FR-049 |

> ≥13 number entities required by FR-051; the table exceeds that. `soft_time_start`/`soft_time_end`
> (time profile) are stored in `options` and edited via the options flow (time selectors), not as
> number entities.

---

## 2. EngineState (persisted in `Store`, runtime)

The live per-area state machine snapshot that must survive restarts (FR-053, §14).

| Field | Type | Notes |
|---|---|---|
| `state` | enum | `idle, active, warning, temp_override, perm_override, suspended` |
| `frozen_on` | bool | Light on/off captured when an override froze (FR-033/035) |
| `pre_dim_brightness` | int\|null | Brightness to restore if warning cancelled (FR-022) |
| `last_manual_time` | datetime\|null | Last physical-click action (§14) |
| `activation_times` | list[datetime] | Idle→active timestamps for adaptive window (R6) |
| `active_profile_at_on` | enum | Profile when last activated (drives soft/primary off, FR-019) |

**State transitions** (guards summarized):

```
idle ──motion & lux<=threshold──▶ active
active ──occupancy timeout──▶ warning ──(timeout, no motion/occ)──▶ idle (lights off)
active ──no_motion_timeout (occ ON, no motion)──▶ warning ──▶ idle           (FR-044)
active ──lux > trip for hysteresis_time (normal, no override)──▶ idle         (FR-025)
warning ──motion OR occupancy──▶ active (restore brightness)                  (FR-022)
any (non perm-override) ──failsafe timeout──▶ idle (force off)                (FR-040)
any ──1 physical click──▶ temp_override (toggle+freeze)                       (FR-033)
any ──2 physical clicks──▶ perm_override (toggle+freeze)                      (FR-035)
temp_override ──1 click | temp_timeout──▶ re-evaluate(motion,lux)             (FR-034/038)
perm_override ──2 clicks | perm_timeout──▶ re-evaluate(motion,lux)            (FR-035/038)
any ──suspend_entity ON──▶ suspended (cancel timers, ignore events)          (FR-042)
suspended ──suspend_entity OFF──▶ re-evaluate(motion,lux)                     (FR-043)
```

Override states ignore motion/occupancy for control (FR-037); failsafe timer still resets on
motion in every state (FR-039); perm_override is immune to failsafe but temp_override is NOT
(FR-036).

**Deactivation precedence (FR-040a)**: when multiple paths are eligible at once, **failsafe**
preempts everything and forces OFF immediately (bypassing warning dim); occupancy timeout,
no-motion fallback, and lux natural auto-off all deactivate via the warning-dim sequence.

**Failsafe actuation (FR-040)**: hard cutoff — turns off bulbs **and** relay, overriding the
normal keep-relay-on rule (FR-011) for the failsafe path only.

---

## 3. ClickDetection (transient, in-memory; counters exposed as sensors)

| Field | Type | Exposed sensor | Notes |
|---|---|---|---|
| `click_count` | int | `sensor.*_click_count` | Clicks in current window (FR-032) |
| `interaction_type` | enum | `sensor.*_interaction_type` | physical / automation / ui (FR-028) |
| `acting_user` | str\|null | `sensor.*_acting_user` | user_id or "physical" (FR-032) |
| (window) | float | `sensor.*_click_window` | Mirrors `click_time_window` (FR-032) |

---

## 4. BrightnessProfile (computed, not stored)

`normal | soft`, resolved on demand (R7) from `profile_mode` + time window / soft entity.
Determines target actuator set and brightness. Exposed as `sensor.*_profile`.

---

## 5. Derived entity inventory (per area device, FR-051)

See `contracts/entities.md` for the full list with unique_id keys, `EntityCategory`, device_class,
and default-enabled flags. Summary counts: **1** light, **14+** sensors, **13+** numbers, **1**
button → grouped under one `DeviceInfo` (G-01).
