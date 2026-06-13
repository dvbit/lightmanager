# Contract: Config Flow & Options Flow

UI-only setup (FR-054, B-01). 5-step config flow (FR-055) + options flow for reconfiguration
(FR-056, G-13). All entity selectors filtered to the chosen HA area (FR-057).

## ConfigFlow steps

### Step 1 — `area`
- **Fields**: `area_id` (AreaSelector), `name` (text; default = area name).
- **On submit**: set `unique_id = area_id`; `async_abort` with `already_configured` if an entry
  for this area exists (B-04).

### Step 2 — `sensors`
- **Fields**: `motion_sensors` (EntitySelector multiple, domain binary_sensor, area-filtered),
  `occupancy_sensor` (EntitySelector single), `lux_sensor` (EntitySelector single,
  device_class illuminance).
- **Validation**: `motion_sensors` non-empty (FR-001); all referenced entities exist (B-02) →
  else `errors["base"] = "entity_not_found"`.

### Step 3 — `actuators`
- **Fields**: `bulbs` (EntitySelector multiple, domain light), `relay` (EntitySelector single,
  domain switch), `soft_bulbs` (multiple, light), `soft_relay` (single, switch),
  `monitored_switch` (single, domain switch/light), `suspend_entity` (single,
  binary_sensor/input_boolean).
- **Validation**: at least one of `bulbs`/`relay` provided (FR-004, B-02) → else
  `errors["base"] = "no_actuator"`.

### Step 4 — `timings`
- **Fields** (numbers with defaults from data-model §1): `lux_threshold`, `occupancy_timeout`,
  `warning_dim_pct`, `warning_dim_duration`, `failsafe_timeout`, `no_motion_timeout`,
  `temp_override_timeout`, `perm_override_timeout`, `click_time_window`,
  `lux_hysteresis_pct`, `lux_hysteresis_time`.
- **Validation**: ranges per data-model §1 (NumberSelector min/max enforce most).

### Step 5 — `profiles`
- **Fields**: `profile_mode` (SelectSelector time|entity), `normal_brightness`, `soft_brightness`,
  `soft_time_start` + `soft_time_end` (TimeSelector; shown when mode=time),
  `soft_entity` (EntitySelector; shown/required when mode=entity),
  `adaptive_window`, `adaptive_threshold`, `adaptive_multiplier`, `adaptive_max_factor`.
- **Validation**: `soft_entity` required iff `profile_mode == entity` → else
  `errors["soft_entity"] = "required"`.
- **On submit**: `async_create_entry` with `data` = wiring, `options` = runtime params.

## OptionsFlow
- Mirrors steps 2–5 (wiring + runtime params) pre-populated with current values; never re-asks
  `area_id`. Same validation. Writes via `async_update_entry`; engine reloads on update listener.

## Error keys (translatable, G-11)
`already_configured`, `entity_not_found`, `no_actuator`, `required`, `invalid_range`.

## Test obligations (B-13)
Happy path (all 5 steps), each validation error, duplicate-area abort, full options-flow round-trip.
