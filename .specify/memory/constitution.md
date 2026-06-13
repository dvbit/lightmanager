# Home Assistant Constitution — Automations, Templates, Integrations, Cards & Dashboards

**Version:** 4.0 — June 2026
**Compatibility:** Home Assistant 2026.x

---

## Preamble

This document establishes binding rules for the creation, modification, and maintenance of automations, template sensors, helpers, integrations, custom Lovelace cards, and dashboards in Home Assistant. Any agent, contributor, or AI assistant operating on an HA instance **must** follow these rules without exception. Violations produce fragile configurations, silent failures, and opaque debugging.

**Foundational principle:** use native Home Assistant constructs wherever an alternative to templates exists. Templates bypass validation, fail silently at runtime, and make debugging opaque.

---

## Table of Contents

1. [Article I — Mandatory Decision Workflow](#article-i--mandatory-decision-workflow)
2. [Article II — Triggers](#article-ii--triggers)
3. [Article III — Conditions](#article-iii--conditions)
4. [Article IV — Actions and Service Calls](#article-iv--actions-and-service-calls)
5. [Article V — Automation Modes](#article-v--automation-modes)
6. [Article VI — Helpers and Sensors](#article-vi--helpers-and-sensors)
7. [Article VII — Templates: When and How](#article-vii--templates-when-and-how)
8. [Article VIII — Device Identification](#article-viii--device-identification)
9. [Article IX — Safe Refactoring](#article-ix--safe-refactoring)
10. [Article X — YAML-Only Integrations](#article-x--yaml-only-integrations)
11. [Article XI — Dashboard Configuration](#article-xi--dashboard-configuration)
12. [Article XII — Lovelace Card Writing](#article-xii--lovelace-card-writing)
13. [Article XIII — Prohibited Anti-Patterns](#article-xiii--prohibited-anti-patterns)
14. [Article XIV — YAML Style Conventions](#article-xiv--yaml-style-conventions)
15. [Article XV — Naming Conventions](#article-xv--naming-conventions)
16. [Article XVI — Security and Validation](#article-xvi--security-and-validation)
17. [Article XVII — Integration Quality Scale: Path to Platinum](#article-xvii--integration-quality-scale-path-to-platinum)
18. [Article XVIII — HACS Compliance](#article-xviii--hacs-compliance)
19. [Appendix A — Helper Decision Matrix](#appendix-a--helper-decision-matrix)
20. [Appendix B — Jinja2 Quick Reference](#appendix-b--jinja2-quick-reference)
21. [Appendix C — Card Selection Quick Reference](#appendix-c--card-selection-quick-reference)
22. [Appendix D — Integration Quality Scale Checklist](#appendix-d--integration-quality-scale-checklist)
23. [Appendix E — HACS Compliance Checklist](#appendix-e--hacs-compliance-checklist)

---

## Article I — Mandatory Decision Workflow

Before writing any configuration, follow these steps **in order**. Skipping any step is not permitted.

### Step 0 — Check for existing config modification

If the change touches entity IDs, cross-component references, entity renames, template sensor replacements with helpers, or automation restructuring → execute the safe refactoring workflow (Article IX) first. Complete that workflow before proceeding.

### Step 1 — Look for a native condition/trigger

Before writing any template, verify whether a native equivalent exists:

| Template to eliminate | Native replacement |
|---|---|
| `{{ states('x') \| float > 25 }}` | `condition: numeric_state` with `above: 25` |
| `{{ is_state('x', 'on') and is_state('y', 'on') }}` | `condition: and` with state conditions |
| `{{ now().hour >= 9 }}` | `condition: time` with `after: "09:00:00"` |
| `{{ is_state('sun.sun', 'below_horizon') }}` | `condition: sun` with `after: sunset` |
| `wait_template: "{{ is_state(...) }}"` | `wait_for_trigger` with state trigger |

### Step 2 — Look for a built-in helper or Template Helper

Before creating a template sensor, verify whether a dedicated helper satisfies the requirement:

| Need | Helper to use |
|---|---|
| Sum/average of multiple sensors | `min_max` |
| Binary any-on/all-on logic | `group` helper |
| Rate of change | `derivative` |
| Threshold crossing | `threshold` |
| Consumption tracking | `utility_meter` |
| Time in a state | `history_stats` |
| Power → energy (integral) | `integration` (Riemann sum) |
| Noisy data smoothing | `filter` |
| Thermostat from switch + temp sensor | `generic_thermostat` |
| Switch exposed as light/cover/lock | `switch_as_x` |

If no dedicated helper covers the case → use a **Template Helper** created via UI (Settings → Devices & Services → Helpers → Create Helper → Template). **NEVER** write `template:` blocks in YAML unless explicitly requested.

### Step 3 — Select the correct automation mode

Do not accept the `single` default without evaluation. See Article V.

### Step 4 — Use entity_id, never device_id

`device_id` changes when a device is re-added. See Article VIII.

### Step 5 — Zigbee buttons/remotes

Special rules for ZHA and Zigbee2MQTT. See Article VIII, Zigbee section.

---

## Article II — Triggers

### 2.1 — Mandatory modern syntax

Always use plural syntax (HA 2024.10+):

```yaml
triggers:
  - trigger: state        # NOT "platform: state"
    entity_id: binary_sensor.motion
    to: "on"
```

### 2.2 — Trigger types and when to use them

**State trigger** — the primary trigger. For any entity state change.

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.motion
    to: "on"
    for:
      minutes: 5     # optional: minimum duration in state
```

**Numeric state trigger** — for numeric threshold crossing.

```yaml
triggers:
  - trigger: numeric_state
    entity_id: sensor.temperature
    above: 25
    for:
      minutes: 5
```

**Time trigger** — for fixed times or from input_datetime helper.

```yaml
triggers:
  - trigger: time
    at: input_datetime.morning_alarm   # prefer helper over hardcoded times
```

**Time pattern trigger** — for periodic execution.

```yaml
triggers:
  - trigger: time_pattern
    minutes: "/5"    # every 5 minutes
```

**Sun trigger** — for sunrise/sunset with offset.

```yaml
triggers:
  - trigger: sun
    event: sunset
    offset: "-00:30:00"
```

**Event trigger** — for HA events (ZHA buttons, custom events).

```yaml
triggers:
  - trigger: event
    event_type: zha_event
    event_data:
      device_ieee: "00:11:22:33:44:55:66:77"
      command: "toggle"
```

### 2.3 — Mandatory trigger ID for multi-trigger automations

Every trigger in a multi-trigger automation **must** have an `id:` to enable branching with `choose` or `condition: trigger`.

```yaml
triggers:
  - trigger: state
    entity_id: binary_sensor.motion
    to: "on"
    id: "motion_on"
  - trigger: state
    entity_id: binary_sensor.motion
    to: "off"
    for:
      minutes: 5
    id: "motion_off"
```

### 2.4 — Guard for mixed event/state triggers

In automations mixing event and non-event triggers, `trigger.event` is `LoggingUndefined` for non-event triggers. **Always** use `trigger.platform == 'event'` as a guard before accessing `trigger.event.data`:

```yaml
actions:
  - if:
      - "{{ trigger.platform == 'event' }}"
    then:
      - action: notify.mobile_app
        data:
          message: "{{ trigger.event.data.command }}"
```

### 2.5 — Presence/Person triggers (since 2026.5)

The `entered_home`/`left_home` device triggers and `is_home`/`is_not_home` conditions for Person/Device Tracker were **removed** in 2026.5. Use:

```yaml
# Trigger
triggers:
  - trigger: state
    entity_id: person.nicola
    to: "home"        # or "not_home"

# Condition
conditions:
  - condition: state
    entity_id: person.nicola
    state: "home"
```

---

## Article III — Conditions

### 3.1 — Always prefer native conditions

| Type | When to use |
|---|---|
| `condition: state` | Exact state comparison, attribute, duration |
| `condition: numeric_state` | Numeric comparison with `above`/`below` |
| `condition: time` | Time ranges, automatically handles midnight crossing |
| `condition: sun` | Before/after sunrise/sunset with offset |
| `condition: zone` | Presence in a zone |
| `condition: and/or/not` | Logical combination of conditions |
| `condition: trigger` | Branching by trigger ID |

### 3.2 — State condition: multi-state

```yaml
condition: state
entity_id: vacuum.robot
state:
  - "cleaning"
  - "returning"       # OR logic between states
```

### 3.3 — Numeric state condition: range

```yaml
condition: numeric_state
entity_id: sensor.battery
above: 20
below: 80
```

### 3.4 — Time condition: midnight handling

```yaml
condition: time
after: "22:00:00"
before: "06:00:00"    # HA handles crossing automatically
weekday:
  - mon
  - tue
  - wed
  - thu
  - fri
```

### 3.5 — Template condition: last resort only

If a template is necessary, use the shorthand syntax:

```yaml
conditions:
  - "{{ trigger.to_state.attributes.brightness > 100 }}"
```

---

## Article IV — Actions and Service Calls

### 4.1 — Mandatory structure with `target:`

```yaml
actions:
  - action: light.turn_on          # NOT "service:"
    target:
      entity_id: light.living_room
    data:
      brightness_pct: 80
      color_temp_kelvin: 3000      # NEVER color_temp (mireds), removed in 2026.3
```

### 4.2 — Multiple targets

```yaml
target:
  entity_id:
    - light.living_room
    - light.kitchen
  area_id: bedroom      # target by HA area
```

### 4.3 — Branching with if/then/else

For simple binary conditions:

```yaml
actions:
  - if:
      - condition: state
        entity_id: sun.sun
        state: "below_horizon"
    then:
      - action: light.turn_on
        target:
          entity_id: light.porch
    else:
      - action: light.turn_off
        target:
          entity_id: light.porch
```

### 4.4 — Branching with choose

For multiple branches (switch/case), typically paired with trigger IDs:

```yaml
actions:
  - choose:
      - conditions:
          - condition: trigger
            id: "morning"
        sequence:
          - action: scene.turn_on
            target:
              entity_id: scene.morning
      - conditions:
          - condition: trigger
            id: "evening"
        sequence:
          - action: scene.turn_on
            target:
              entity_id: scene.evening
    default:
      - action: light.turn_off
        target:
          area_id: living_room
```

### 4.5 — Wait for trigger (NEVER wait_template)

```yaml
actions:
  - wait_for_trigger:
      - trigger: state
        entity_id: binary_sensor.door
        to: "off"
    timeout:
      minutes: 5
    continue_on_timeout: true
  - if:
      - "{{ not wait.completed }}"
    then:
      - action: notify.mobile_app
        data:
          message: "Door still open after 5 minutes!"
```

**Semantic warning:** `wait_for_trigger` waits for a state *change*; `wait_template` checks the *current* state. If the target state is already true at wait start, `wait_for_trigger` blocks indefinitely, `wait_template` returns immediately. Evaluate semantics carefully before conversion.

### 4.6 — Repeat

```yaml
# Count
- repeat:
    count: 3
    sequence:
      - action: light.toggle
        target:
          entity_id: light.bedroom

# While
- repeat:
    while:
      - condition: state
        entity_id: binary_sensor.door
        state: "on"
    sequence:
      - delay:
          minutes: 5

# For each
- repeat:
    for_each:
      - "light.kitchen"
      - "light.bedroom"
    sequence:
      - action: light.turn_off
        target:
          entity_id: "{{ repeat.item }}"
```

`repeat.index` is 1-based. `repeat.item` is available in `for_each`.

### 4.7 — Response data

For services that return data:

```yaml
actions:
  - action: weather.get_forecasts
    target:
      entity_id: weather.home
    data:
      type: hourly
    response_variable: forecast
  - action: notify.mobile_app
    data:
      message: "Tomorrow's high: {{ forecast['weather.home'].forecast[0].temperature }}°C"
```

### 4.8 — Continue on error

Use sparingly, only for non-critical actions:

```yaml
actions:
  - action: light.turn_on
    target:
      entity_id: light.patio
    continue_on_error: true     # automation proceeds even if this fails
```

---

## Article V — Automation Modes

It is **forbidden** to accept the `single` default without explicit scenario evaluation.

| Scenario | Mode | Rationale |
|---|---|---|
| Motion light with timeout | `restart` | Re-trigger must reset the timer |
| Sequential processing (locks, garage) | `queued` | Requests must be processed in order |
| Independent per-entity actions | `parallel` | Each instance operates on a different entity |
| One-shot notifications, non-overlapping actions | `single` | Default appropriate only here |

### 5.1 — Silent max_exceeded

For automations where trigger rejection is expected and should not clutter logs:

```yaml
mode: single
max_exceeded: silent
```

### 5.2 — max for queued and parallel

```yaml
mode: queued
max: 5       # maximum queue size

mode: parallel
max: 10      # maximum simultaneous executions
```

---

## Article VI — Helpers and Sensors

### 6.1 — Mandatory selection hierarchy

1. **Dedicated helper** (min_max, threshold, derivative, utility_meter, filter, etc.)
2. **Template Helper** (created via UI or config flow API)
3. **Template YAML** — only if explicitly requested or if no other method is available

### 6.2 — Primary helpers

**min_max** — numeric aggregation (min, max, mean, median, sum, last).
Replaces: template sensor doing averages or sums.

**threshold** — binary sensor from threshold with hysteresis.
Replaces: template binary sensor with `float > N`.

**derivative** — rate of change over time.
Replaces: template calculating delta manually.

**utility_meter** — consumption tracking with periodic resets.
Replaces: counters with reset automation.

**history_stats** — time spent in a state.
Replaces: template tracking timestamps.

**integration** (Riemann sum) — power to energy.
Replaces: template approximating integral.

**statistics** — statistical analysis over time for a single sensor.
Replaces: template tracking history.

**filter** — smoothing, outlier rejection, throttling.
Replaces: automations with delays for filtering.

**generic_thermostat** — thermostat from switch + temperature sensor.
Replaces: automation with hysteresis logic.

**generic_hygrostat** — humidifier/dehumidifier control.
Replaces: automation with humidity hysteresis logic.

**switch_as_x** — exposes a switch as light/cover/lock/fan/siren/valve. UI-only, no YAML equivalent.
Replaces: template light/cover/lock wrapping a switch.

**group** — any-on/all-on for binary sensor, or domain grouping.
Replaces: template binary sensor with OR/AND logic.

**random** — random values (numeric sensor or boolean binary sensor).
Replaces: template with `range() | random`.

**counter** — event counting.
Replaces: input_number + increment automation.

**timer** — countdown with start/finish/cancel events.
Replaces: delay + input_datetime.

**schedule** — weekly schedule with time slots.
Replaces: template with weekday checks.

**tod** (Time of Day) — binary sensor active in a time range.
Replaces: template with time checks.

### 6.3 — Input helpers for persistent state

| Helper | Use |
|---|---|
| `input_boolean` | User toggle, state flag |
| `input_number` | Adjustable numeric value |
| `input_select` | Selection from option list |
| `input_text` | Free text |
| `input_datetime` | Configurable date/time |
| `input_button` | Press event (trigger without state) |

---

## Article VII — Templates: When and How

### 7.1 — Legitimate cases for templates

Templates are the correct choice **only** in these cases:

1. **Dynamic data in service calls** — calculated brightness, personalized messages
2. **Dynamic notification messages** — including trigger context
3. **Raw data processing** — MQTT, REST, command_line with JSON/text data
4. **Trigger context access** — `trigger.to_state`, `trigger.entity_id`
5. **Complex string formatting** — formatted uptime, human-readable lists
6. **Attribute extraction** — creating sensors from entity attributes
7. **Complex conditional state** — dependent on multiple factors not expressible natively
8. **Entity iteration** — counting open windows, dynamic lists
9. **Date/time calculations** — time differences, countdowns

### 7.2 — Mandatory rules for template sensors

**unique_id** — every template sensor **must** have a `unique_id`.

**availability** — every template sensor **must** define `availability` to prevent `unknown` states:

```yaml
template:
  - sensor:
      - name: "Safe Sensor"
        unique_id: safe_sensor
        availability: >
          {{ has_value('sensor.source_a') and has_value('sensor.source_b') }}
        state: >
          {{ states('sensor.source_a') | float + states('sensor.source_b') | float }}
```

**device_class and unit_of_measurement** — always specify for numeric sensors.

**state_class** — specify `measurement`, `total`, or `total_increasing` if long-term statistics are needed. Without `state_class` HA records no long-term statistics. Note: `state_class` alone is not sufficient for Energy Dashboard visibility; `device_class: energy` (or `power`, `gas`, etc.) is also required.

### 7.3 — Trigger-based templates for efficiency

For complex templates, use trigger-based to reduce load:

```yaml
template:
  - triggers:
      - trigger: state
        entity_id:
          - sensor.temp_bedroom
          - sensor.temp_living
    sensor:
      - name: "Average Temperature"
        state: >
          {% set temps = [
            states('sensor.temp_bedroom') | float(0),
            states('sensor.temp_living') | float(0)
          ] %}
          {{ (temps | sum / temps | count) | round(1) }}
        unit_of_measurement: "°C"
        state_class: measurement
```

### 7.4 — Block consolidation

State-based sensors of the same type go in **a single block**. Trigger-based blocks must be separate (each has its own trigger context).

### 7.5 — Safe state access

```yaml
# CORRECT — returns 'unknown' if entity doesn't exist
{{ states('sensor.temperature') }}

# FORBIDDEN — errors if entity doesn't exist
{{ states.sensor.temperature.state }}
```

### 7.6 — Safe numeric conversion

```yaml
# CORRECT — default value if conversion fails
{{ states('sensor.temperature') | float(0) }}

# FORBIDDEN — errors if state is 'unavailable' or 'unknown'
{{ states('sensor.temperature') | float }}
```

### 7.7 — State validity check

```yaml
{% if has_value('sensor.temperature') %}
  {{ states('sensor.temperature') }}°C
{% else %}
  Unavailable
{% endif %}
```

### 7.8 — Attribute access with default

```yaml
{{ state_attr('light.bedroom', 'brightness') | default(0) }}
```

### 7.9 — Modern functions (2026.4+)

- `entity_name('entity_id')` — display name; prefer over `friendly_name` attribute
- `state_attr_translated('entity_id', 'attr')` — translated attribute value

---

## Article VIII — Device Identification

### 8.1 — entity_id mandatory

`device_id` is an HA internal identifier that **changes** when a device is re-added (Zigbee mesh repair, integration re-setup, hardware replacement). **Always** use `entity_id`.

```yaml
# FORBIDDEN
triggers:
  - trigger: device
    device_id: abc123def456
    domain: binary_sensor
    type: motion

# CORRECT
triggers:
  - trigger: state
    entity_id: binary_sensor.hallway_motion
    to: "on"
```

### 8.2 — Permitted exceptions

1. **Zigbee2MQTT device triggers** — autodiscovered, managed by Z2M
2. **Temporary automations** — quick tests to be deleted
3. **ZHA buttons** — use `event` trigger with `device_ieee` (persistent)

### 8.3 — ZHA buttons/remotes

```yaml
triggers:
  - trigger: event
    event_type: zha_event
    event_data:
      device_ieee: "00:15:8d:00:07:26:f2:8a"    # persistent
      command: "toggle"
```

### 8.4 — Zigbee2MQTT buttons

```yaml
# Option 1: device trigger (autodiscovered, acceptable)
triggers:
  - trigger: device
    device_id: abc123def456
    domain: mqtt
    type: action
    subtype: single

# Option 2: MQTT topic trigger (more explicit)
triggers:
  - trigger: mqtt
    topic: "zigbee2mqtt/Bedroom Button/action"
    payload: "single"
```

### 8.5 — Target structure

| Type | Stability | Use |
|---|---|---|
| `entity_id` | ✅ Stable | Always preferred |
| `area_id` | ✅ Stable | For all entities in a room |
| `device_id` | ❌ Unstable | Never, except Z2M exceptions |

### 8.6 — Deprecated/removed parameters

- `color_temp` (mireds) → **removed in 2026.3**. Use `color_temp_kelvin`.
- `entity_id` inside `data:` → **deprecated**. Use `target:`.

---

## Article IX — Safe Refactoring

### 9.1 — Mandatory universal workflow

Every change to existing configuration **must** follow these steps:

**Step 1 — Identify the full scope:**
- What changes? (entity ID, automation structure, sensor type, trigger semantics)
- Which sibling entities share the same device? (battery, update, diagnostics)
- Rename one or all device entities?

**Step 2 — Search ALL consumers:**
Search **every** component type that references entity IDs:

| Component | How to search |
|---|---|
| Automations | HA API or grep `automations.yaml` |
| Dashboards | HA API or grep `.storage/lovelace*` |
| Scripts | grep `scripts.yaml` |
| Scenes | grep `scenes.yaml` |
| Config-Entry groups | `GET /api/config/config_entries/entry?type=config&domain=group` |
| Config-Entry integrations | `GET /api/config/config_entries/entry` — scan `data` and `options` |
| Other | AppDaemon, Node-RED, Pyscript, custom integrations |

**Step 3 — Execute the change.**

**Step 4 — Update every consumer** from the Step 2 checklist.

**Step 5 — Verify:**
- Search for the OLD identifier: expect zero results
- Search for the NEW identifier: confirm all references
- If stale references remain that cannot be updated → restore the old ID and report

### 9.2 — Entity rename: mandatory siblings

Rename all sibling entities of the same device for consistency:

| Domain | Old | New |
|---|---|---|
| switch | `switch.shellyplug_s_a1b2c3` | `switch.office_heater` |
| sensor | `sensor.shellyplug_s_a1b2c3_energy` | `sensor.office_heater_energy` |
| update | `update.shellyplug_s_a1b2c3` | `update.office_heater` |

### 9.3 — Config-Entry groups

Registry renames do **not** automatically update UI group members. After rename:

1. Initiate Options Flow: `POST /api/config/config_entries/options/flow {"handler": "<entry_id>"}`
2. Read current members from `suggested_value`
3. Submit updated list, preserving `hide_members` and (if supported) `all`
4. Verify with a new Options Flow

### 9.4 — Config-Entry data (blind spot)

Integrations that store entity_id in Config Entry (`data` or `options`):

| Integration | Field | Stored entities |
|---|---|---|
| Generic Thermostat | `options` | `heater`, `target_sensor` |
| Generic Hygrostat | `options` | `humidifier`, `target_sensor` |
| Threshold Helper | `options` | `entity_id` |
| Min/Max Helper | `options` | `entity_ids` |
| Better Thermostat | `data` | `temperature_sensor`, `humidity_sensor`, etc. |

Patch **before** HA restart. For `options`: use Options Flow. For `data`: no API fix path — document the limitation.

### 9.5 — Storage-mode dashboards

Registry renames do **not** update `.storage/lovelace.*` dashboards. Fix via WebSocket:

1. Read: `{"type": "lovelace/config", "url_path": "<path>"}` (use `null` for default dashboard)
2. Replace entity IDs with JSON-aware function (not string replace on dump)
3. Save: `{"type": "lovelace/config/save", "url_path": "<path>", "config": new_config}`

Also search in `views[n].badges` and `views[n].header.card` (sections view, 2025.3+).

---

## Article X — YAML-Only Integrations

### 10.1 — When it applies

Only for integrations **without** a config flow and without REST/WebSocket API for creation:

| Integration | Post-edit action |
|---|---|
| `template` (trigger-based or multi-entity) | `template.reload` |
| `command_line` | `command_line.reload` |
| `rest` | `rest.reload` |
| `shell_command` | `shell_command.reload` |
| `mqtt` (platform-based) | `mqtt.reload` |
| `group` (YAML-defined) | `group.reload` |
| `sensor`/`binary_sensor` (platform-style) | `homeassistant.restart` |

### 10.2 — What is NOT YAML-only

- Automations, scripts, scenes → use config API
- `.storage/` → use REST/WebSocket API
- `input_*` helpers → use config flow UI
- UI groups → use config flow UI
- Config-flow notify (Mobile App, Telegram) → config flow

### 10.3 — Managed YAML editing

For every YAML modification:

1. **Backup** the file before modification
2. **Validate** YAML syntax
3. **check_config** before reload/restart
4. **Confirm** with the user before `homeassistant.restart`

---

## Article XI — Dashboard Configuration

### 11.1 — Dashboard structure

```json
{
  "title": "My Home",
  "icon": "mdi:home",
  "config": {
    "views": [
      {
        "title": "Overview",
        "path": "home",
        "type": "sections",
        "max_columns": 4,
        "sections": [
          {"title": "Climate", "cards": [...]},
          {"title": "Lights", "cards": [...]}
        ]
      }
    ]
  }
}
```

### 11.2 — url_path rules

- New dashboards **must** contain a hyphen: `my-dashboard` (not `mydashboard`)
- Use `lovelace` to target the built-in default dashboard
- `dashboard_id` is the internal identifier (returned on create, used for update/delete)
- `url_path` is the URL identifier (user-facing, used in browser URLs)

### 11.3 — View types

| Type | Use for | Recommendation |
|---|---|---|
| `sections` | Most dashboards | **RECOMMENDED** — grid-based, responsive |
| `panel` | Full-screen single cards (maps, cameras, iframes) | Specific use cases |
| `sidebar` | Two-column layouts with primary/secondary content | Specific use cases |
| `masonry` | Legacy — auto-arranges cards | **AVOID** for new dashboards |

### 11.4 — Mandatory: sections view type for new dashboards

All new dashboards **must** use the `sections` view type unless there is a specific, documented need for `panel` or `sidebar`. The `masonry` view type is **forbidden** for new dashboards.

### 11.5 — View configuration

```json
{
  "title": "View Name",
  "path": "unique-path",
  "type": "sections",
  "icon": "mdi:icon",
  "max_columns": 4,
  "sections": [...],
  "subview": false,
  "badges": ["sensor.entity_id"],
  "background": {"image": "url(/local/background.jpg)", "opacity": 0.3}
}
```

### 11.6 — Multi-view architecture

- Create **multiple views** with navigation paths — avoid single-view endless scrolling
- Use **area cards** with navigation for hierarchical organization
- Use **shortcut** cards (2026.5+) or `button` cards with `tap_action: navigate` for view navigation
- Each view should have a descriptive `path`, `title`, and `icon`

### 11.7 — Sections layout

Each section is a named group of cards within a view:

```json
{
  "title": "Living Room",
  "cards": [
    {"type": "tile", "entity": "light.living_room_ceiling"},
    {"type": "tile", "entity": "climate.living_room"}
  ]
}
```

Use sections to group cards by room, function, or logical category.

### 11.8 — Badges

Badges are per-view summary indicators shown at the top. They are siblings of the cards array, **not** children — any card-focused search will miss them:

```json
{
  "badges": ["person.nicola", "sensor.temperature_outside", "alarm_control_panel.home"]
}
```

### 11.9 — View header (sections view, 2025.3+)

The view header accepts a Markdown card that supports Jinja2 templates and may contain entity references. It is a sibling of the cards array and is **not** reachable via card-focused search. Always search the full dashboard config during refactoring.

### 11.10 — Background

```json
{
  "background": {
    "image": "url(/local/background.jpg)",
    "opacity": 0.3
  }
}
```

### 11.11 — Section background colors (2026.4+)

Sections support custom `background_color` with adjustable opacity for visual grouping.

### 11.12 — Actions configuration

```json
{
  "tap_action": {"action": "toggle"},
  "hold_action": {"action": "more-info"},
  "double_tap_action": {"action": "navigate", "navigation_path": "/lovelace/lights"}
}
```

Available action types: `toggle`, `call-service`, `more-info`, `navigate`, `url`, `none`.

### 11.13 — Visibility conditions

Cards and sections can be conditionally shown:

```json
{
  "visibility": [
    {"condition": "user", "users": ["user_id_hex"]},
    {"condition": "state", "entity": "sun.sun", "state": "above_horizon"}
  ]
}
```

### 11.14 — Dashboard management: API over file editing

- **Never** edit `.storage/` files directly
- Use Lovelace WebSocket API for programmatic modifications
- UI-managed dashboards are preferred over YAML-mode dashboards
- Use `lovelace/dashboards/list` to enumerate all dashboards
- Use `lovelace/config` / `lovelace/config/save` for read/write

### 11.15 — Recent dashboard features

| Feature | Version | Details |
|---|---|---|
| Distribution card | 2026.2 | Proportional horizontal bars across multiple entities |
| Section background colors | 2026.4 | Custom `background_color` with adjustable opacity |
| Card favorites | 2026.4 | Light color favorites and cover position favorites on tile/light cards |
| Auto-height cards | 2026.4 | Cards auto-adjust height based on content via layout editor |

### 11.16 — Visual iteration workflow

For iterative dashboard design with visual feedback, use a browser automation MCP server (Playwright, Puppeteer):

1. Create/update dashboard via HA config API
2. Navigate browser to dashboard URL
3. Take screenshot to see current layout
4. Analyze for issues (spacing, alignment, colors)
5. Adjust configuration and repeat

### 11.17 — Dashboard entity reference locations

When renaming entities, search **all** of these locations in dashboard config:

- `entity:` field in cards
- `tap_action` and `hold_action` targets
- Conditional card conditions
- Template card Jinja2 blocks
- `views[n].badges`
- `views[n].header.card` (sections view, 2025.3+)
- `visibility` conditions

---

## Article XII — Lovelace Card Writing

### 12.1 — Card selection hierarchy

1. **Built-in card** — always check first if an HA built-in card satisfies the need
2. **HACS community card** — check HACS for popular, maintained cards
3. **Custom card** — write a custom JavaScript card only as last resort

### 12.2 — Default card type: tile

The `tile` card is the **modern default** for most entities. It replaces the legacy `entity`, `light`, `thermostat`, and `climate` cards.

```json
{
  "type": "tile",
  "entity": "climate.bedroom",
  "name": "Master Bedroom",
  "icon": "mdi:thermostat",
  "features": [
    {"type": "target-temperature"},
    {"type": "climate-hvac-modes", "style": "dropdown"}
  ],
  "tap_action": {"action": "more-info"}
}
```

### 12.3 — Built-in card categories

| Category | Cards | Use for |
|---|---|---|
| **Modern primary** | `tile`, `area`, `button`, `grid` | Day-to-day entity control |
| **Container** | `vertical-stack`, `horizontal-stack`, `grid` | Layout composition |
| **Logic** | `conditional`, `entity-filter` | Conditional display |
| **Display** | `sensor`, `history-graph`, `statistics-graph`, `gauge`, `energy`, `calendar`, `distribution` | Data visualization |
| **Navigation** | `shortcut` (2026.5+), `button` with `tap_action: navigate` | View navigation |
| **Rich content** | `markdown`, `iframe`, `picture-elements`, `map` | Custom content |
| **Legacy control** | `entity`, `entities`, `light`, `thermostat` | **AVOID** — use `tile` instead |

### 12.4 — Card selection quick guide

| Need | Card to use |
|---|---|
| Control any entity | `tile` |
| Layout multiple cards in columns | `grid` |
| Navigation button or Assist launcher | `shortcut` (2026.5+) or `button` |
| Room overview with controls | `area` |
| Historical data graph | `history-graph` or `statistics-graph` |
| Sensor value display | `sensor` or `gauge` |
| Proportional data across entities | `distribution` |
| Show/hide cards conditionally | `conditional` |
| Embed external page | `iframe` |
| Rich text / instructions | `markdown` |
| Camera or image with overlays | `picture-elements` |

### 12.5 — Features (tile card controls)

Quick controls available on tile, area, humidifier, and thermostat cards:

| Domain | Feature types |
|---|---|
| Climate | `climate-hvac-modes`, `climate-fan-modes`, `climate-preset-modes`, `target-temperature` |
| Light | `light-brightness`, `light-color-temp` |
| Cover | `cover-open-close`, `cover-position`, `cover-tilt` |
| Fan | `fan-speed`, `fan-direction`, `fan-oscillate` |
| Media | `media-player-playback`, `media-player-volume-slider` |
| Valve | `valve-open-close`, `valve-position` |
| Other | `toggle`, `button`, `alarm-modes`, `lock-commands`, `numeric-input`, `datetime-picker` |

Feature `style` options: `"dropdown"` or `"icons"`.

### 12.6 — Tile card extras (2025.9+)

- **Trend graph**: 24-hour history sparkline for numeric entities
- **Bar gauge**: Percentage-based bar display for numeric entities
- **Action buttons**: Run automations/scripts directly from tile cards

### 12.7 — Grid card for multi-column layouts

```json
{
  "type": "grid",
  "columns": 3,
  "square": false,
  "cards": [
    {"type": "tile", "entity": "light.kitchen"},
    {"type": "tile", "entity": "light.dining"},
    {"type": "tile", "entity": "light.hallway"}
  ]
}
```

Always set `"square": false` unless explicitly designing square-ratio cards.

### 12.8 — Conditional card

```json
{
  "type": "conditional",
  "conditions": [
    {"condition": "state", "entity": "binary_sensor.guest_mode", "state": "on"}
  ],
  "card": {
    "type": "tile",
    "entity": "light.guest_room"
  }
}
```

### 12.9 — Custom card development

Only write custom cards when no built-in or HACS card satisfies the requirement.

#### Minimal custom card structure

```javascript
class MyCard extends HTMLElement {
  setConfig(config) {
    if (!config.entity) throw new Error("Please define an entity");
    this.config = config;
  }

  set hass(hass) {
    if (!this.content) {
      this.innerHTML = `
        <ha-card header="${this.config.title || 'My Card'}">
          <div class="card-content"></div>
        </ha-card>`;
      this.content = this.querySelector(".card-content");
    }
    const state = hass.states[this.config.entity];
    this.content.innerHTML = state
      ? `State: ${state.state}`
      : "Entity not found";
  }

  getCardSize() { return 2; }
}

customElements.define("my-card", MyCard);
window.customCards = window.customCards || [];
window.customCards.push({
  type: "my-card",
  name: "My Card",
  description: "A custom card"
});
```

#### Mandatory custom card requirements

1. **`setConfig(config)`** — must validate required config properties and throw descriptive errors
2. **`set hass(hass)`** — must handle missing entities gracefully (display "Entity not found", not crash)
3. **`getCardSize()`** — must return a reasonable integer height estimate
4. **`customElements.define()`** — must register with a unique element name
5. **`window.customCards.push()`** — must register in the card picker with name and description
6. **Shadow DOM** — use `this.attachShadow({ mode: "open" })` for style isolation in complex cards
7. **No global CSS pollution** — scope all styles inside the shadow root or `<ha-card>` wrapper

#### Custom card usage

```json
{"type": "custom:my-card", "entity": "sensor.temperature"}
```

#### Hosting and registration

1. Write the JavaScript card class
2. Register as dashboard resource via HA REST API (`/api/config/lovelace/resources`) with `resource_type: "module"`
3. Use in dashboard config with the `custom:` prefix
4. Size limit for inline resources: ~24KB source code — use HACS or `/config/www/` for larger cards

### 12.10 — CSS styling

#### Theme variable overrides

```css
:root {
  --primary-color: #03a9f4;
  --ha-card-background: rgba(26, 26, 46, 0.9);
  --ha-card-border-radius: 16px;
  --ha-card-box-shadow: 0 4px 20px rgba(0, 0, 0, 0.3);
}
```

#### card-mod (per-card styling, requires HACS)

```yaml
type: entities
card_mod:
  style: |
    ha-card {
      --ha-card-background: teal;
      color: var(--primary-color);
    }
entities:
  - light.bed_light
```

### 12.11 — HACS card management

| Use case | Solution |
|---|---|
| Popular community card | HACS — search and install |
| Small custom styling | Inline CSS — register via HA dashboard resource API |
| One-off custom card | Inline module — register via HA dashboard resource API |
| Large/complex card | HACS or filesystem (`/config/www/`) |

#### Popular HACS cards

- **mushroom** — Modern, clean card collection
- **button-card** — Highly customizable buttons
- **mini-graph-card** — Compact graphs
- **card-mod** — CSS styling for any card
- **layout-card** — Advanced layout control
- **apexcharts-card** — Professional charts

### 12.12 — Card anti-patterns

| Anti-pattern | Use instead |
|---|---|
| Using `entities` card for single-entity control | `tile` card |
| Using `light` card | `tile` card with `light-brightness` feature |
| Using `thermostat` card | `tile` card with `target-temperature` feature |
| Excessive vertical/horizontal stack nesting | `grid` card with `columns` |
| All entities in one giant `entities` card | Multiple tile cards in grid layout within sections |
| Masonry view for new dashboards | `sections` view type |
| Single-view dashboard with endless scroll | Multiple views with navigation |
| Hardcoding entity IDs without validation in custom cards | Validate in `setConfig()`, handle missing in `set hass()` |
| Global CSS without scoping in custom cards | Shadow DOM with scoped styles |
| Inline resources exceeding ~24KB | HACS or filesystem hosting |

### 12.13 — Complete dashboard example

```json
{
  "views": [
    {
      "title": "Overview",
      "path": "home",
      "type": "sections",
      "max_columns": 4,
      "badges": ["person.nicola"],
      "sections": [
        {
          "title": "Quick Actions",
          "cards": [{
            "type": "grid",
            "columns": 4,
            "square": false,
            "cards": [
              {"type": "button", "name": "Lights", "icon": "mdi:lightbulb",
               "tap_action": {"action": "navigate", "navigation_path": "/lovelace/lights"}},
              {"type": "button", "name": "Climate", "icon": "mdi:thermostat",
               "tap_action": {"action": "navigate", "navigation_path": "/lovelace/climate"}},
              {"type": "button", "name": "Security", "icon": "mdi:shield-home",
               "tap_action": {"action": "navigate", "navigation_path": "/lovelace/security"}},
              {"type": "button", "name": "Energy", "icon": "mdi:lightning-bolt",
               "tap_action": {"action": "navigate", "navigation_path": "/lovelace/energy"}}
            ]
          }]
        },
        {
          "title": "Favorites",
          "cards": [{
            "type": "grid",
            "columns": 3,
            "square": false,
            "cards": [
              {"type": "tile", "entity": "light.living_room",
               "features": [{"type": "light-brightness"}]},
              {"type": "tile", "entity": "climate.bedroom",
               "features": [{"type": "target-temperature"}]},
              {"type": "tile", "entity": "lock.front_door"}
            ]
          }]
        }
      ]
    },
    {
      "title": "Lights",
      "path": "lights",
      "type": "sections",
      "icon": "mdi:lightbulb",
      "max_columns": 3,
      "sections": [
        {
          "title": "Living Room",
          "cards": [{
            "type": "grid",
            "columns": 3,
            "cards": [
              {"type": "tile", "entity": "light.overhead",
               "features": [{"type": "light-brightness"}]},
              {"type": "tile", "entity": "light.lamp",
               "features": [{"type": "light-brightness"}]},
              {"type": "tile", "entity": "light.accent",
               "features": [{"type": "light-color-temp"}]}
            ]
          }]
        }
      ]
    }
  ]
}
```

---

## Article XIII — Prohibited Anti-Patterns

Every anti-pattern listed constitutes a **violation** of this constitution.

| Anti-pattern | Use instead | Rationale |
|---|---|---|
| `condition: template` with `float > 25` | `condition: numeric_state` | Validated at load, not runtime |
| `wait_template: "{{ is_state(...) }}"` | `wait_for_trigger` with state trigger | Event-driven, not polling |
| `device_id` in triggers | `entity_id` (or `device_ieee` for ZHA) | device_id changes on re-add |
| `mode: single` for motion lights | `mode: restart` | Re-trigger must reset the timer |
| `enabled: false` as top-level key | `automation.turn_off` (temp) or registry disable (perm) | Invalid key, schema rejection |
| Template sensor for sum/average | `min_max` helper | Declarative, handles unavailable |
| Template binary sensor with threshold | `threshold` helper | Built-in hysteresis support |
| Renaming entity IDs without impact analysis | Article IX workflow | Silently breaks dashboards, scripts, scenes |
| `template:` sensor in YAML | Template Helper (UI/config flow) | Requires file edit and reload |
| Editing `.storage/` directly | REST/WebSocket API | Bypasses validation, corruption risk |
| Raw YAML for automations/scripts/scenes | Config API | Validation, no syntax errors |
| `entity_id` inside `data:` | `target:` | Deprecated |
| `color_temp` (mireds) | `color_temp_kelvin` | Removed in 2026.3 |
| `entered_home`/`left_home` device trigger | `state` trigger with `to: home`/`not_home` | Removed in 2026.5 |
| `vacuum.send_command` with vendor room ID | `vacuum.clean_area` with `area_id` | Uses native HA areas |
| Generating YAML snippets for automations | Config API | Automatic validation |
| Telling user to edit `configuration.yaml` for integrations | Direct to Settings → Devices & Services | Most integrations are UI-configured |
| Referring to HA "add-ons" | Use the term "Apps" | Renamed in 2026.2 |
| `self.turn_on()`/`self.get_state()` in AppDaemon `__init__()` | Register in `initialize()` | Plugin connection not established in `__init__` |
| `run_in` without cancel timer in AppDaemon | `cancel_timer(self._handle)` before each `run_in` | Timers stack |
| Persistent state in AppDaemon instance variables | `input_number`/`input_boolean`/`input_text` | Reset on reload/restart |
| Hardcoded entity IDs in AppDaemon class body | Pass via `self.args` in `apps.yaml` | Prevents reuse |
| Legacy `entities`/`light`/`thermostat` cards | `tile` card | Modern, feature-rich |
| `masonry` view for new dashboards | `sections` view | More control, responsive |
| Single-view endless scroll dashboard | Multiple views with navigation | Usability |
| Unscoped CSS in custom cards | Shadow DOM | Prevents global pollution |

---

## Article XIV — YAML Style Conventions

### 14.1 — Modern syntax

- `triggers:` (plural, not singular `trigger:`)
- `actions:` (plural, not singular `action:`)
- `conditions:` (plural)
- `action:` for service calls (not `service:`)
- `trigger:` as type inside `triggers:` (not `platform:`)

### 14.2 — Strings

- States as strings: `"on"`, `"off"`, `"home"`, `"not_home"` — never bare YAML booleans
- Use `>` for multiline templates (folded scalar)
- Use `|` for text that must preserve newlines

### 14.3 — Comments

- Every automation must have a descriptive `alias:`
- Every complex block must have an explanatory comment

### 14.4 — Indentation

- 2 spaces per level
- No tabs
- Lists aligned with parent

---

## Article XV — Naming Conventions

### 15.1 — Entity IDs

- Format: `domain.location_device` or `domain.location_function`
- Examples: `light.living_room_ceiling`, `sensor.bedroom_temperature`, `binary_sensor.front_door_contact`
- Language: English for entity IDs (interoperability)
- Friendly name: user's preferred language

### 15.2 — Automations

- `alias:` descriptive phrase explaining purpose, not implementation
- `id:` unique, snake_case format

### 15.3 — Helpers

- Prefix by type: `input_boolean.flag_`, `input_number.threshold_`, `input_select.mode_`
- Descriptive name of function, not device

### 15.4 — Trigger IDs

- snake_case, descriptive of the event
- Examples: `motion_on`, `motion_off`, `door_opened`, `sunrise`

---

## Article XVI — Security and Validation

### 16.1 — Disabling automations

**Method 1 — Temporary:** `automation.turn_off` (state `off`, remains in state machine).
**Method 2 — Permanent:** Registry disable via UI (removed from state machine).

Do not use `enabled: false` in YAML — invalid key.

### 16.2 — Pre-deploy validation

- Every automation created via API is automatically validated
- Every YAML modification must pass `check_config`
- Confirm with the user before restart

### 16.3 — Error handling in templates

- Every numeric conversion with default: `| float(0)`, `| int(-1)`
- Every attribute access with default: `| default(value)`
- `has_value()` before operations on potentially unavailable states

### 16.4 — Backup

- Never overwrite configuration without prior backup
- Document every modification performed

---

## Article XVII — Integration Quality Scale: Path to Platinum

The Home Assistant Integration Quality Scale (IQS), introduced in November 2024, defines four cumulative tiers — 🥉 Bronze, 🥈 Silver, 🥇 Gold, 🏆 Platinum — each with concrete rules an integration must satisfy. Every tier includes all rules from the tiers below it. This article codifies the full rule set and provides implementation guidance for reaching Platinum.

### 17.1 — Tier overview

| Tier | Purpose | Key characteristic |
|---|---|---|
| 🥉 Bronze | Baseline standard, mandatory for all new integrations | Minimum code quality, UI setup, basic docs, basic tests |
| 🥈 Silver | Reliability and robustness | Error recovery, reauthentication, active code owner, 95%+ test coverage |
| 🥇 Gold | Best-in-class user experience | Discovery, diagnostics, translations, full docs, 100% test coverage, reconfiguration |
| 🏆 Platinum | Technical excellence | Fully async, strict typing, efficient data handling, injected websession |

### 17.2 — 🥉 Bronze tier rules (mandatory baseline)

Every new integration **must** satisfy all Bronze rules before submission. Bronze is **not** optional.

**B-01 config-flow** — Integration must be configurable via the UI (config flow). YAML-only setup is forbidden for new integrations.

**B-02 test-before-configure** — The config flow must test the connection to the device/service before completing setup. Do not save a config entry that cannot be verified.

**B-03 test-before-setup** — During `async_setup_entry()`, verify that the integration can actually connect. Raise `ConfigEntryNotReady` if not.

**B-04 unique-config-entry** — Prevent the same device or service from being set up twice. Use a unique identifier (serial number, MAC, account ID) as the config entry unique_id.

**B-05 entity-unique-id** — Every entity **must** have a stable, unique ID. Without it, entities cannot be customized via the UI, renamed, or tracked in the entity registry.

**B-06 has-entity-name** — All entities **must** set `has_entity_name = True` and use the `translation_key` or `name` property for the entity name. This ensures proper device→entity name composition (e.g., "Living Room Thermostat Temperature" instead of just "Temperature").

**B-07 runtime-data** — Use `ConfigEntry.runtime_data` (typed with a dataclass or NamedTuple) to store runtime data (coordinators, API clients). Do not use `hass.data[DOMAIN]` dictionaries.

**B-08 entity-event-setup** — Subscribe to entity events (e.g., coordinator listeners, push callbacks) in `async_added_to_hass()` and unsubscribe in `async_will_remove_from_hass()`. Never in `__init__()`.

**B-09 action-setup** — Register service actions in `async_setup()` or `async_setup_entry()`, not in entity constructors or platform setup.

**B-10 appropriate-polling** — If the integration polls, set an appropriate `SCAN_INTERVAL` or coordinator `update_interval`. Too frequent wastes resources; too infrequent makes the integration feel unresponsive. Document the chosen interval and rationale.

**B-11 common-modules** — Place shared code (API client, data models, coordinator) in common modules (`coordinator.py`, `api.py`, `const.py`), not duplicated across platform files.

**B-12 dependency-transparency** — All third-party dependencies must be declared in `manifest.json` under `requirements`. Do not import undeclared packages.

**B-13 config-flow-test-coverage** — Full test coverage for the config flow, including all user steps, error paths, abort conditions, and edge cases.

**B-14 brands** — Branding assets (logo, icon) must be available in the `homeassistant/brands` repository.

**B-15 docs-high-level-description** — Documentation must include a high-level description of the brand, product, or service.

**B-16 docs-installation-instructions** — Step-by-step installation instructions, including prerequisites.

**B-17 docs-removal-instructions** — Instructions for removing the integration.

**B-18 docs-actions** — Documentation of all service actions the integration provides.

### 17.3 — 🥈 Silver tier rules (reliability)

Silver ensures the integration handles real-world failure gracefully and has sustained maintainership.

**S-01 integration-owner** — At least one active code owner listed in `CODEOWNERS`. An integration without an active owner will be downgraded to Bronze regardless of other compliance.

**S-02 config-entry-unloading** — Support `async_unload_entry()` for clean unloading. Cancel all listeners, close connections, remove registered services. This enables integration reloading without HA restart.

**S-03 entity-unavailable** — Mark entities as `unavailable` when the device or service is unreachable. Do not leave stale state values.

**S-04 log-when-unavailable** — Log **once** when a device/service becomes unavailable, and **once** when it reconnects. Do not flood the log on every failed poll cycle.

**S-05 reauthentication-flow** — If the integration uses authentication, implement a reauth flow triggered automatically when credentials expire or become invalid. The user must be able to re-authenticate via the UI without removing and re-adding the integration.

**S-06 action-exceptions** — Service actions must raise `HomeAssistantError` (or subclasses like `ServiceValidationError`) on failure, not silently return or log. This enables proper error reporting in automations and the UI.

**S-07 parallel-updates** — Set `PARALLEL_UPDATES` explicitly in each platform module. For local devices: `PARALLEL_UPDATES = 1` (serial). For cloud APIs: consider rate limits. Never leave it unset (defaults to unlimited).

**S-08 test-coverage** — Above **95%** test coverage for all integration modules. Measure with `pytest-cov` and ensure edge cases (error paths, unavailable states, reauthentication) are covered.

**S-09 docs-configuration-parameters** — Document all configuration options available after setup (options flow).

**S-10 docs-installation-parameters** — Document all parameters required during installation (config flow fields).

### 17.4 — 🥇 Gold tier rules (best user experience)

Gold is the standard for "Works with Home Assistant" program devices. It requires full-spectrum quality.

**G-01 devices** — The integration must create proper devices (via `DeviceInfo`) so entities are grouped under their physical device in the UI.

**G-02 discovery** — Devices should be automatically discoverable (mDNS/Zeroconf, SSDP/UPnP, DHCP, USB, Bluetooth). The user should not need to enter IP addresses or serial numbers manually when possible.

**G-03 discovery-update-info** — If a discovered device changes its network info (IP address, hostname), the integration should update its stored connection info automatically.

**G-04 dynamic-devices** — Devices added to the hub/bridge after initial setup must be picked up automatically, without requiring the user to reconfigure or restart.

**G-05 stale-devices** — Devices that are no longer present must be automatically removed from the device registry after a reasonable timeout.

**G-06 diagnostics** — Implement the diagnostics platform (`diagnostics.py`) to provide downloadable diagnostic data for debugging, with sensitive information redacted automatically.

**G-07 entity-category** — Assign `EntityCategory.CONFIG` or `EntityCategory.DIAGNOSTIC` to entities that are not primary controls or sensors. Configuration entities (firmware update toggle) and diagnostic entities (signal strength, uptime) must be categorized.

**G-08 entity-device-class** — Use appropriate `device_class` values wherever possible. This enables automatic unit conversion, proper graph rendering, and voice assistant compatibility.

**G-09 entity-disabled-by-default** — Disable less popular or noisy entities by default (`entity_registry_enabled_default = False`). Users can enable them manually.

**G-10 entity-translations** — Entity names must be translatable via `strings.json` and `translation_key`. Do not hardcode English-only names.

**G-11 exception-translations** — Exception messages (raised in service actions, config flow errors) must be translatable.

**G-12 icon-translations** — Entities should implement icon translations so icons adapt to entity state (e.g., different icons for open/closed, on/off).

**G-13 reconfiguration-flow** — Implement a reconfigure flow so users can modify connection settings (IP, port, API key) without removing and re-adding the integration.

**G-14 repair-issues** — Use repair issues (`ir.async_create_issue()`) when user intervention is needed (deprecated API version, firmware update required, configuration conflict). Do not just log warnings.

**G-15 docs-data-update** — Document how data is updated (polling interval, push-based, webhooks) and what triggers data refresh.

**G-16 docs-supported-devices** — List known supported and unsupported devices/models.

**G-17 docs-supported-functions** — Describe all supported functionality, entities, and platforms the integration provides.

**G-18 docs-known-limitations** — Document known limitations (not bugs) — features the underlying device/service supports but the integration does not (yet).

**G-19 docs-troubleshooting** — Provide troubleshooting instructions for common issues.

**G-20 docs-use-cases** — Describe example use cases to illustrate how the integration can be used.

**G-21 docs-examples** — Provide ready-to-use automation examples.

### 17.5 — 🏆 Platinum tier rules (technical excellence)

Platinum is the pinnacle. It requires all Bronze + Silver + Gold rules **plus** the following three Platinum-specific rules:

**P-01 strict-typing** — The entire integration codebase must pass `mypy --strict`. All functions, parameters, return values, and variables must have explicit type annotations. The integration must be listed in `.strict-typing` in the HA core repository. No `# type: ignore` comments without explicit justification.

```python
# CORRECT — fully typed
async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyConfigEntry,
) -> bool:
    coordinator = MyCoordinator(hass, entry)
    await coordinator.async_config_entry_first_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True

# WRONG — untyped
async def async_setup_entry(hass, entry):
    coordinator = MyCoordinator(hass, entry)
    ...
```

**P-02 async-dependency** — The third-party library used by the integration must be fully asynchronous (`aiohttp`, `asyncio`). Blocking I/O calls (synchronous HTTP requests, file I/O, `time.sleep()`) are **forbidden** in the event loop. If the library is synchronous, it must be wrapped with `hass.async_add_executor_job()`, but the preference is a natively async library.

```python
# CORRECT — native async library
async def async_fetch_data(self) -> dict[str, Any]:
    async with self._session.get(self._url) as response:
        return await response.json()

# WRONG — blocking call in event loop
def fetch_data(self) -> dict:
    response = requests.get(self._url)  # BLOCKS THE EVENT LOOP
    return response.json()
```

**P-03 inject-websession** — The integration must pass Home Assistant's managed `aiohttp.ClientSession` (obtained via `async_get_clientsession(hass)`) to its API library, rather than creating its own session. This ensures proper SSL verification, connection pooling, proxy support, and clean shutdown.

```python
# CORRECT — injected websession
from homeassistant.helpers.aiohttp_client import async_get_clientsession

async def async_setup_entry(
    hass: HomeAssistant,
    entry: MyConfigEntry,
) -> bool:
    session = async_get_clientsession(hass)
    client = MyApiClient(session=session, host=entry.data[CONF_HOST])
    ...

# WRONG — library creates its own session
client = MyApiClient(host=entry.data[CONF_HOST])  # creates internal aiohttp session
```

### 17.6 — quality_scale.yaml tracking

Every integration working toward a tier must include a `quality_scale.yaml` file:

```yaml
rules:
  # Bronze
  config-flow: done
  test-before-configure: done
  test-before-setup: done
  unique-config-entry: done
  entity-unique-id: done
  has-entity-name: done
  runtime-data: done
  entity-event-setup: done
  action-setup:
    status: exempt
    comment: "This integration does not provide service actions."
  appropriate-polling: done
  common-modules: done
  dependency-transparency: done
  config-flow-test-coverage: done
  brands: done
  docs-high-level-description: done
  docs-installation-instructions: done
  docs-removal-instructions: done
  docs-actions:
    status: exempt
    comment: "No custom service actions."

  # Silver
  integration-owner: done
  config-entry-unloading: done
  entity-unavailable: done
  log-when-unavailable: done
  reauthentication-flow: done
  action-exceptions: done
  parallel-updates: done
  test-coverage: done
  docs-configuration-parameters: done
  docs-installation-parameters: done

  # Gold
  devices: done
  discovery: done
  discovery-update-info: done
  dynamic-devices: done
  stale-devices: done
  diagnostics: done
  entity-category: done
  entity-device-class: done
  entity-disabled-by-default: done
  entity-translations: done
  exception-translations: done
  icon-translations: done
  reconfiguration-flow: done
  repair-issues: done
  docs-data-update: done
  docs-supported-devices: done
  docs-supported-functions: done
  docs-known-limitations: done
  docs-troubleshooting: done
  docs-use-cases: done
  docs-examples: done

  # Platinum
  strict-typing: done
  async-dependency: done
  inject-websession: done
```

Valid statuses: `done`, `exempt` (with mandatory `comment`), `todo`.

### 17.7 — Tier downgrade conditions

An integration can be **downgraded** even if it technically meets all rules:

- **No active code owner** → downgraded to Bronze regardless of other compliance
- **Failing tests in CI** → tier frozen until fixed
- **Breaking changes to IQS rules** → re-evaluation required; "Works with Home Assistant" program devices are grandfathered

### 17.8 — Integration file structure (Platinum-compliant)

A Platinum integration must follow this canonical file structure:

```
homeassistant/components/my_integration/
├── __init__.py              # async_setup_entry, async_unload_entry
├── api.py                   # API client wrapper (typed, async)
├── config_flow.py           # Config flow, options flow, reauth flow, reconfigure flow
├── const.py                 # Constants (DOMAIN, CONF_*, PLATFORMS)
├── coordinator.py           # DataUpdateCoordinator subclass
├── diagnostics.py           # Diagnostic data collection
├── entity.py                # Base entity class (shared DeviceInfo)
├── icons.json               # Icon translations
├── manifest.json            # Integration metadata, requirements, codeowners
├── quality_scale.yaml       # IQS rule tracking
├── strings.json             # Translatable strings (config flow, entities, exceptions)
├── sensor.py                # Sensor platform
├── binary_sensor.py         # Binary sensor platform
├── switch.py                # Switch platform (etc.)
└── ...                      # Additional platform files
```

### 17.9 — Platinum code quality checklist

Beyond the formal IQS rules, Platinum-quality code exhibits these characteristics:

**Architecture:**
- Single DataUpdateCoordinator per device/API endpoint — never multiple coordinators querying the same data
- Base entity class in `entity.py` providing shared `DeviceInfo` and coordinator reference
- API client in `api.py` with typed request/response models, never raw dict handling in platform files
- All platform files import from `entity.py`, `const.py`, `coordinator.py` — no cross-platform imports

**Code style:**
- All functions fully typed including return types, no `Any` unless unavoidable with external APIs
- Docstrings on all public classes and methods
- Constants in `const.py`, never magic strings in platform files
- f-strings for string formatting, never `%` or `.format()`

**Error handling:**
- `ConfigEntryNotReady` raised on transient setup failures with descriptive message
- `HomeAssistantError` subclass for service action failures with translatable messages
- `UpdateFailed` raised in coordinator `_async_update_data()` on API errors
- All exceptions include actionable context (what failed, what the user can do)

**Performance:**
- No blocking I/O in the event loop — verify with `hass.verify_event_loop_thread_safety`
- Coordinator batches all data into a single API call where possible
- Entity properties are simple attribute lookups on coordinator data, never triggering I/O
- `PARALLEL_UPDATES` explicitly set per platform

**Testing:**
- 100% coverage of all modules (not just 95%)
- Tests for every config flow path (happy path, error, abort, reauth, reconfigure)
- Tests for coordinator error handling (API timeout, auth failure, malformed data)
- Tests for entity state mapping (available, unavailable, unknown states)
- Tests for service actions (success, failure, validation errors)
- Snapshot tests for diagnostics output
- No real network calls — all API interactions mocked

### 17.10 — Exemption rules

Not all rules apply to every integration. An integration may be **exempt** from a rule with a documented justification:

| Exemption | Example |
|---|---|
| `discovery` | Cloud-only API with no local devices to discover |
| `dynamic-devices` | Single-device integration (weather service, single sensor) |
| `stale-devices` | Fixed device set that never changes |
| `reauthentication-flow` | Integration uses no authentication |
| `action-setup` | Integration provides no custom service actions |
| `docs-actions` | No service actions to document |
| `inject-websession` | Library uses non-HTTP protocol (MQTT, serial, BLE) |
| `entity-disabled-by-default` | All entities are essential, none are noisy |

Exemptions must be recorded in `quality_scale.yaml` with a `comment` explaining why.

---

## Article XVIII — HACS Compliance

This article defines the mandatory requirements for publishing a custom integration, custom card (plugin), theme, or AppDaemon app through HACS (Home Assistant Community Store). Compliance with this article is required for any component intended for community distribution.

### 18.1 — Scope and distribution tiers

HACS supports two distribution tiers:

| Tier | Description | Discoverability |
|---|---|---|
| **Custom repository** | Any valid public GitHub repo a user adds manually | User must know the URL |
| **Default repository** | Curated list, searchable in HACS store | Visible to all HACS users |

Both tiers require structural compliance. Default inclusion has additional submission requirements.

### 18.2 — General requirements (all repository types)

**GEN-01 Public GitHub repository** — only public repositories on GitHub are supported. No other Git providers, no private repos.

**GEN-02 Repository description** — the GitHub repository must have a short description explaining its purpose. HACS uses this description in its UI.

**GEN-03 Repository topics** — the GitHub repository must have relevant topics (tags) for searchability in the HACS store.

**GEN-04 README** — the repository must have a comprehensive README with usage instructions, configuration steps, and screenshots where applicable.

**GEN-05 hacs.json manifest** — a `hacs.json` file must exist in the repository root:

```json
{
  "name": "My Integration",
  "homeassistant": "2026.1.0",
  "hacs": "2.0.0",
  "content_in_root": false,
  "zip_release": false,
  "hide_default_branch": false
}
```

| Key | Type | Required | Description |
|---|---|---|---|
| `name` | string | **Yes** | Display name shown in HACS UI |
| `homeassistant` | string | No | Minimum required HA version |
| `hacs` | string | No | Minimum required HACS version |
| `content_in_root` | bool | No | `true` if files are in repo root (not in subdirectory) |
| `zip_release` | bool | No | `true` if releases use zip archives (integrations only) |
| `filename` | string | No | File to look for (plugins, themes, templates, python_scripts, zip_release) |
| `hide_default_branch` | bool | No | Don't offer downloading the default branch |
| `country` | string/list | No | ISO 3166-1 alpha-2 country code(s) |
| `persistent_directory` | string | No | Path kept safe during upgrades (integrations only) |

**GEN-06 Versioning via GitHub Releases** — use proper GitHub Releases (not just tags). The tag name from the latest release is used as the version. Without releases, the first 7 characters of the last commit SHA are used (not recommended for production).

**GEN-07 My Home Assistant link** — include a "Add to HACS" badge/link in your README using the My Home Assistant redirect: `https://my.home-assistant.io/create-link/?redirect=hacs_repository`

### 18.3 — Integration-specific requirements

**INT-01 Single integration per repository** — there must be only one integration (one subdirectory under `custom_components/`). If multiple exist, only the first is managed.

**INT-02 Mandatory directory structure:**

```
my-integration/
├── custom_components/
│   └── my_domain/
│       ├── __init__.py
│       ├── manifest.json
│       ├── config_flow.py
│       ├── const.py
│       ├── coordinator.py
│       ├── sensor.py           # and other platform files
│       ├── strings.json
│       └── ...
├── hacs.json
├── README.md
└── ...
```

All files required for the integration to run must be inside `custom_components/INTEGRATION_NAME/`.

**INT-03 manifest.json mandatory keys** — the integration's `manifest.json` must define at minimum:

```json
{
  "domain": "my_domain",
  "name": "My Integration",
  "documentation": "https://github.com/user/my-integration",
  "issue_tracker": "https://github.com/user/my-integration/issues",
  "codeowners": ["@github_username"],
  "version": "1.0.0",
  "requirements": ["my_library==1.2.3"],
  "config_flow": true,
  "iot_class": "local_polling"
}
```

| Key | Required | Description |
|---|---|---|
| `domain` | **Yes** | Integration domain (must match directory name) |
| `name` | **Yes** | Human-readable name |
| `documentation` | **Yes** | URL to documentation |
| `issue_tracker` | **Yes** | URL to issue tracker |
| `codeowners` | **Yes** | GitHub usernames of maintainers |
| `version` | **Yes** | Semantic version string |
| `requirements` | If deps | Third-party Python packages |
| `config_flow` | If UI setup | `true` if the integration has a config flow |
| `iot_class` | Recommended | IoT classification (e.g., `local_polling`, `cloud_push`) |

**INT-04 Brand assets** — provide brand assets in a `brand/` directory at the repository root with at least an `icon.png` file (256×256 recommended). This is also required for the HA core `homeassistant/brands` repository if submitting to default.

### 18.4 — Plugin (dashboard card) specific requirements

**PLG-01 JavaScript file** — the repository must contain a distributable `.js` file, either in the repository root, in a `dist/` directory, or at a path specified by `filename` in `hacs.json`.

**PLG-02 Card registration** — custom cards must register with `customElements.define()` and `window.customCards.push()` as specified in Article XII.

### 18.5 — CI/CD pipeline (mandatory for default inclusion)

**CI-01 HACS Action** — the repository must run the official HACS validation GitHub Action and pass without errors or ignores:

```yaml
# .github/workflows/hacs.yaml
name: HACS Validation
on:
  push:
  pull_request:

jobs:
  hacs:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: hacs/action@main
        with:
          category: integration    # or "plugin", "theme", etc.
```

**CI-02 Hassfest** (integrations only) — the repository must run the official Hassfest validation action:

```yaml
# .github/workflows/hassfest.yaml
name: Hassfest
on:
  push:
  pull_request:

jobs:
  hassfest:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: home-assistant/actions/hassfest@master
```

**CI-03 Create release after CI passes** — a new GitHub Release must be created after both CI actions pass successfully. HACS uses releases for version tracking and presentation.

**CI-04 Additional recommended CI:**

```yaml
# Recommended additions for Platinum-quality repositories
- name: pytest
  run: pytest tests/ --cov=custom_components/my_domain --cov-report=term-missing

- name: mypy
  run: mypy custom_components/my_domain --strict

- name: ruff
  run: ruff check custom_components/my_domain
```

### 18.6 — Default repository submission

To be included in the HACS default store (searchable by all users):

**SUB-01 Owner or major contributor** — only the repository owner or a major contributor may submit the PR.

**SUB-02 All CI green** — HACS Action and Hassfest must pass without errors before submission.

**SUB-03 Release published** — at least one GitHub Release must exist.

**SUB-04 Submit PR to hacs/default** — add the repository URL to the appropriate file in the `hacs/default` repository:
- `./integration` for integrations
- `./plugin` for dashboard cards
- `./theme` for themes
- `./appdaemon` for AppDaemon apps
- `./python_script` for Python scripts
- `./template` for custom templates

**SUB-05 Alphabetical insertion** — add the entry alphabetically in the file, not at the end.

**SUB-06 Editable PR** — submit from a personal account (not organization) so the PR remains editable.

**SUB-07 Fresh branch** — create a new branch from `master` in your fork; do not use `master` directly.

**SUB-08 Complete PR template** — fill out the PR template completely and honestly. Incomplete or misrepresented submissions are closed without notice.

**SUB-09 No core overrides** — custom integrations that override core integrations or are used for alpha/beta testing of core integrations are **not accepted** as defaults.

### 18.7 — Rejection criteria for default inclusion

A repository will be rejected or drafted if:

- The HACS Action fails or has ignores
- Hassfest fails (for integrations)
- No GitHub Release exists
- The `manifest.json` is missing required keys
- Brand assets are missing
- The README is inadequate
- The repository overrides a core integration
- The submitter is not the owner or a major contributor
- The PR template is incomplete

### 18.8 — Post-inclusion maintenance

After inclusion in the default store:

- Keep CI green on every push/release
- Respond to issues and PRs in a timely manner
- Update the integration for breaking HA changes within a reasonable timeframe
- If maintenance lapses, the repository may be removed from the default list via a PR to `hacs/default`

### 18.9 — HACS compliance and IQS alignment

HACS compliance (this article) and the Integration Quality Scale (Article XVII) are complementary but independent:

| Aspect | HACS | IQS |
|---|---|---|
| Scope | Distribution and packaging | Code quality and UX |
| Where it matters | GitHub repository structure | HA core codebase |
| Who grades | HACS Action + community review | HA core team |
| File | `hacs.json` | `quality_scale.yaml` |
| Minimum for core submission | N/A (custom only) | Bronze |
| Minimum for HACS default | HACS Action pass | N/A (but recommended) |

A Platinum-quality HACS integration satisfies **both**: Article XVII (IQS Platinum) for code quality + Article XVIII (HACS) for distribution. Neither alone is sufficient for a fully professional custom integration.

### 18.10 — Complete HACS-compliant repository structure

```
my-awesome-integration/
├── .github/
│   └── workflows/
│       ├── hacs.yaml              # HACS validation action
│       ├── hassfest.yaml          # Hassfest validation action
│       ├── tests.yaml             # pytest + coverage
│       └── lint.yaml              # ruff + mypy
├── brand/
│   ├── icon.png                   # 256×256 integration icon
│   └── icon@2x.png               # 512×512 retina icon (optional)
├── custom_components/
│   └── my_domain/
│       ├── __init__.py
│       ├── api.py
│       ├── config_flow.py
│       ├── const.py
│       ├── coordinator.py
│       ├── diagnostics.py
│       ├── entity.py
│       ├── icons.json
│       ├── manifest.json
│       ├── quality_scale.yaml     # IQS tracking (Article XVII)
│       ├── strings.json
│       ├── sensor.py
│       ├── binary_sensor.py
│       └── ...
├── tests/
│   ├── conftest.py
│   ├── test_config_flow.py
│   ├── test_coordinator.py
│   ├── test_sensor.py
│   └── ...
├── hacs.json                      # HACS manifest (repo root)
├── README.md
├── LICENSE
├── CHANGELOG.md                   # Release notes
└── .gitignore
```

---

## Appendix A — Helper Decision Matrix

| Need | Helper | NOT |
|---|---|---|
| Average of multiple sensors | `min_max` (type: mean) | Template with math |
| Sum of multiple sensors | `min_max` (type: sum) | Template with math |
| Average over time | `statistics` | Template tracking history |
| Rate of change | `derivative` | Template delta |
| On/off at threshold | `threshold` | Template binary sensor |
| Consumption per period | `utility_meter` | Counter + reset automation |
| Time in state | `history_stats` | Template with timestamps |
| Power → energy | `integration` | Template approximation |
| User toggle | `input_boolean` | — |
| User number | `input_number` | — |
| User selection | `input_select` | — |
| Event counting | `counter` | input_number + automation |
| Countdown | `timer` | delay + input_datetime |
| Weekly schedule | `schedule` | Template weekday |
| Time range | `tod` | Template time check |
| Any-on / all-on | `group` | Template binary sensor |
| Noise smoothing | `filter` | Statistics mean |
| Rate throttle | `filter` (throttle/time_throttle) | Automation with delay |
| Reject out-of-range | `filter` (range) | Template bounds check |
| Thermostat from switch | `generic_thermostat` | Automation hysteresis |
| Hygrostat from switch | `generic_hygrostat` | Automation hysteresis |
| Switch as light/cover | `switch_as_x` | Template light/cover |
| Random value | `random` | Template `range()` |
| Custom logic not covered | Template Helper (UI) | YAML `template:` |

---

## Appendix B — Jinja2 Quick Reference

### State functions

| Function | Purpose |
|---|---|
| `states('entity_id')` | Entity state (string) |
| `state_attr('entity_id', 'attr')` | Attribute value |
| `is_state('entity_id', 'state')` | Check state |
| `is_state_attr('entity_id', 'attr', 'value')` | Check attribute |
| `has_value('entity_id')` | True if not unknown/unavailable |
| `entity_name('entity_id')` | Display name (2026.4+) |
| `state_attr_translated('entity_id', 'attr')` | Translated attribute value (2026.4+) |

### Common filters

| Filter | Purpose |
|---|---|
| `float(default)` | Convert to float |
| `int(default)` | Convert to int |
| `round(precision)` | Round number |
| `default(value)` | Provide fallback |
| `timestamp_custom(format)` | Format timestamp |
| `from_json` | Parse JSON string |
| `to_json` | Convert to JSON |
| `regex_match(pattern)` | Regex match |
| `regex_replace(find, replace)` | Regex replace |

### Time functions

| Function | Purpose |
|---|---|
| `now()` | Current datetime |
| `utcnow()` | Current UTC datetime |
| `today_at('HH:MM')` | Today at specific time |
| `as_timestamp(dt)` | Convert to Unix timestamp |
| `as_datetime(ts)` | Convert from timestamp |
| `as_timedelta(string)` | Parse duration string |

### Collection filters

| Filter | Purpose |
|---|---|
| `selectattr('attr', 'eq', 'value')` | Filter by attribute |
| `rejectattr('attr', 'eq', 'value')` | Exclude by attribute |
| `map(attribute='state')` | Extract attribute from list |
| `list` | Convert to list |
| `count` | Count items |
| `first` / `last` | First/last item |
| `sum` / `min` / `max` | Aggregate values |

---

## Appendix C — Card Selection Quick Reference

### 39 built-in card types

alarm-panel, area, button, calendar, clock, conditional, distribution, energy, entities, entity-filter, entity, gauge, glance, grid, heading, history-graph, horizontal-stack, humidifier, iframe, light, logbook, map, markdown, media-control, picture-elements, picture-entity, picture-glance, picture, plant-status, sensor, shopping-list, shortcut, statistic, statistics-graph, thermostat, tile, todo-list, vertical-stack, weather-forecast

### Decision table

| Need | Card | Notes |
|---|---|---|
| Control any entity | `tile` | Modern default, replaces legacy cards |
| Layout multiple cards | `grid` | Set `square: false` unless needed |
| Navigation | `shortcut` (2026.5+) or `button` | With `tap_action: navigate` |
| Room overview | `area` | Shows all entities in an HA area |
| Historical graph | `history-graph` | Raw state history |
| Statistical graph | `statistics-graph` | Long-term statistics |
| Single value display | `sensor` or `gauge` | Gauge for percentage-like values |
| Proportional bars | `distribution` | Power monitoring, storage usage |
| Conditional display | `conditional` | Show/hide based on state |
| External embed | `iframe` | External URLs |
| Rich text | `markdown` | Supports Jinja2 templates |
| Camera with overlays | `picture-elements` | Complex image overlays |
| Task list | `todo-list` | HA todo integration |
| Shopping | `shopping-list` | HA shopping list integration |

### Feature compatibility

Features only work with matching entity domains. Applying a `light-brightness` feature to a `climate.*` entity will fail silently.

---

*This constitution is a living document. Update with every HA release that introduces breaking changes or new best practices.*

---

## Appendix D — Integration Quality Scale Checklist

Use this checklist when preparing a tier upgrade PR. Every rule must be marked `done` or `exempt` (with comment).

### 🥉 Bronze (18 rules)

- [ ] B-01 `config-flow` — UI-based setup
- [ ] B-02 `test-before-configure` — Connection test in config flow
- [ ] B-03 `test-before-setup` — Setup verification in `async_setup_entry`
- [ ] B-04 `unique-config-entry` — Prevent duplicate entries
- [ ] B-05 `entity-unique-id` — All entities have unique IDs
- [ ] B-06 `has-entity-name` — All entities use `has_entity_name = True`
- [ ] B-07 `runtime-data` — Use `ConfigEntry.runtime_data`
- [ ] B-08 `entity-event-setup` — Lifecycle-correct event subscriptions
- [ ] B-09 `action-setup` — Service actions in `async_setup`
- [ ] B-10 `appropriate-polling` — Reasonable polling interval
- [ ] B-11 `common-modules` — Shared code in common modules
- [ ] B-12 `dependency-transparency` — All deps in `manifest.json`
- [ ] B-13 `config-flow-test-coverage` — Full config flow tests
- [ ] B-14 `brands` — Branding assets available
- [ ] B-15 `docs-high-level-description` — Integration overview
- [ ] B-16 `docs-installation-instructions` — Setup guide
- [ ] B-17 `docs-removal-instructions` — Removal guide
- [ ] B-18 `docs-actions` — Service actions documented

### 🥈 Silver (10 rules + all Bronze)

- [ ] S-01 `integration-owner` — Active code owner in CODEOWNERS
- [ ] S-02 `config-entry-unloading` — Clean unload support
- [ ] S-03 `entity-unavailable` — Entities marked unavailable when offline
- [ ] S-04 `log-when-unavailable` — Log once on disconnect/reconnect
- [ ] S-05 `reauthentication-flow` — UI-based reauth
- [ ] S-06 `action-exceptions` — Service actions raise exceptions on failure
- [ ] S-07 `parallel-updates` — PARALLEL_UPDATES explicitly set
- [ ] S-08 `test-coverage` — 95%+ test coverage
- [ ] S-09 `docs-configuration-parameters` — Options documented
- [ ] S-10 `docs-installation-parameters` — Config flow fields documented

### 🥇 Gold (21 rules + all Silver + all Bronze)

- [ ] G-01 `devices` — Proper DeviceInfo creation
- [ ] G-02 `discovery` — Automatic device discovery
- [ ] G-03 `discovery-update-info` — Auto-update network info
- [ ] G-04 `dynamic-devices` — Post-setup device addition
- [ ] G-05 `stale-devices` — Stale device removal
- [ ] G-06 `diagnostics` — Diagnostic data platform
- [ ] G-07 `entity-category` — EntityCategory assignment
- [ ] G-08 `entity-device-class` — Correct device classes
- [ ] G-09 `entity-disabled-by-default` — Noisy entities disabled
- [ ] G-10 `entity-translations` — Translatable entity names
- [ ] G-11 `exception-translations` — Translatable exceptions
- [ ] G-12 `icon-translations` — State-based icon translations
- [ ] G-13 `reconfiguration-flow` — UI reconfiguration
- [ ] G-14 `repair-issues` — Repair issues for user intervention
- [ ] G-15 `docs-data-update` — Data update mechanism documented
- [ ] G-16 `docs-supported-devices` — Supported devices listed
- [ ] G-17 `docs-supported-functions` — Functionality documented
- [ ] G-18 `docs-known-limitations` — Limitations documented
- [ ] G-19 `docs-troubleshooting` — Troubleshooting guide
- [ ] G-20 `docs-use-cases` — Use cases described
- [ ] G-21 `docs-examples` — Automation examples provided

### 🏆 Platinum (3 rules + all Gold + all Silver + all Bronze)

- [ ] P-01 `strict-typing` — `mypy --strict` passes, listed in `.strict-typing`
- [ ] P-02 `async-dependency` — Fully async dependency, no blocking I/O
- [ ] P-03 `inject-websession` — HA-managed `aiohttp.ClientSession` injected

**Total: 52 rules** (18 Bronze + 10 Silver + 21 Gold + 3 Platinum)

---

## Appendix E — HACS Compliance Checklist

Use this checklist when preparing a repository for HACS distribution.

### General (all repository types)

- [ ] GEN-01 Public GitHub repository
- [ ] GEN-02 Repository description set
- [ ] GEN-03 Repository topics added
- [ ] GEN-04 Comprehensive README with usage instructions
- [ ] GEN-05 `hacs.json` in repository root with `name` key
- [ ] GEN-06 At least one GitHub Release published
- [ ] GEN-07 My Home Assistant badge/link in README

### Integration-specific

- [ ] INT-01 Single integration per repository (one `custom_components/` subdirectory)
- [ ] INT-02 All files inside `custom_components/INTEGRATION_NAME/`
- [ ] INT-03 `manifest.json` with all required keys (`domain`, `name`, `documentation`, `issue_tracker`, `codeowners`, `version`)
- [ ] INT-04 Brand assets (`brand/icon.png`) provided

### Plugin (dashboard card) specific

- [ ] PLG-01 Distributable `.js` file present
- [ ] PLG-02 Card registered via `customElements.define()` and `window.customCards.push()`

### CI/CD

- [ ] CI-01 HACS Action passes without errors
- [ ] CI-02 Hassfest passes (integrations only)
- [ ] CI-03 GitHub Release created after CI passes
- [ ] CI-04 pytest + mypy + ruff configured (recommended)

### Default store submission

- [ ] SUB-01 Submitter is owner or major contributor
- [ ] SUB-02 All CI green before submission
- [ ] SUB-03 At least one GitHub Release exists
- [ ] SUB-04 PR submitted to correct file in `hacs/default`
- [ ] SUB-05 Entry added alphabetically
- [ ] SUB-06 PR submitted from personal account (editable)
- [ ] SUB-07 PR from fresh branch off `master`
- [ ] SUB-08 PR template completely filled out
- [ ] SUB-09 Integration does not override core

---

*This constitution is a living document. Update with every HA release that introduces breaking changes or new best practices.*