# Contract: Custom Lovelace Card (`lightmanager-card`)

Vanilla JS custom card, auto-registered as a frontend resource at setup (FR-058). Complies with
Article XII (custom card requirements) and Article XVIII PLG-01/PLG-02.

## Registration
- File served from the integration; registered as a Lovelace module resource on `async_setup_entry`
  — **no manual copy or resource entry** (FR-058, PLG-01).
- `customElements.define("lightmanager-card", ...)` + `window.customCards.push({type, name,
  description})` (PLG-02, Article XII §12.9).

## Config schema (`setConfig`) — must validate, throw on error (Article XII)

| Key | Type | Required | Default | Notes |
|---|---|---|---|---|
| `type` | str | yes | — | `custom:lightmanager-card` |
| `entity` | entity_id | yes | — | The area's `light.controller`; throw if missing (FR-060 source) |
| `icon_main` | str (mdi) | no | `mdi:lightbulb` | Normal-profile icon (FR-062) |
| `icon_soft` | str (mdi) | no | `mdi:weather-night` | Soft-profile icon (FR-062) |

`setConfig` throws descriptive errors for missing `entity`. `getCardSize()` returns a stable int.

## Display contract (FR-059)
- **Center**: profile icon (`icon_main`/`icon_soft` by current `profile` sensor) with **area name**
  beneath.
- **Mode indicator**: maps engine `state` sensor 1:1 (localized) — `idle`→Idle, `active`→Automatic,
  `warning`→Warning, `temp_override`→Manual, `perm_override`→Override, `suspended`→Suspended
  (FR-059).
- **Timer progress bar**: shown when a timer is active (occupancy/warning/etc.), with a type icon;
  hidden when idle.
- **Status icons**: motion, occupancy, lux with visual feedback (active/inactive styling).

## Interaction contract
- Click a status icon → `more-info` popup of the **source entity** (FR-060) via `hass-more-info`
  event.
- Settings popup → all runtime parameters (the `number` entities) + "set lux threshold" button
  (FR-061), editable; values persist (FR-052) and survive refresh (SC-005/AC US7-4).

## Localization (FR-063, SC-008)
Embedded dictionaries for **EN, IT, FR, ES, DE**, selected by `hass.locale.language` (fallback EN).
All labels/mode names/popup text localized; no untranslated strings.

## Resilience (Article XII)
- `set hass(hass)` handles missing/unavailable entities gracefully ("entity not found", no crash).
- Styles scoped via Shadow DOM; no global CSS pollution.

## Test/validation
Manual validation steps in `quickstart.md` (card render, mode mapping, timer bar, more-info,
settings persistence, 5-language switch).
