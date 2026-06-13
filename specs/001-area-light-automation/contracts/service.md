# Contract: Services

Registered in `async_setup` (B-09). Documented in README (B-18).

## `lightmanager.set_lux_threshold`

Set an area's `lux_threshold` to the current reading of its configured lux sensor (FR-051 button
also invokes this; §13 "set lux threshold from sensor").

### Fields

| Field | Selector | Required | Description |
|---|---|---|---|
| `target` | entity (the area's `light.controller` or device) | yes | Target area(s) |

### Behavior
1. Resolve the target area's `lux_sensor` and read its current value.
2. If the lux sensor is unavailable/unknown → raise `ServiceValidationError`
   (`lux_source_unavailable`) (S-06, G-11).
3. Set the `lux_threshold` number's native value (persists via options, FR-052) and re-evaluate.

### Errors (translatable)
`lux_source_unavailable`, `area_not_found`.

### Test obligations
Success path (threshold updated + persisted), unavailable-source error, unknown-target error.
