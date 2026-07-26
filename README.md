# Dynamic Fire Evacuation Router with Real-Time Hazard Mapping

This project is a software-first engineering prototype intended to explore how an indoor facility could combine real-time sensor information with dynamic evacuation guidance. The repository currently provides a configurable facility graph, continuous sensor fusion, manual A* routing, authoritative process-local real-time state, deterministic multi-node simulation, a live engineering dashboard, and ESP32-compatible prototype sensor-node firmware.

## Current status

**Milestone 8 — ESP32-compatible sensor-node firmware: implemented and software-validated.**

The service loads facility, hazard, and routing configuration from JSON. It atomically accepts telemetry, evaluates hazards, recomputes stored routes with the manual A* implementation, records material route changes, refreshes stale data, and broadcasts complete snapshots. The simulator discovers the facility and drives these public APIs using seeded scenarios. The React/TypeScript dashboard renders authoritative state with a hand-built SVG. The PlatformIO firmware supplies deterministic mock and configurable real-sensor modes through the public HTTP telemetry contract. Firmware validation is limited to compilation, host tests, and mock payload integration; no physical hardware testing is claimed.

## Architecture overview

The intended architecture maintains strict boundaries between:

- validated facility configuration;
- transport-independent domain models;
- HTTP and WebSocket API adapters;
- application state and services;
- hazard calculation and routing cores;
- deterministic simulation;
- a browser-based SVG dashboard; and
- ESP32 firmware.

Facility, telemetry, hazard, routing, and snapshot data use immutable Pydantic models. Focused core modules own normalization, freshness, confidence, edge costs, hysteresis, and A*. One lifespan-owned state manager serializes mutations with an asynchronous lock; API and WebSocket adapters remain thin.

## Technology stack

- Python 3.12
- FastAPI, Pydantic, pydantic-settings, and Uvicorn
- pytest and pytest-asyncio
- Ruff and mypy
- HTTPX for public simulator-to-backend transport
- React, strict TypeScript, Vite, native WebSockets, and SVG
- Vitest and Testing Library
- PlatformIO, Arduino C++17, and ESP32

## macOS setup

Install Python 3.12, then create and activate an isolated environment from the repository root:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
make install
```

The application has safe development defaults and does not require a `.env` file. To customize settings, copy `.env.example` to `.env` and edit the documented non-secret values.

The default facility is `configs/sample_facility.json`. To load a custom file, set a repository-relative or absolute path before starting the API:

```bash
export EVAC_FACILITY_CONFIG_PATH="configs/my_facility.json"
make run
```

Startup fails with a clear configuration error if the file is missing, malformed, structurally invalid, or semantically invalid.

Hazard parameters are loaded from `configs/hazard_defaults.json`. Select another validated configuration with:

```bash
export EVAC_HAZARD_CONFIG_PATH="configs/custom_hazard.json"
```

Routing parameters default to `configs/routing_defaults.json` and can be replaced with `EVAC_ROUTING_CONFIG_PATH`.

## Run the API

With the virtual environment active:

```bash
make run
```

The API is available at `http://127.0.0.1:8000` by default.

## Run the dashboard

Install frontend dependencies once:

```bash
make frontend-install
```

Keep `make run` active, then start Vite in another terminal:

```bash
make frontend-dev
```

Open `http://127.0.0.1:5173`. The dashboard shows live connection and system mode,
facility floors and topology, hazard/freshness states, stored routes and edge costs,
node telemetry, warnings, route history, and simulator activity. `VITE_BACKEND_URL`
may specify a different backend origin; an empty value uses Vite's local API and
WebSocket proxy.

See `docs/dashboard.md` for architecture and `docs/demo.md` for a concise interview
demonstration.

## Build the firmware

Install PlatformIO in the active Python environment, then build the checked-in mock
configuration and run portable host tests:

```bash
python -m pip install platformio
make firmware-build
make firmware-test
```

Mock mode needs no ESP32, sensor, or credentials. Its deterministic profiles cover
safe readings, rising smoke, rising temperature, flame appearance, sensor failure,
and recovery. For a real-sensor prototype, copy
`firmware/include/config.example.h` to the ignored
`firmware/include/config.local.h`, review wiring and voltage levels, enter local
network settings, and set `FIRMWARE_MOCK_MODE` to `0`.

The reference hardware is an ESP32 development board with optional DHT22, MQ-2,
digital flame input, LED, and disabled-by-default buzzer. These are demonstration
components, not certified fire detectors. See `docs/firmware.md` for the complete
architecture and setup and `docs/hardware-bom.md` for the prototype bill of
materials. The final size audit reduced the release build from 87.4% to 71.3% flash
usage without changing the telemetry contract or runtime behavior; the audit and
remaining contributors are documented in `docs/firmware.md`.

### Dashboard screenshots

The verified desktop dashboard screenshot is stored at `docs/dashboard-live.png`.

## Run the simulator

With the API running in one terminal, use another activated terminal:

```bash
python -m simulator.cli list
python -m simulator.cli run smouldering --seed 42
```

Runs are continuous until interrupted unless `--ticks` is supplied. Tick timing can
be configured with `--tick-rate` and `--speed` (`1`, `2`, `5`, or `10`). Separate
commands support `pause`, `resume`, and `reset`. See `docs/simulator.md` for scenario
definitions, determinism boundaries, and the complete CLI.

### Health endpoint

Request:

```bash
curl http://127.0.0.1:8000/health
```

Response:

```json
{
  "status": "healthy",
  "application": "Dynamic Fire Evacuation Router",
  "version": "0.1.0",
  "mode": "simulation"
}
```

### Facility endpoint

```bash
curl http://127.0.0.1:8000/api/facility
```

The response contains the validated `id`, `name`, optional `version`, ordered `nodes`, ordered `edges`, and ordered `exits` from the active facility configuration.

### Hazard evaluation endpoint

`POST /api/hazard/evaluate` evaluates one payload without storing it:

```bash
curl -X POST http://127.0.0.1:8000/api/hazard/evaluate \
  -H 'Content-Type: application/json' \
  -d '{
    "node_id": "room-a",
    "sequence_number": 1,
    "device_uptime_ms": 1000,
    "observed_at": "2026-07-26T12:00:00+05:30",
    "temperature_c": 25.0,
    "smoke_ppm": 5.0,
    "flame_intensity": 0.0,
    "occupancy": 10,
    "sensor_health": "HEALTHY",
    "communication_health": "ONLINE"
  }'
```

Telemetry fields include node identity, sequence and uptime counters, a timezone-aware observation time, optional temperature/smoke/flame readings, occupancy, sensor health, and communication health. The endpoint validates node existence and occupancy against the loaded facility.

## Hazard scoring overview

Available sensor values are linearly normalized to `[0, 1]`, raised to configurable nonlinear exponents, and multiplied by primary weights that sum to one. Pairwise signal products add limited combined-signal reinforcement. This creates a continuous physical hazard rather than a binary threshold decision.

Confidence is the product of sensor health, communication health, freshness, completeness, and validity factors. Effective hazard adds the strongest applicable uncertainty penalty to physical hazard and clamps the result to `[0, 1]`. Expired, very low-confidence, or entirely missing physical data is classified `UNKNOWN`, never `SAFE`.

See `docs/hazard-model.md` for formulas and defaults and `docs/telemetry.md` for the complete payload contract.

### Safest-exit routing endpoint

`POST /api/routes/evaluate` accepts an origin, simplified node hazard snapshots, and optional occupancy, closure, prior block-state, and previous-route inputs. Missing hazard snapshots are conservatively treated as `UNKNOWN`.

```json
{
  "origin": "room-a",
  "node_hazards": [
    {"node_id": "room-a", "physical_hazard": 0.0, "effective_hazard": 0.0, "confidence": 1.0, "hazard_level": "SAFE", "freshness_state": "FRESH"},
    {"node_id": "corridor-west", "physical_hazard": 0.0, "effective_hazard": 0.0, "confidence": 1.0, "hazard_level": "SAFE", "freshness_state": "FRESH"},
    {"node_id": "exit-west", "physical_hazard": 0.0, "effective_hazard": 0.0, "confidence": 1.0, "hazard_level": "SAFE", "freshness_state": "FRESH"}
  ]
}
```

The response contains `result` and `edge_hazard_block_states`. The result includes selected exit, node/edge path, complete edge-cost breakdowns, aggregate costs, blocked and unreachable items, route status, expanded nodes, explanation, and measured routing latency.

```json
{
  "result": {
    "origin": "room-a",
    "selected_exit": "exit-west",
    "path": ["room-a", "corridor-west", "exit-west"],
    "traversed_edge_ids": ["c01", "c06"],
    "total_cost": 13.0,
    "total_distance": 13.0,
    "status": "SAFE_ROUTE",
    "routing_latency_ms": 0.2
  },
  "edge_hazard_block_states": {"c01": false, "c06": false}
}
```

This abbreviated response omits other required response fields for readability. See `docs/routing.md` for the full algorithm and policy.

### Real-time state endpoints

- `POST /api/telemetry` validates and atomically accepts a node reading.
- `GET /api/state` returns the latest complete snapshot.
- `GET /api/routes/{origin}` returns a stored route for a tracked origin.
- `POST /api/reset` resets runtime state for development and demonstrations.
- `WS /ws/dashboard` sends the initial and subsequent complete snapshots.

System-mode precedence is `NO_SAFE_ROUTE`, `EMERGENCY`, `DEGRADED`, then
`NORMAL`. Route history is bounded and records only material route changes. See
`docs/realtime-state.md`, `docs/websockets.md`, and `docs/api.md`.

## Facility graph

Nodes represent rooms, corridors, junctions, exits, stairwells, and assembly points. Each node has metre-based visualization coordinates and initial and maximum occupancy. Edges represent corridors with physical distance in metres, positive person capacity, traversal direction, and explicit closure state.

- `bidirectional: true` allows traversal in both directions.
- `bidirectional: false` allows traversal only from `source` to `target`.
- `explicitly_closed: true` retains the corridor in configuration but excludes it from open-edge connectivity validation and open-only adjacency.
- `exits` identifies nodes that must exist and have `node_type: "EXIT"`.

See `docs/facility-configuration.md` for the complete schema, validation policy, and customization guide. The machine-readable schema is `configs/facility.schema.json`.

## Quality checks

Run tests:

```bash
make test
```

Run linting, formatting, and type checking individually:

```bash
make lint
make format
make typecheck
```

Run all non-mutating verification checks:

```bash
make verify
```

Frontend and combined checks:

```bash
make frontend-lint
make frontend-typecheck
make frontend-test
make frontend-build
make verify-all
```

Firmware checks are intentionally separate so ordinary backend/frontend validation
does not require PlatformIO:

```bash
make firmware-build
make firmware-test
```

`make format` applies formatting. `make verify` checks formatting without changing files, then runs linting, type checking, and tests.

## Repository structure

```text
.
├── backend/evacuation_router/  # FastAPI package and architecture boundaries
│   ├── api/                    # HTTP and WebSocket adapters
│   ├── core/                   # Facility and hazard domain calculations
│   ├── models/                 # Typed domain and API models
│   └── services/               # Application orchestration
├── configs/                    # Facility and hazard configuration
├── frontend/                   # React/TypeScript/Vite dashboard
├── docs/                       # Architecture and demonstration guides
├── firmware/                   # PlatformIO ESP32 sensor-node firmware
├── scripts/                    # Future project scripts
├── simulator/                  # Deterministic public-API sensor simulator
└── tests/
    ├── benchmarks/             # Future performance benchmarks
    ├── integration/            # API integration tests
    └── unit/                   # Unit tests
```

## Safety and validation disclaimer

This repository is an engineering prototype, not a certified life-safety system. It must not be used as the sole basis for evacuation decisions or deployed without professional fire-safety engineering, independent validation, regulatory review, and appropriate certification.

No physical hardware testing is claimed. Firmware validation is limited to the
software build, native tests, and mock-generated HTTP payload checks explicitly
reported by the project; ESP32 upload, sensors, Wi-Fi, NTP, indicators, and real
fire behavior have not been physically verified.
