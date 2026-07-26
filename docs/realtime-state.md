# Authoritative real-time state

Milestone 5 adds one application-owned `RealtimeStateManager`, created during FastAPI
lifespan startup and stored on `app.state`. No mutable runtime state is instantiated at
module import time. It owns telemetry, last-known-good data, hazards, occupancy, edge
hysteresis, tracked routes, versions, history, system mode, and update time.

This is an engineering prototype, not a certified life-safety system.

## Atomic pipeline and sequence policy

Under one `asyncio.Lock`, the manager checks the accepted sequence, performs facility
and sensor validation, evaluates hazard, accepts telemetry, updates occupancy and
tracking, advances hysteresis, recomputes tracked routes, records material changes,
and builds a frozen snapshot. Readers use the same lock. Broadcast occurs afterward.

`last_accepted_sequence_number` advances only after all validation succeeds. Accepted
duplicates and older sequences are rejected. Invalid packets change no state, so a
corrected packet may reuse a rejected sequence and invalid input cannot overwrite
accepted, last-known-good, or last-valid-hazard data.

## Tracking, versions, history, and modes

Initially occupied non-exit nodes are tracked by default. Newly occupied telemetry
origins are added; `EVAC_DEFAULT_ROUTE_ORIGINS` adds configured origins. Full
recomputation passes current hazards, occupancy, prior edge blocks, and prior routes
to the existing manual A* service.

`snapshot_version` starts at 1 and increments for accepted mutations and meaningful
freshness transitions. `route_version` starts at 1 when initial routes exist and
increments once per mutation only when exit, path, status, or safety-relevant
explanation changes. History contains before/after route data, reason codes, and the
trigger, bounded by `EVAC_MAXIMUM_ROUTE_HISTORY_ENTRIES`.

Mode precedence is `NO_SAFE_ROUTE`, then `EMERGENCY` for critical hazard, then
`DEGRADED` for degraded/fallback routes or unknown evaluated data, then `NORMAL`.
Missing telemetry is explicitly warned about and routed conservatively as unknown.

## Freshness and reset

The lifespan task refreshes at `EVAC_FRESHNESS_REFRESH_INTERVAL_SECONDS`, publishes
only meaningful transitions, and is cancelled and awaited at shutdown. Tests can set
`EVAC_ENABLE_BACKGROUND_FRESHNESS_REFRESH=false` and inject a clock.

`POST /api/reset` is a development/demo operation. It clears all runtime state and
reconstructs deterministic initial routes without reloading facility configuration.

Limitations include process-local, unauthenticated, non-persistent state. No certified
thresholds, physical hardware validation, simulator, dashboard UI, firmware, or
predictive fire-spread model are provided.
