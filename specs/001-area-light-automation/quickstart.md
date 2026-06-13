# Quickstart & Validation Guide: Area-Based Smart Lighting Automation

End-to-end validation that the integration meets its spec. References `contracts/` and
`data-model.md` for detail rather than repeating it.

## Prerequisites
- Home Assistant ≥ **2025.1** (dev or test instance).
- Python 3.13 dev environment with `pytest-homeassistant-custom-component`, `pytest-cov`, `mypy`,
  `ruff`.
- A test area with: ≥1 `binary_sensor` (motion), 1 occupancy `binary_sensor`, 1 illuminance
  `sensor`, ≥1 `light` and/or `switch` (relay). Optional: a `switch` to act as monitored switch and
  an `input_boolean` for suspend.

## Install (HACS or manual)
- **HACS**: add repo as custom repository (category: Integration) → install → restart HA.
- **Manual**: copy `custom_components/lightmanager/` into `<config>/custom_components/` → restart.
- No YAML, no manual card resource registration (FR-054, FR-058).

## Automated checks (run from repo root)
```bash
ruff check custom_components/lightmanager
mypy custom_components/lightmanager --strict
pytest tests/ --cov=custom_components/lightmanager --cov-report=term-missing
```
**Expected**: ruff clean; mypy clean; coverage ≥ 95% (target 100%) with all tests green.

## Functional validation scenarios

> Each maps to a user story / acceptance scenario in `spec.md`. State is observable via the area's
> `sensor.*_state` and the card mode indicator.

### V1 — Automatic on/off (US1, SC-001/SC-002)
1. Settings → Devices & Services → Add Integration → "Light Manager" → complete the 5 steps
   (`contracts/config-flow.md`). **Expect**: a device with ~29 entities created in < 5 min (SC-007).
2. Darken the room (lux ≤ threshold) and trigger motion. **Expect**: lights ON at normal brightness
   within 1 s; state `active`.
3. Clear occupancy; wait `occupancy_timeout`. **Expect**: warning dim to `warning_dim_pct`, then OFF
   within 2 s of the warning elapsing; bulbs OFF but relay stays ON if both configured (FR-011).
4. During warning dim, trigger motion. **Expect**: brightness restored, state `active` (FR-022).
5. With lights on (normal profile), raise lux above the hysteresis trip for `lux_hysteresis_time`.
   **Expect**: auto-off (FR-025). Confirm it does **not** fire in soft profile/override (SC-009).
6. In a bright room (lux > threshold), trigger motion. **Expect**: no activation. Then set lux
   exactly = threshold. **Expect**: eligible to activate (inclusive boundary, FR-024).

### V2 — Manual override (US2, SC-003/SC-004)
1. Physically toggle the monitored switch once. **Expect**: managed actuators re-commanded to the
   toggled state, state `temp_override`; `sensor.*_interaction_type == physical`.
2. Toggle via the HA app/UI. **Expect**: ignored (no override; `interaction_type` ui/automation).
3. Single-click again (or wait `temp_override_timeout`). **Expect**: override exits, motion+lux
   re-evaluated (FR-038).
4. Double-click. **Expect**: `perm_override`. Force the failsafe condition. **Expect**: perm override
   **not** exited (FR-036).
5. Restart HA while in an override. **Expect**: override state restored (FR-053, SC-004).

### V3 — Profiles (US3)
1. Set `profile_mode = time` with a window covering now. **Expect**: activation uses `soft_brightness`
   and soft actuators if configured; `sensor.*_profile == soft`.
2. Switch to `entity` mode; toggle `soft_entity`. **Expect**: profile + brightness follow it.
3. With soft active + soft actuators + lights on, end the soft window. **Expect**: both primary and
   soft actuators turned off, then normal re-activation (FR-019).

### V4 — Failsafe & no-motion fallback (US4)
1. Hold occupancy ON, no motion, wait `no_motion_timeout`. **Expect**: warning dim → OFF (FR-044).
2. Set `no_motion_timeout = 0`. **Expect**: fallback disabled (FR-045).
3. No motion for `failsafe_timeout` (not perm-override). **Expect**: forced OFF incl. relay (FR-040).

### V5 — Suspend (US5)
1. Turn `suspend_entity` ON while lights on. **Expect**: state `suspended`, timers cancelled, motion
   ignored. Turn OFF. **Expect**: re-evaluate (FR-042/043).

### V6 — Adaptive timeout (US6)
1. Trigger > `adaptive_threshold` activations within `adaptive_window`. **Expect**:
   `sensor.*_effective_timeout` > base by the computed factor (FR-048/049).
2. Let activations age out of the window. **Expect**: factor recomputes toward 1.0 (FR-050, R6).

### V7 — Lovelace card (US7, SC-006/SC-008)
1. Add a card of type `custom:lightmanager-card` with `entity: light.<area>_controller`. **Expect**:
   renders < 2 s without manual resource setup; shows area name, mode, status icons.
2. Trigger a timer. **Expect**: progress bar with type icon appears; hidden when idle.
3. Click a status icon. **Expect**: more-info popup of the source entity (FR-060).
4. Open settings popup, change a parameter, refresh the browser. **Expect**: value persisted
   (SC-005).
5. Switch HA UI language across EN/IT/FR/ES/DE. **Expect**: fully localized, no raw keys (SC-008).

## Teardown
Remove the integration via Settings → Devices & Services → ⋮ → Delete. **Expect**: clean unload,
all entities/timers/listeners removed, card resource deregistered (S-02). See README removal
instructions (B-17).
