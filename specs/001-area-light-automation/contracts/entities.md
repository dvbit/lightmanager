# Contract: Entity Inventory (per area device)

All entities: `has_entity_name = True` (B-06), stable `unique_id = f"{entry_id}_{key}"` (B-05),
grouped under one `DeviceInfo` (G-01), `translation_key` set (G-10), `should_poll = False`.
Sources unavailable → entity `unavailable` (S-03). Counts satisfy FR-051.

## Light (1) — primary controller

| key | platform | category | notes |
|---|---|---|---|
| `controller` | light | — | Main on/off + brightness; reflects engine target state. `supported_color_modes = {BRIGHTNESS}`. Turning on/off here is treated like an automatic command (drives actuators per §4 actuation rules). |

## Sensors (14+) — `EntityCategory.DIAGNOSTIC`

| key | device_class / unit | enabled_default | FR |
|---|---|---|---|
| `state` | enum | yes | state machine value |
| `profile` | enum | yes | normal/soft (FR-012) |
| `occupancy_timer` | duration s | no | remaining/elapsed (card timer bar) |
| `warning_timer` | duration s | no | FR-021 |
| `failsafe_timer` | duration s | no | FR-039 |
| `no_motion_timer` | duration s | no | FR-044 |
| `lux_current` | illuminance lx | yes | mirror of source lux |
| `lux_effective_threshold` | illuminance lx | yes | FR-024 + hysteresis trip |
| `adaptive_factor` | float | no | FR-048/049 |
| `adaptive_count` | int | no | activations in window (R6) |
| `effective_timeout` | duration s | yes | base × adaptive factor |
| `click_count` | int | no | FR-032 |
| `interaction_type` | enum | no | physical/automation/ui (FR-028) |
| `acting_user` | — | no | FR-032 |
| `click_window` | duration s | no | mirror of `click_time_window` (FR-032) |
| `last_motion` | timestamp | no | FR-007 (§7) |
| `last_manual` | timestamp | no | §14 |

(≥14 satisfied; extras allowed.)

## Numbers (13+) — `EntityCategory.CONFIG`, persisted (FR-052)

One number per runtime parameter in data-model §1 "Runtime parameters" (17 listed; ≥13 required).
`mode = box` or `slider` per range; `async_set_native_value` → `async_update_entry(options=...)`,
then engine re-reads. `native_min/max/step` enforce ranges.

| key | unit | min–max | step |
|---|---|---|---|
| `lux_threshold` | lx | 0–10000 | 1 |
| `lux_hysteresis_pct` | % | 0–100 | 1 |
| `lux_hysteresis_time` | s | 0–300 | 1 |
| `normal_brightness` | — | 1–255 | 1 |
| `soft_brightness` | — | 1–255 | 1 |
| `occupancy_timeout` | s | 0–86400 | 1 |
| `warning_dim_pct` | % | 1–100 | 1 |
| `warning_dim_duration` | s | 0–600 | 1 |
| `failsafe_timeout` | s | 0–86400 | 1 |
| `no_motion_timeout` | s | 0–86400 | 1 |
| `temp_override_timeout` | s | 0–86400 | 1 |
| `perm_override_timeout` | s | 0–86400 | 1 |
| `click_time_window` | s | 0.5–10 | 0.1 |
| `adaptive_window` | s | 0–86400 | 1 |
| `adaptive_threshold` | — | 0–100 | 1 |
| `adaptive_multiplier` | — | 1.0–10.0 | 0.1 |
| `adaptive_max_factor` | — | 1.0–20.0 | 0.1 |

## Button (1)

| key | category | action |
|---|---|---|
| `set_lux_threshold` | CONFIG | On press, set `lux_threshold` number = current `lux_sensor` value; calls the same logic as the `set_lux_threshold` service (see `service.md`). FR-051 / §13. |

## Icons (G-12)
`icons.json` provides state-based icons; card-configurable `icon_main`/`icon_soft` are card-level
(see `lovelace-card.md`), independent of entity icon translations.
