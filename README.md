# Dynamic Fire Evacuation Router with Real-Time Hazard Mapping

This project is a software-first engineering prototype intended to explore how an indoor facility could combine real-time sensor information with dynamic evacuation guidance. The current repository contains only the Milestone 1 foundation: project tooling, typed settings, a minimal FastAPI service, and automated tests.

## Current status

**Milestone 1 — Repository foundation: implemented.**

The service currently exposes a health endpoint. Hazard scoring, A* routing, sensor simulation, the SVG dashboard, firmware behavior, ESP-NOW communication, and hardware integration are planned for later milestones and are not implemented.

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

Milestone 1 establishes the backend package boundaries without adding future behavior. FastAPI application assembly lives in `main.py`, environment-backed settings live in `settings.py`, response schemas live under `models`, and endpoint adapters live under `api`.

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
├── configs/                    # Future validated facility configuration
├── dashboard/                  # Future vanilla web dashboard
├── docs/                       # Future supporting documentation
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

