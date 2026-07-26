# API reference

- `POST /api/telemetry` atomically accepts one strict telemetry payload and returns
  its hazard evaluation, versions, affected origins, route changes, and warnings.
  Invalid, duplicate, older, unknown-node, occupancy, sensor, and future-clock packets
  are rejected without mutation.
- `GET /api/state` returns the immutable authoritative snapshot.
- `GET /api/routes/{origin}` returns the latest stored tracked route; unknown or
  untracked origins return a typed 404.
- `POST /api/reset` resets process-local state for development/demonstration.
- `WS /ws/dashboard` sends an immediate snapshot and subsequent completed snapshots.

Existing `GET /health`, `GET /api/facility`, `POST /api/hazard/evaluate`, and
`POST /api/routes/evaluate` remain available.
