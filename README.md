# Dynamic Fire Evacuation Router with Real-Time Hazard Mapping

This project is a software-first engineering prototype intended to explore how an indoor facility could combine real-time sensor information with dynamic evacuation guidance. The repository currently provides the project foundation and a configurable, validated facility graph.

## Current status

**Milestone 2 — Configurable facility graph modelling and validation: implemented.**

The service loads a facility from JSON, validates its fields and graph semantics, exposes deterministic graph lookup helpers, and publishes the loaded facility through a read-only API. Hazard scoring, A* routing, telemetry ingestion, sensor simulation, the SVG dashboard, firmware behavior, ESP-NOW communication, and hardware integration are planned for later milestones and are not implemented.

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

Facility JSON is parsed into immutable Pydantic domain models. Graph-level semantic validation is kept separate from parsing, and a read-only graph helper provides indexed node, edge, adjacency, exit, coordinate, occupancy, and closure access. FastAPI endpoints remain thin adapters over application state.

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
│   ├── core/                   # Future domain algorithms
│   ├── models/                 # Typed domain and API models
│   └── services/               # Future application orchestration
├── configs/                    # Facility JSON schema and sample layout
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
