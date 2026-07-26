# Resume and interview guide

## One-line description

Built a configurable real-time evacuation-routing prototype that validates sensor
telemetry, computes conservative hazard-aware routes with manual A*, and streams
atomic state to an SVG dashboard.

## Resume bullets

- Designed a typed FastAPI pipeline that atomically validates telemetry, evaluates
  multi-sensor hazard confidence, recomputes routes, and broadcasts immutable
  versioned snapshots over bounded WebSocket queues.
- Implemented manual A* with configurable hazard and congestion costs, deterministic
  multi-node failure simulation, and regression coverage for blocked and unreachable
  exits, stale data, ordering, and recovery.
- Built a React/TypeScript SVG dashboard and PlatformIO ESP32 prototype with mock/real
  sensor boundaries, then packaged the system with non-root containers and CI.

Stack: Python 3.12, FastAPI, Pydantic, pytest, React, TypeScript, SVG, Vite, Nginx,
Docker Compose, PlatformIO, Arduino C++, GitHub Actions.

## Architecture narrative

Transport models are validated before entering a lock-owned state manager. Pure
hazard and routing modules return immutable results. The lock covers validation,
hazard evaluation, route recomputation, and state commit so clients never observe a
partially updated system. Broadcasting occurs after commit through a size-one queue
per WebSocket client, trading intermediate snapshots for bounded memory and newest
state delivery.

A* evaluates all reachable exits using configured distance, hazard, uncertainty,
and congestion costs. Missing data becomes `UNKNOWN`; it is not silently treated as
safe. The simulator uses seeded timelines over public HTTP. Firmware shares the wire
contract but isolates hardware adapters and has only compilation/native-test
validation.

## Hard decisions and trade-offs

- Atomic process-local state is simple and explainable but mandates one worker.
- Latest-value WebSocket queues bound memory but may omit intermediate visual states.
- Conservative uncertainty reduces optimistic routing but can produce degraded or
  no-safe-route outcomes from missing data.
- Manual A* improves explainability and ownership but requires extensive correctness
  tests.
- Low-cost sensor adapters make demos accessible but cannot support accuracy claims.

## Likely questions

**Why not NetworkX?** The production route search is manually implemented to expose
cost, heuristic, block-state, and tie-breaking decisions; NetworkX is not used.

**How is ordering safe?** Only structurally and semantically accepted packets advance
`last_accepted_sequence`; rejected sequence numbers can be corrected and resent.

**How would you scale it?** Move snapshots and sequence transactions to durable
shared state, publish changes through a broker, and preserve one serialization point
per facility.

**Is it deployable for real evacuations?** No. It is an engineering prototype without
certification, professional fire-safety validation, durable infrastructure, device
authentication, or physical fire testing.

