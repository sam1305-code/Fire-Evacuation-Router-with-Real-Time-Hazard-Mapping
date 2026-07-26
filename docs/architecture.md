# Architecture

## System context and deployment

```mermaid
flowchart LR
  F["ESP32 firmware"] -->|"POST telemetry"| B["FastAPI backend"]
  S["Deterministic simulator"] -->|"Public HTTP API"| B
  B -->|"Snapshots over WebSocket"| D["React and SVG dashboard"]
  D -->|"REST queries and reset"| B
```

```mermaid
flowchart TB
  Browser -->|"HTTP and WebSocket :8080"| N["Non-root Nginx"]
  N -->|"Static assets"| Browser
  N -->|"REST and WebSocket proxy"| U["One Uvicorn worker :8000"]
  Sim["Optional simulator profile"] -->|"HTTP"| U
  U --> C["Validated JSON configuration"]
```

The single worker is intentional: authoritative state, locks, WebSocket clients, and
history are process-local. Horizontal scaling requires a shared transactional state
and broadcast layer that this prototype does not provide.

## Backend components and ingestion

```mermaid
flowchart LR
  API["Thin API adapters"] --> Service["Application services"]
  Service --> State["Locked state manager"]
  Service --> Hazard["Pure hazard engine"]
  Service --> Routing["Manual A-star engine"]
  State --> Models["Immutable domain snapshots"]
  Service --> WS["Latest-value WebSocket fan-out"]
```

```mermaid
sequenceDiagram
  participant N as Node or simulator
  participant A as Telemetry API
  participant S as State manager lock
  participant H as Hazard engine
  participant R as Routing engine
  participant W as WebSocket manager
  N->>A: Strict telemetry payload
  A->>S: Begin atomic ingestion
  S->>S: Validate facility, values, sequence
  S->>H: Evaluate hazard and confidence
  H-->>S: Immutable hazard result
  S->>R: Recompute affected origins
  R-->>S: Route results and block states
  S->>S: Commit accepted and last-known-good state
  S-->>A: Acknowledgement and completed snapshot
  A->>W: Broadcast newest snapshot
  W-->>W: Replace queued older snapshot per client
```

Invalid input exits before commit. Only accepted telemetry advances authoritative
sequence state. Snapshot versions increase for completed state mutations; route
versions increase only for material route changes.

## Hazard and routing policy

Available sensors are normalized, exponentiated, weighted, and reinforced by bounded
pair terms. Confidence combines health, communication, freshness, completeness, and
validity. Uncertainty penalties make missing or stale data conservative; absence of
data is never proof of safety and may produce `UNKNOWN`.

Routing uses the repository's manual A* implementation. Edge cost combines base
distance, hazard exposure, congestion, and configured penalties. Closed or
hazard-blocked edges are excluded. Candidate exits are compared by total route cost.
The heuristic is admissible for base travel cost; configuration validation falls
back to a zero heuristic when a stronger bound cannot be guaranteed.

## Clients and firmware

The simulator discovers facility nodes through HTTP and generates deterministic
per-node timelines from an explicit seed. It never imports backend internals. The
dashboard loads HTTP state, retains the last snapshot during disconnection, applies
only newer WebSocket versions, and reconnects with bounded backoff. It renders rather
than recalculates safety state.

Firmware separates sensors, calibration, health, typed telemetry, transport, and
indicators. It waits for NTP-derived UTC, emits compact deterministic JSON, maintains
monotonic sequence/uptime values, and talks only to `POST /api/telemetry`. No physical
hardware validation is claimed.

