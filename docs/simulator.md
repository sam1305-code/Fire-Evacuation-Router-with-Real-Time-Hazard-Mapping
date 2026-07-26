# Deterministic fire and occupancy simulator

Milestone 6 provides a software-only simulator that behaves like independent ESP32
sensor nodes. It communicates exclusively through `GET /api/facility`,
`POST /api/telemetry`, `GET /api/state`, and `POST /api/reset`; it never imports or
calls backend state, hazard, or routing internals.

This is an engineering prototype using simulated telemetry. It is not a certified
life-safety system, and no physical hardware testing is claimed.

## Architecture

- `node.py` owns one node's sequence, uptime, sensor values, occupancy, sensor health,
  and communication health.
- `scenarios.py` contains seeded tick policies derived from facility node types.
- `simulator.py` advances every node independently and emits payloads in stable node-ID
  order. Offline nodes continue device time and sequence progression but do not send.
- `engine.py` controls tick rate, speed, pause/resume/reset, and sequential HTTP sends.
- `client.py` is the resilient public REST client. Transport and server failures use
  bounded retries; validation failures stop with the backend's error details.
- `cli.py` provides scenario execution and a small local control file for commands
  issued from another terminal.

## Scenarios

| CLI name | Deterministic behavior |
| --- | --- |
| `normal` | Baseline sensors with seeded bounded variation |
| `smouldering` | Smoke first, gradual temperature, delayed flame |
| `flashover` | Rapid smoke, temperature, and flame growth |
| `corridor-fire` | Critical growth at a seed-selected corridor-like node |
| `congestion` | Occupancy growth bounded by configured node capacity |
| `sensor-failure` | Healthy, degraded, failed, then recovered sensor |
| `communication-loss` | Online, degraded, offline/no sends, then recovery |
| `exit-blocked` | Critical growth at one configured exit |
| `total-failure` | Critical growth at every configured exit |

Targets are selected from facility metadata, not hard-coded floor-plan IDs.

## CLI and timing

Run the backend in one terminal:

```bash
make run
```

Use another terminal for the simulator:

```bash
python -m simulator.cli list
python -m simulator.cli run normal
python -m simulator.cli run smouldering --seed 42 --speed 5
python -m simulator.cli run flashover --ticks 12 --tick-rate 0.5
python -m simulator.cli pause
python -m simulator.cli resume
python -m simulator.cli reset
```

`--tick-rate` is the base number of wall-clock seconds per tick. `--speed` accepts
`1`, `2`, `5`, or `10`; effective delay is tick rate divided by speed. Runs continue
until interrupted unless `--ticks` is supplied. Pause retains local device state.
Reset restores node sequences, uptime, values, seeded random state, and backend demo
state.

## Determinism

Scenario selection, target selection, sensor evolution, failures, recovery, ordering,
sequences, simulated uptime, and the default fixed simulated observation timeline are
identical for the same facility and seed. Programmatic callers may supply an explicit
starting time, which then also forms part of reproducibility. The engine replaces `observed_at`
at the HTTP transport boundary with the actual send time so accelerated simulation
does not violate the backend future-clock tolerance. Wall-clock send timestamps and
network retry timing are therefore intentionally not seed-derived.

Communication loss is represented by not transmitting offline-node packets. Backend
freshness then transitions normally using its configured refresh interval.
