# AGENTS.md

## Scope and Purpose

These instructions apply to the entire repository.

This repository contains the **Dynamic Fire Evacuation Router with Real-Time Hazard Mapping**, a software-first prototype for simulating sensor nodes, fusing hazard data, calculating evacuation routes, visualizing system state, and demonstrating an ESP32-compatible firmware architecture.

This project is a prototype and is **not a certified life-safety system**. Documentation, user-interface text, logs, demonstrations, and presentations must not imply regulatory approval, guaranteed evacuation safety, or suitability for deployment without professional fire-safety engineering, validation, certification, and hardware testing.

Do not claim that firmware, sensors, radios, LEDs, or other components have been tested on physical hardware unless such testing was actually performed and the evidence is recorded. Compilation, simulation, and automated tests must be described accurately as such.

## Milestone Discipline

- Work only on the milestone or task explicitly requested by the user.
- Do not begin, scaffold, or partially implement future milestones unless explicitly asked.
- Keep commits small, coherent, and milestone-based.
- Do not mix unrelated cleanup or refactoring into a task.
- Every coding task must include appropriate automated tests.
- Run the relevant tests before declaring a task complete.
- Do not leave TODOs, placeholders, stubs presented as complete, commented-out dead code, or knowingly unfinished behavior.

## Required Technology

- Use Python 3.12.
- Build the backend with FastAPI, Pydantic, and WebSockets.
- Build the frontend with vanilla HTML, CSS, JavaScript, and SVG. Do not introduce a frontend framework or Node-based build step without explicit approval.
- Use pytest for Python tests.
- Build ESP32 firmware with PlatformIO and Arduino C++.
- Implement the production routing algorithm manually using A*.
- Do not use NetworkX in production routing logic. If it is introduced for test-only validation, keep it isolated from runtime dependencies and document why it is needed.
- Keep the project runnable on macOS.

## Expected Commands

The repository scaffold must make the following commands work. If a milestone changes tooling, update this file and the README in the same task.

### Python setup

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e '.[dev]'
```

### Run the backend and dashboard

```bash
source .venv/bin/activate
python -m uvicorn evacuation_router.main:app --reload
```

### Lint and format checks

```bash
source .venv/bin/activate
python -m ruff check .
python -m ruff format --check .
```

To apply formatting:

```bash
python -m ruff format .
```

### Type checking

```bash
source .venv/bin/activate
python -m mypy backend simulator
```

### Tests

```bash
source .venv/bin/activate
python -m pytest
```

Run a focused test file or test selection during development, then run the full relevant suite before completion:

```bash
python -m pytest tests/unit/test_routing.py
python -m pytest -k hazard
```

### Frontend

```bash
npm --prefix frontend install
npm --prefix frontend run dev
npm --prefix frontend run format:check
npm --prefix frontend run lint
npm --prefix frontend run typecheck
npm --prefix frontend run test
npm --prefix frontend run build
```

Run backend and frontend verification together with `make verify-all`. Existing
backend-only commands intentionally do not require Node.js.

### Coverage, deployment, and smoke testing

```bash
make coverage
docker compose up --build
python scripts/smoke_test.py --frontend-url http://127.0.0.1:8080
docker compose down
```

Containerized authoritative state is process-local; keep the backend at one worker.

### Firmware

```bash
python -m pip install platformio
platformio run --project-dir firmware
platformio test --project-dir firmware -e native
make firmware-build
make firmware-test
```

Do not report a firmware task as hardware-tested when only these build or test commands were run.

## Architecture Boundaries

Maintain clear dependencies between the following areas:

### Facility configuration

- Owns facility nodes, corridors, exits, coordinates, capacities, occupancy defaults, thresholds, and routing coefficients.
- Loads layouts and thresholds from validated configuration files.
- Must not embed a particular floor plan or safety threshold in routing code.
- Rejects structurally invalid layouts before they enter live state.

### Domain models

- Defines typed, transport-independent representations of telemetry, facility state, hazards, routes, health, and system status.
- Must not depend on FastAPI, browser code, or firmware-specific implementations.

### Telemetry and validation

- Parses and validates HTTP and WebSocket payloads.
- Converts transport models into domain models.
- Must not contain routing decisions or presentation logic.
- Malformed input must not corrupt last-known-good state.

### State and fail-safe policy

- Owns timestamps, freshness, communication state, sensor health, last-known-good values, and degraded-mode decisions.
- Uses explicit, configurable rules for stale or unavailable data.
- Must never treat missing or invalid data as evidence of safety.

### Hazard engine

- Owns normalization, nonlinear sensor fusion, clamping, confidence penalties, and hazard severity classification.
- Must be deterministic, side-effect free where practical, fully configurable, and independently testable.
- Must not depend on HTTP, WebSocket, SVG, or PlatformIO code.

### Routing engine

- Implements A* manually and owns route-cost evaluation, blocked-edge handling, multi-exit comparison, and fallback-route analysis.
- Consumes validated facility and hazard snapshots through typed interfaces.
- Must not read configuration files, process API payloads, mutate telemetry state, or depend on NetworkX.
- A heuristic must remain admissible for the configured base travel cost; if that cannot be guaranteed, use a zero heuristic while retaining the A* implementation.
- Select the safest reachable exit by total configured route cost, not merely the geometrically closest exit.

### Application services and API

- Coordinate state updates, hazard recalculation, route recalculation, scenario control, latency measurement, and broadcasts.
- FastAPI endpoints should be thin adapters around application services.
- WebSocket clients receive authoritative snapshots; they do not calculate safety-critical state in the browser.

### Simulator

- Emulates ESP32 telemetry and failures through public backend interfaces.
- Keeps scenarios deterministic through explicit seeds, timelines, and inputs.
- Must not bypass backend validation or mutate backend internals directly.

### Dashboard

- Renders authoritative backend state with vanilla HTML, CSS, JavaScript, and SVG.
- May control scenarios and select display origins through documented APIs.
- Must not independently calculate hazard scores, corridor blocking, or evacuation routes.
- Must clearly distinguish normal, degraded, fallback, unreachable, and no-safe-route states.

### Firmware

- Uses modular interfaces for sensors, communication, scheduling, telemetry, and LED output.
- Supports simulated sensors through compile-time configuration.
- Uses non-blocking, `millis()`-based scheduling rather than blocking delays.
- Keeps wire formats versioned and compatible with backend validation.
- Hardware-specific adapters must not leak into portable fusion or protocol models.

### Tests

- Unit tests cover pure domain logic and boundary cases.
- Integration tests cover APIs, WebSockets, state transitions, and deterministic scenarios.
- Benchmarks measure routing latency without weakening correctness assertions.
- Tests must not rely on wall-clock sleeps when a controllable clock or deterministic step is feasible.

## Configuration Rules

- Store facility layouts, thresholds, timeouts, hazard weights, congestion weights, blocking thresholds, and routing coefficients in validated configuration.
- Include units in field names, schemas, or documentation where ambiguity is possible.
- Validate ranges, references, unique identifiers, graph connectivity assumptions, and exit definitions.
- Provide safe defaults only when they are explicit and documented.
- Treat threshold values as prototype engineering parameters, not certified fire-safety limits.

## Python Conventions

- Use type hints for public and internal functions unless a tool-generated boundary makes them impractical.
- Use clear docstrings for public modules, classes, functions, non-obvious algorithms, formulas, invariants, and fail-safe decisions.
- Prefer small functions, immutable snapshots, explicit dependencies, and pure calculations.
- Use `pathlib.Path` for filesystem paths.
- Use timezone-aware timestamps for external data and monotonic time for elapsed-time measurements.
- Use Pydantic models at API and configuration boundaries; do not pass unvalidated dictionaries into domain logic.
- Raise specific exceptions and translate them into stable API errors at the transport boundary.
- Avoid broad exception handling unless it records context and preserves a documented fail-safe state.
- Prefer `snake_case` for modules, functions, variables, and JSON fields; `PascalCase` for classes and Pydantic models; `UPPER_SNAKE_CASE` for genuine constants.

## JavaScript, CSS, and SVG Conventions

- Use `camelCase` for JavaScript variables and functions, `PascalCase` for constructor-like types, and `UPPER_SNAKE_CASE` for genuine constants.
- Use kebab-case for CSS classes and HTML IDs.
- Use semantic HTML and accessible labels, focus behavior, and color-independent status indicators.
- Keep rendering, API transport, state handling, and interaction logic separated into clear modules or sections.
- Sanitize or use text-safe DOM APIs for all externally supplied content.
- Use stable facility IDs in SVG `data-*` attributes; do not infer domain identity from screen coordinates.

## Arduino C++ Conventions

- Use `PascalCase` for types, `camelCase` for functions and local variables, and `kPascalCase` for constants.
- Prefer fixed-width integer types for serialized fields.
- Avoid dynamic allocation in recurring loops where practical.
- Bound buffers and validate packet sizes and protocol versions.
- Keep `loop()` non-blocking and delegate work through scheduled components.
- Isolate Arduino and ESP32 APIs behind narrow interfaces so simulated implementations can compile without physical sensors.

## Testing Requirements

Each coding task must add or update tests proportional to its behavior. At minimum, relevant work should cover:

- normal behavior;
- boundary values and clamping;
- malformed or missing input;
- stale, failed, or unavailable sensors when applicable;
- blocked paths and unreachable exits when applicable;
- deterministic scenario outcomes;
- regression cases for each corrected defect.

Do not weaken assertions, skip tests, or increase tolerances merely to obtain a passing suite. Record the exact commands run and their results in the completion summary.

## Documentation and Safety Language

- Explain formulas, units, routing costs, configuration fields, fail-safe behavior, and known limitations.
- Use terms such as “prototype recommendation,” “simulated route,” and “degraded operating mode.”
- Do not use wording such as “guarantees safety,” “certified,” “approved for deployment,” or “hardware validated” without verifiable evidence and explicit project authorization.
- Clearly state when demonstrations use simulated telemetry.
- Document assumptions rather than silently encoding them.

## Definition of Done

A task is complete only when all applicable conditions are met:

1. The requested milestone scope is fully implemented and no future milestone was started.
2. Behavior is configurable where required and contains no hard-coded facility layout or undocumented safety threshold.
3. Production routing uses the repository's manual A* implementation and does not use NetworkX.
4. Code follows the architecture boundaries and naming conventions in this file.
5. Type hints, docstrings, validation, and meaningful error handling are present.
6. Automated tests cover the new or changed behavior, including relevant failure modes.
7. Relevant lint, format, type, test, and firmware-build commands pass.
8. The project remains runnable on macOS using documented commands.
9. Documentation and configuration examples are updated when behavior or interfaces change.
10. There are no TODOs, placeholders, commented-out dead code, secrets, or false hardware-testing claims.
11. The completion report states what changed, what was tested, and any genuine limitations without overstating readiness.

When a required tool is unavailable, report that limitation precisely. Do not describe an unrun check as passing.
