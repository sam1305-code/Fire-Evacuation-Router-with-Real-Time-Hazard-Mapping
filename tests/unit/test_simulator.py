"""Unit tests for deterministic scenario and engine behavior."""

from datetime import UTC, datetime
from typing import Any

import pytest

from simulator.engine import SimulatorEngine
from simulator.node import CommunicationHealth, SensorHealth
from simulator.scenarios import SCENARIO_TYPES
from simulator.simulator import FireEvacuationSimulator

START = datetime(2026, 1, 1, tzinfo=UTC)


def make_simulator(
    facility_data: dict[str, Any], scenario: str, *, seed: int = 7
) -> FireEvacuationSimulator:
    """Create a test simulator with a fixed scenario clock."""

    return FireEvacuationSimulator(facility_data, scenario, seed=seed, started_at=START)


@pytest.mark.parametrize("scenario", sorted(SCENARIO_TYPES))
def test_every_scenario_is_deterministic(
    facility_data: dict[str, Any], scenario: str
) -> None:
    first = make_simulator(facility_data, scenario)
    second = make_simulator(facility_data, scenario)
    assert [first.tick() for _ in range(12)] == [second.tick() for _ in range(12)]


def test_sequences_advance_and_reset(facility_data: dict[str, Any]) -> None:
    simulator = make_simulator(facility_data, "normal")
    first = simulator.tick()
    second = simulator.tick()
    assert {payload["sequence_number"] for payload in first} == {1}
    assert {payload["sequence_number"] for payload in second} == {2}
    simulator.reset()
    assert simulator.tick() == first


def test_smouldering_growth_order(facility_data: dict[str, Any]) -> None:
    simulator = make_simulator(facility_data, "smouldering")
    target = simulator.scenario.target(simulator.scenario.context.occupied_ids)
    values = []
    for _ in range(9):
        simulator.tick()
        node = simulator.nodes[target]
        values.append((node.smoke_ppm, node.temperature_c, node.flame_intensity))
    assert values[1][0] > values[0][0]
    assert values[1][1] == values[0][1]
    assert values[6][2] == 0.0
    assert values[8][2] > 0.0


def test_occupancy_is_bounded_by_facility_capacity(
    facility_data: dict[str, Any],
) -> None:
    simulator = make_simulator(facility_data, "congestion")
    target = simulator.scenario.target(simulator.scenario.context.corridor_ids)
    for _ in range(50):
        simulator.tick()
    node = simulator.nodes[target]
    assert node.occupancy == node.maximum_occupancy


def test_sensor_failure_and_recovery(facility_data: dict[str, Any]) -> None:
    simulator = make_simulator(facility_data, "sensor-failure")
    target = simulator.scenario.target(simulator.scenario.context.occupied_ids)
    states = []
    for _ in range(11):
        simulator.tick()
        states.append(simulator.nodes[target].sensor_health)
    assert SensorHealth.DEGRADED in states
    assert SensorHealth.FAILED in states
    assert states[-1] is SensorHealth.HEALTHY


def test_offline_node_stops_transmitting_and_recovers(
    facility_data: dict[str, Any],
) -> None:
    simulator = make_simulator(facility_data, "communication-loss")
    target = simulator.scenario.target(simulator.scenario.context.occupied_ids)
    payload_ids_by_tick = []
    for _ in range(11):
        payload_ids_by_tick.append({payload["node_id"] for payload in simulator.tick()})
    assert simulator.nodes[target].communication_health is CommunicationHealth.ONLINE
    assert target not in payload_ids_by_tick[5]
    assert target in payload_ids_by_tick[-1]


class RecordingClient:
    """Minimal asynchronous public-client stand-in for timing tests."""

    def __init__(self) -> None:
        self.payloads: list[dict[str, Any]] = []
        self.reset_count = 0

    async def send_telemetry(self, payload: dict[str, Any]) -> dict[str, Any]:
        self.payloads.append(payload)
        return {"accepted": True}

    async def reset(self) -> dict[str, Any]:
        self.reset_count += 1
        return {}


async def test_engine_pause_resume_and_reset(facility_data: dict[str, Any]) -> None:
    simulator = make_simulator(facility_data, "normal")
    client = RecordingClient()
    engine = SimulatorEngine(simulator, client, tick_rate_seconds=0.001)
    engine.pause()
    assert engine.paused
    engine.resume()
    await engine.run(maximum_ticks=2)
    assert simulator.tick_number == 2
    assert client.payloads
    await engine.reset()
    assert simulator.tick_number == 0
    assert client.reset_count == 1
