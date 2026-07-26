# Recruiter demonstration

This demonstration uses simulated telemetry and prototype route recommendations.

1. Start the backend: `make run`.
2. In another terminal, start the dashboard: `make frontend-dev`.
3. Open `http://127.0.0.1:5173` and identify live connection, system mode, versions,
   facility map, route overlay, and selected-node details.
4. Run baseline telemetry: `python -m simulator.cli run normal --ticks 5`.
5. Escalate a corridor hazard: `python -m simulator.cli reset`, then
   `python -m simulator.cli run corridor-fire --ticks 8`.
6. Point out hazard labels, blocked corridor styling, and route/exit changes.
7. Show the readable route-change timeline and trigger sequence.
8. Reset, then run `python -m simulator.cli run total-failure --ticks 6`.
9. Show the unmistakable `NO_SAFE_ROUTE` mode and diagnostic fallback warning.
10. Restore initial state with `python -m simulator.cli reset` or the dashboard reset
    button.

To demonstrate reconnection, stop the backend, show the retained-data warning, restart
`make run`, and observe the live indicator recover automatically.
