# Interview demo script

## Thirty-second pitch

“This is a software-first fire-evacuation routing prototype. Deterministic simulated
or ESP32-shaped telemetry is strictly validated, fused into conservative hazard
state, and routed through a configurable facility using a manual A* implementation.
One atomic state manager publishes immutable snapshots to a live SVG dashboard. It
is designed to explain engineering trade-offs, not to claim certified safety.”

## Three-to-five-minute demo

1. Run `docker compose up --build` and open `http://127.0.0.1:8080`.
2. Point out unknown/degraded nodes before telemetry and the explicit prototype
   disclaimer.
3. In another terminal run `docker compose run --rm simulator python -m
   simulator.cli run normal --backend-url http://backend:8000 --ticks 3 --speed 10`.
4. Show accepted sequences, healthy state, occupancy, and the current route.
5. Run the same command with `smouldering`; point out smoke-first progression,
   authoritative WebSocket updates, hazard colors, and route-change history.
6. Run `total-failure` and explain `NO_SAFE_ROUTE` and diagnostic fallback analysis.
7. Reset with the dashboard or `curl -X POST http://127.0.0.1:8000/api/reset`.
8. Close with `docker compose down`.

Expected values depend on the committed deterministic scenario and configuration.
Do not describe the simulated sensor response as physical detection accuracy.

