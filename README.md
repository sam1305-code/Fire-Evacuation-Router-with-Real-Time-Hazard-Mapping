# Dynamic Fire Evacuation Router with Real-Time Hazard Mapping

A configurable engineering prototype that turns simulated or ESP32-shaped telemetry
into conservative hazard-aware evacuation routes and live facility snapshots.

![Real dashboard displaying simulated telemetry](docs/dashboard-live.png)

## Problem and solution

Static evacuation signs cannot respond to changing smoke, flame, temperature,
occupancy, or unavailable sensor data. This project explores an explainable software
pipeline: validate each node packet, fuse available evidence with confidence
penalties, recompute the safest reachable exit using manual A*, atomically commit a
versioned snapshot, and stream it to an SVG dashboard.

Milestone 9 completes the prototype audit, deployment workflow, CI, security review,
performance reporting, and reviewer documentation. It does not make this a certified
or deployable life-safety system.

## Key features

- Strict typed facility, telemetry, hazard, route, and immutable state models
- Configurable nonlinear hazard scoring with conservative `UNKNOWN` handling
- Manual A* across all exits with hazard, congestion, closure, and fallback analysis
- Accepted-sequence ordering that preserves last-known-good state on invalid input
- Latest-value WebSocket fan-out with bounded per-client memory
- Seeded deterministic multi-node fire, failure, communication, and occupancy scenarios
- Accessible React/TypeScript dashboard using native SVG and WebSockets
- PlatformIO ESP32 prototype with deterministic mock and configurable real sensors
- Non-root Docker images, same-origin REST/WebSocket proxy, Compose, and CI

## Architecture

```mermaid
flowchart LR
  Nodes["Simulator or ESP32 node"] -->|"POST telemetry"| API["FastAPI"]
  API --> State["Atomic state manager"]
  State --> Hazard["Hazard and confidence"]
  State --> Route["Manual A-star"]
  State -->|"Versioned snapshot"| WS["WebSocket fan-out"]
  WS --> UI["React and SVG dashboard"]
```

The state manager owns one asynchronous lock around validation, hazard evaluation,
route recomputation, and commit. WebSocket broadcast happens after a complete
snapshot exists. State is process-local, so deployments must use one Uvicorn worker.
See [architecture](docs/architecture.md).

## Hazard scoring and A*

Sensor values are normalized, exponentiated, weighted, and reinforced by bounded
pair terms. Confidence accounts for health, communication, freshness, completeness,
and validity. Uncertainty applies a conservative penalty; missing data is never
treated as proof of safety.

The production router implements A* manually and does not use NetworkX. It evaluates
all reachable exits by configured total cost rather than geometric proximity. The
heuristic remains admissible for base travel cost and falls back to zero when a
stronger guarantee is unavailable. See [hazard model](docs/hazard-model.md) and
[routing](docs/routing.md).

## Technology

Python 3.12, FastAPI, Pydantic, Uvicorn, pytest, Ruff, mypy, HTTPX, React,
TypeScript, Vite, native WebSockets and SVG, Vitest, Nginx, Docker Compose,
PlatformIO, Arduino C++17, and ESP32.

## Quick start with Docker Compose

```bash
docker compose up --build
```

Open `http://127.0.0.1:8080`. The API remains available on port 8000. Stop with:

```bash
docker compose down
```

Run the optional continuous simulator profile with:

```bash
docker compose --profile simulator up --build
```

The backend image runs one non-root, non-reloading Uvicorn worker. Nginx serves the
production dashboard, supports SPA navigation, proxies REST/WebSocket traffic, and
uses immutable caching only for hashed assets.

## Local development

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
make setup
make dev-backend
```

In another terminal run `make dev-frontend`, then open
`http://127.0.0.1:5173`. `make help` lists standardized workflows. Defaults work
without `.env`; every supported override is documented in `.env.example`.

## Simulator

```bash
python -m simulator.cli list
python -m simulator.cli run normal --seed 42
python -m simulator.cli run smouldering --seed 42
```

Scenarios cover normal operation, smouldering, flashover, corridor fire, occupancy
congestion, sensor failure, communication loss, blocked exits, and total failure.
Equal configuration, seed, and tick inputs produce equal telemetry. See
[simulator documentation](docs/simulator.md).

## Dashboard

The dashboard shows connectivity, operating mode, facilities and floors, node
telemetry, hazard/freshness, occupancy, edge direction/blocking, authoritative
routes, warnings, and route-change history. It retains its last snapshot during
disconnection and ignores stale WebSocket versions. It does not calculate routes.
See [dashboard documentation](docs/dashboard.md).

## Firmware

```bash
python -m pip install platformio
make firmware-build
make firmware-test
```

Mock mode requires no credentials or hardware. Real mode uses an ignored local copy
of `firmware/include/config.example.h`. Reference components are an ESP32 development
board, DHT22, MQ-2-style analogue module, digital flame input, LED, and optional
disabled-by-default buzzer. They are demonstration components. No upload, sensor,
radio, NTP, indicator, or physical fire testing is claimed. See
[firmware](docs/firmware.md) and [hardware BOM](docs/hardware-bom.md).

## Testing and coverage

```bash
make verify
make verify-all
make coverage
make firmware-build firmware-test
```

CI independently verifies Python, frontend, firmware, and container workflows. The
coverage report focuses on backend and simulator logic; hardware/framework adapters,
browser rendering engines, and generated code are boundary-tested rather than forced
to 100% line coverage.

## Performance

Development measurements, methodology, median/p95/maximum latency, bundle size, and
firmware size are recorded in [performance.md](docs/performance.md). Current firmware
uses 934,253 bytes of flash (71.3%) and 47,508 bytes of RAM allocation (14.5%). A
focused serializer change saved 211,164 flash and 4,392 RAM bytes. These are not
hard-real-time or production guarantees.

## Repository structure

```text
backend/      FastAPI adapters, services, models, state, hazard, and manual A*
configs/      Validated facility, hazard, and routing configuration
frontend/     React, TypeScript, Vite, SVG dashboard, and tests
simulator/    Seeded public-API node simulator
firmware/     PlatformIO ESP32 and native-test project
docker/       Backend/frontend images and Nginx configuration
scripts/      Deployment smoke checks
tests/        Python unit, integration, and routing benchmark tests
docs/         Architecture, API, security, operation, and interview material
```

## API summary

`GET /health`, `GET /api/facility`, `POST /api/hazard/evaluate`,
`POST /api/routes/evaluate`, `POST /api/telemetry`, `GET /api/state`,
`GET /api/routes/{origin}`, `POST /api/reset`, and `WS /ws/dashboard`.
OpenAPI is at `/docs`; ordering, errors, versions, and examples are in
[the API reference](docs/api.md).

## Security and limitations

The prototype has strict validation, bounded retries/queues, optional reset disable,
a declared-body limit, non-root containers, and no permissive CORS. It does not have
device authentication, authorization, anti-replay signatures, persistent state,
rate limiting, WebSocket origin enforcement, managed credentials, or production TLS
configuration. See [security review](docs/security.md).

## Future improvements

Meaningful work beyond this milestone includes authenticated device provisioning,
durable transactional state, shared multi-instance broadcast, ingress rate/body
limits, origin enforcement, measured hardware calibration, independent safety review,
and an ESP-NOW gateway only after radio coexistence testing. These are not implemented.

## Interview and demo material

- [Demo script](docs/demo-script.md)
- [Recording guide](docs/demo-recording.md)
- [Resume and interview guide](docs/resume-and-interview.md)
- [Attribution](docs/attribution.md)

## Safety disclaimer

This repository is an engineering prototype, not a certified life-safety system. It
must not be the sole basis for evacuation decisions or be deployed without
professional fire-safety engineering, independent validation, regulatory review,
certified equipment, security engineering, and physical hardware testing.

## License

Released under the [MIT License](LICENSE). Third-party components retain their own
licenses; see [attribution](docs/attribution.md).
