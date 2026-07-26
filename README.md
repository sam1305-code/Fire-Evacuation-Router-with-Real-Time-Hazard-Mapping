# Dynamic Fire Evacuation Router with Real-Time Hazard Mapping

This project is a software-first engineering prototype intended to explore how an indoor facility could combine real-time sensor information with dynamic evacuation guidance. The repository currently provides a configurable facility graph and an explainable, continuous sensor-fusion subsystem.

## Current status

**Milestone 3 — Telemetry validation, freshness, confidence, and continuous hazard scoring: implemented.**

The service loads validated facility and hazard configuration from JSON. It can validate and evaluate one telemetry payload through a stateless API, producing normalized signals, nonlinear physical hazard, confidence, uncertainty, effective hazard, severity, and an explanation. A* routing, persistent telemetry ingestion, WebSockets, sensor simulation, the SVG dashboard, firmware behavior, ESP-NOW communication, and hardware integration remain planned and are not implemented.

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

Facility and telemetry data use immutable Pydantic domain models. Focused core modules own normalization, freshness, confidence, hazard scoring, and small last-known-good transitions. API endpoints remain thin adapters and do not persist telemetry or calculate routes.

## Technology stack

- Python 3.12
- FastAPI, Pydantic, pydantic-settings, and Uvicorn
- pytest and pytest-asyncio
- Ruff and mypy
- Planned: vanilla HTML, CSS, JavaScript, and SVG
- Planned: PlatformIO with Arduino C++ for ESP32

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

## Run the API

With the virtual environment active:

```bash
make run
```

The API is available at `http://127.0.0.1:8000` by default.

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

`make format` applies formatting. `make verify` checks formatting without changing files, then runs linting, type checking, and tests.

## Repository structure

```text
.
├── backend/evacuation_router/  # FastAPI package and architecture boundaries
│   ├── api/                    # HTTP and future WebSocket adapters
│   ├── core/                   # Facility and hazard domain calculations
│   ├── models/                 # Typed domain and API models
│   └── services/               # Future application orchestration
├── configs/                    # Facility and hazard configuration
├── dashboard/                  # Future vanilla web dashboard
├── docs/                       # Facility and future system documentation
├── firmware/                   # Future PlatformIO ESP32 project
├── scripts/                    # Future project scripts
├── simulator/                  # Future Python sensor simulator
└── tests/
    ├── benchmarks/             # Future performance benchmarks
    ├── integration/            # API integration tests
    └── unit/                   # Unit tests
```

## Safety and validation disclaimer

This repository is an engineering prototype, not a certified life-safety system. It must not be used as the sole basis for evacuation decisions or deployed without professional fire-safety engineering, independent validation, regulatory review, and appropriate certification.

No physical hardware testing is claimed. Current validation is limited to the software checks explicitly reported by the project.
