# Real-time dashboard

Milestone 7 adds a React, strict TypeScript, Vite, native WebSocket, and hand-built SVG
dashboard. It is an engineering prototype—not a certified life-safety interface—and
displays authoritative backend results without calculating hazards or routes.

## Architecture

`types.ts` centralizes transport contracts, `api.ts` owns public REST calls, and
`useDashboardData` owns initial loading, snapshot ordering, WebSocket lifecycle, and
reset. Pure selectors derive maps, floors, routes, and metrics. Focused components own
the status header, system overview, facility SVG, node details, route summary,
warnings/simulator panel, and route timeline. No graph or component library is used.

## Facility and route rendering

The SVG computes a responsive `viewBox` from active-floor metre coordinates. Node and
edge identities come from stable facility IDs. Floor filtering, exits, stairs,
one-way arrows, labels, explicit closures, hazard blocks, and selected routes are
derived from public facility and snapshot data. Cross-floor routes display a
continuation notice. Selected-route edge costs are shown when available; other costs
are explicitly labelled unavailable.

Safe routes are solid cyan. Degraded routes are dashed amber. Diagnostic fallback is
clearly marked as not safe. `NO_SAFE_ROUTE` removes normal route emphasis and displays
a prominent warning. A changed route version updates the overlay immediately.

## Hazards and interaction

SAFE, CAUTION, DANGEROUS, CRITICAL, and UNKNOWN combine labels, symbols, fill, and
stroke patterns so status is not conveyed only by color. Stale and expired data use a
broken outline. Missing telemetry renders as uncertain, never safe. Nodes are mouse
and keyboard selectable and expose facility capacity, telemetry, health, freshness,
confidence, and hazard details.

## WebSocket lifecycle

The dashboard loads `GET /api/facility` and `GET /api/state`, then opens
`WS /ws/dashboard`. It accepts only snapshots newer than the last accepted version.
Only one socket can connect at a time. Closure triggers bounded exponential backoff
from 500 ms to 10 seconds. Unmount cancels timers and closes the socket. During a
disconnect, the last snapshot remains visible under an explicit potentially-stale
banner.

`VITE_BACKEND_URL` optionally configures a separate backend origin. When empty, the
Vite proxy forwards `/health`, `/api`, and `/ws` to `127.0.0.1:8000`.

## Accessibility and responsiveness

The dashboard uses semantic headings, live regions for mode and warnings, visible
focus rings, keyboard node activation, labelled selectors, text-plus-color legends,
and a `prefers-reduced-motion` override. Desktop uses a control-room grid; tablet and
narrow layouts stack panels while the SVG retains its responsive viewBox.

## Simulator workflow and limitations

Run `python -m simulator.cli run smouldering` or another documented scenario in a
separate terminal. The panel reports incoming snapshot count and shows CLI commands.
Browser reset uses the existing public reset API; pause/resume remain CLI controls.

Current limitations: no authentication, persisted frontend preferences, predictive
spread, browser scenario inference, ESP32 firmware, ESP-NOW, or physical hardware
validation. Edge cost details exist only for selected route segments in current API
snapshots.
