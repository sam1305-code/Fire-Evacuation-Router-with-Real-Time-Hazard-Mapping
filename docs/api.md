# API reference

Interactive OpenAPI documentation is served at `/docs`; the schema is available at
`/openapi.json`. Pydantic validation errors use HTTP 422. Declared bodies above the
configured ceiling use 413. Examples below are abbreviated; OpenAPI is authoritative
for complete schemas.

| Interface | Purpose | Important errors |
|---|---|---|
| `GET /health` | Application identity, version, mode, and liveness | 200 when the process is serving |
| `GET /api/facility` | Validated active nodes, edges, exits, coordinates, and capacities | Startup fails before serving if configuration is invalid |
| `POST /api/hazard/evaluate` | Stateless validation and hazard evaluation | 422 for unknown nodes, occupancy/range failures, or malformed input |
| `POST /api/routes/evaluate` | Stateless safest-exit evaluation using manual A* | 422 for invalid origin, hazards, closures, or occupancy |
| `POST /api/telemetry` | Atomic acceptance, hazard evaluation, route update, and broadcast | 422 for invalid, duplicate, older, or future-clock packets |
| `GET /api/state` | Complete immutable authoritative snapshot | 200 with versioned state |
| `GET /api/routes/{origin}` | Latest stored route for a tracked origin | 404 for unknown or untracked origins |
| `POST /api/reset` | Development/demo state reset | 403 when `EVAC_ENABLE_RESET_ENDPOINT=false` |
| `WS /ws/dashboard` | Initial and subsequent complete snapshots | Connection closes when backend stops |

## Telemetry example and ordering

```json
{
  "node_id": "room-a",
  "sequence_number": 10,
  "device_uptime_ms": 50000,
  "observed_at": "2026-07-26T12:00:00Z",
  "temperature_c": 25.0,
  "smoke_ppm": 5.0,
  "flame_intensity": 0.0,
  "occupancy": 10,
  "sensor_health": "HEALTHY",
  "communication_health": "ONLINE"
}
```

Structural, facility/node, sensor-value, time, and ordering validation all precede
mutation. Only accepted packets advance `last_accepted_sequence_number`. A rejected
sequence can be corrected and resent; an accepted duplicate or older sequence is
rejected deterministically. Optional sensor readings are required JSON keys whose
values may be `null`.

An accepted response contains `accepted`, node and accepted sequence, hazard result,
snapshot and route versions, affected origins, route changes, and warnings.

## Version and WebSocket semantics

`snapshot_version` identifies completed authoritative state snapshots and increases
on state mutation/reset. `route_version` changes only when stored routing state
changes materially. Clients must ignore snapshots older than or equal to their
latest applied version.

The WebSocket sends one immediate snapshot. Each client then has a size-one
latest-value queue: a slow client may skip intermediate snapshots but receives the
newest completed state without unbounded server memory. Reconnecting clients receive
a fresh initial snapshot and should retain their last display while disconnected.

## Reset and deployment

Reset is intentionally unauthenticated for isolated demonstrations and is enabled by
default for compatibility. Set `EVAC_ENABLE_RESET_ENDPOINT=false` outside that use.
The state is process-local; run one Uvicorn worker. See `security.md` for remaining
authentication, replay, TLS, origin, and denial-of-service risks.
