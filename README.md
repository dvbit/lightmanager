# Light Manager — Area-Based Smart Lighting Automation

[![hacs_badge](https://img.shields.io/badge/HACS-Integration-41BDF5.svg)](https://github.com/hacs/integration)

A self-contained Home Assistant **custom integration** that performs area-based,
sensor-driven lighting automation entirely in async Python — configured 100 %
through the UI. Each area becomes a virtual device exposing a controller light,
diagnostic sensors, runtime-adjustable numbers and a button, plus a bundled
Lovelace card (auto-registered, five languages).

Targets the Integration Quality Scale **Platinum** tier and full **HACS** compliance.

## Features

- Motion + illuminance-gated automatic on/off with a configurable **warning dim**
  before turn-off, and natural **lux auto-off** with hysteresis.
- **Physical-switch override** detection (single press = temporary, double = permanent),
  distinguished from app/automation actions via event context.
- **Normal / soft brightness profiles** by time window or helper entity, with optional
  alternate soft actuators.
- **Failsafe** hard cutoff and **no-motion fallback** for stuck occupancy sensors.
- **Suspend mode** to freeze the automation during scenes.
- **Adaptive timeout** that extends the occupancy timeout in high-traffic areas and
  relaxes automatically.
- Bundled **custom Lovelace card** — mode indicator, status icons, timer bar and a
  settings popup — in EN / IT / FR / ES / DE.

## Requirements

- Home Assistant **≥ 2025.1**
- No third-party dependencies (the integration ships with `requirements: []`).

## Installation

### HACS (recommended)

1. HACS → ⋮ → **Custom repositories** → add this repo, category **Integration**.
2. Install **Light Manager**, then **restart** Home Assistant.
3. **Settings → Devices & Services → Add Integration → "Light Manager"**.

### Manual

1. Copy `custom_components/lightmanager/` into `<config>/custom_components/`.
2. Restart Home Assistant and add the integration from the UI.

No YAML and **no manual card-resource registration** are required (FR-054 / FR-058).

## Configuration

The 5-step config flow (and the matching options flow for reconfiguration):

| Step | Fields |
|------|--------|
| Area | `area_id`, display `name` |
| Sensors | `motion_sensors` (≥1), `occupancy_sensor`, `lux_sensor` |
| Actuators | `bulbs`, `relay`, `soft_bulbs`, `soft_relay`, `monitored_switch`, `suspend_entity` (≥1 actuator) |
| Timings | thresholds & timeouts (see below) |
| Profiles | `profile_mode` (time/entity), brightness levels, soft window/entity, adaptive params |

### Runtime parameters (also exposed as number entities)

| Parameter | Default | Range |
|-----------|---------|-------|
| `lux_threshold` | 50 | 0–10000 |
| `lux_hysteresis_pct` | 10 | 0–100 |
| `lux_hysteresis_time` | 5 | 0–300 s |
| `normal_brightness` | 255 | 1–255 |
| `soft_brightness` | 64 | 1–255 |
| `occupancy_timeout` | 300 | 0–86400 s |
| `warning_dim_pct` | 30 | 1–100 |
| `warning_dim_duration` | 10 | 0–600 s |
| `failsafe_timeout` | 7200 | 0–86400 s |
| `no_motion_timeout` | 1800 | 0 = off |
| `temp_override_timeout` | 0 | 0 = never |
| `perm_override_timeout` | 3600 | 0 = never |
| `click_time_window` | 1.5 | 0.5–10 s |
| `adaptive_window` | 3600 | 0–86400 s |
| `adaptive_threshold` | 5 | 0–100 |
| `adaptive_multiplier` | 1.5 | 1.0–10.0 |
| `adaptive_max_factor` | 4.0 | 1.0–20.0 |

## The Lovelace card

```yaml
type: custom:lightmanager-card
entity: light.living_room_controller
icon_main: mdi:lightbulb       # optional, normal-profile icon
icon_soft: mdi:weather-night   # optional, soft-profile icon
```

The card shows the area name, mode (Idle / Automatic / Warning / Manual / Override /
Suspended), motion/occupancy/lux status icons (click → more-info of the source entity)
and a timer bar; the ⚙ button opens a settings popup to adjust every runtime parameter.

## Actions

### `lightmanager.set_lux_threshold`

Sets an area's `lux_threshold` to the **current reading** of its lux sensor.

```yaml
action: lightmanager.set_lux_threshold
target:
  entity_id: light.living_room_controller
```

Raises a validation error if the lux sensor is unavailable. The same behaviour is
available via the area's **"Set lux threshold from sensor"** button.

## Data update model

Fully event-driven (no polling): the engine reacts to HA state-change events from the
configured source entities and schedules timers via the async event helpers.

## Supported / unsupported

- **Supported**: any `binary_sensor` (motion/occupancy), illuminance `sensor`, `light`
  bulbs, `switch` relay, and `input_boolean`/`binary_sensor` suspend entity.
- **Unsupported**: zero-actuator areas (rejected at config time); per-bulb colour control
  (the card controls brightness only).

## Known limitations

- Mobile card layout is the standard HA card container only.
- Physical/automation/UI classification relies on HA event context (`user_id`/`parent_id`).

## Troubleshooting

- **Entities show *unavailable***: a required source (motion/occupancy/lux) is unavailable —
  the integration treats it as inactive and logs once; a repair issue is raised if a source
  is permanently removed.
- **Card not found**: ensure HA was restarted after install; the card auto-registers.

## Removal

**Settings → Devices & Services → Light Manager → ⋮ → Delete.** All entities, timers,
listeners and the persisted state are removed and the card resource is deregistered.

## Development

```bash
ruff check custom_components/lightmanager
mypy custom_components/lightmanager --strict
pytest tests/ --cov=custom_components/lightmanager --cov-report=term-missing
```

## License

MIT — see [LICENSE](LICENSE).
