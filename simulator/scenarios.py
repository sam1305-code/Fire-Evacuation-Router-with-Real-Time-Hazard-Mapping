"""Seeded deterministic scenario definitions without backend dependencies."""

import random
from abc import ABC, abstractmethod
from dataclasses import dataclass

from simulator.node import CommunicationHealth, SensorHealth, SimulatedNode


@dataclass(frozen=True, slots=True)
class ScenarioContext:
    """Facility-derived identifiers available to scenario policies."""

    node_ids: tuple[str, ...]
    corridor_ids: tuple[str, ...]
    exit_ids: tuple[str, ...]
    occupied_ids: tuple[str, ...]


class Scenario(ABC):
    """Pure tick policy applied to a deterministic collection of nodes."""

    name: str
    description: str

    def __init__(self, context: ScenarioContext, seed: int) -> None:
        self.context = context
        self.seed = seed
        self.random = random.Random(seed)

    @abstractmethod
    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        """Mutate node values for one tick."""

    def reset(self) -> None:
        """Restore the seeded random stream."""

        self.random.seed(self.seed)

    def target(self, candidates: tuple[str, ...]) -> str:
        """Select one stable seed-dependent target."""

        if not candidates:
            return self.context.node_ids[0]
        return candidates[self.seed % len(candidates)]


class NormalScenario(Scenario):
    name = "normal"
    description = "All simulated sensors remain at normal baseline values."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        for node_id in sorted(nodes):
            node = nodes[node_id]
            node.temperature_c = 22.0 + self.random.uniform(-0.15, 0.15)
            node.smoke_ppm = 3.0 + self.random.uniform(0.0, 0.2)
            node.flame_intensity = 0.0


class SmoulderingScenario(Scenario):
    name = "smouldering"
    description = "Smoke grows first, followed by temperature and delayed flame."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        target = nodes[self.target(self.context.occupied_ids)]
        target.smoke_ppm = 3.0 + tick * 95.0
        target.temperature_c = 22.0 + max(0, tick - 2) * 4.5
        target.flame_intensity = min(1.0, max(0, tick - 7) * 0.12)


class FlashoverScenario(Scenario):
    name = "flashover"
    description = "Temperature, smoke, and flame rise rapidly together."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        target = nodes[self.target(self.context.occupied_ids)]
        target.temperature_c = min(220.0, 22.0 + tick * 28.0)
        target.smoke_ppm = min(9000.0, 3.0 + tick * 900.0)
        target.flame_intensity = min(1.0, tick * 0.22)


class CorridorFireScenario(Scenario):
    name = "corridor-fire"
    description = "A corridor develops a route-changing critical fire."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        target = nodes[self.target(self.context.corridor_ids)]
        target.temperature_c = min(200.0, 22.0 + tick * 22.0)
        target.smoke_ppm = min(7000.0, 3.0 + tick * 700.0)
        target.flame_intensity = min(1.0, tick * 0.18)


class OccupancyCongestionScenario(Scenario):
    name = "congestion"
    description = "Occupancy rises at a corridor to alter congestion cost."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        target = nodes[self.target(self.context.corridor_ids)]
        target.occupancy = min(
            target.maximum_occupancy, target.initial_occupancy + tick * 2
        )


class SensorFailureScenario(Scenario):
    name = "sensor-failure"
    description = "One sensor degrades, fails, and then recovers."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        target = nodes[self.target(self.context.occupied_ids)]
        if tick < 3:
            target.sensor_health = SensorHealth.HEALTHY
        elif tick < 6:
            target.sensor_health = SensorHealth.DEGRADED
        elif tick < 10:
            target.sensor_health = SensorHealth.FAILED
        else:
            target.sensor_health = SensorHealth.HEALTHY


class CommunicationLossScenario(Scenario):
    name = "communication-loss"
    description = "One node degrades, stops transmitting, then recovers."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        target = nodes[self.target(self.context.occupied_ids)]
        if tick < 3:
            target.communication_health = CommunicationHealth.ONLINE
        elif tick < 5:
            target.communication_health = CommunicationHealth.DEGRADED
        elif tick < 10:
            target.communication_health = CommunicationHealth.OFFLINE
        else:
            target.communication_health = CommunicationHealth.ONLINE


class ExitBlockedScenario(Scenario):
    name = "exit-blocked"
    description = "A critical hazard develops at one configured exit."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        _apply_critical(nodes[self.target(self.context.exit_ids)], tick)


class TotalEvacuationFailureScenario(Scenario):
    name = "total-failure"
    description = "Critical hazards develop at every configured exit."

    def apply(self, tick: int, nodes: dict[str, SimulatedNode]) -> None:
        for node_id in self.context.exit_ids:
            _apply_critical(nodes[node_id], tick)


def _apply_critical(node: SimulatedNode, tick: int) -> None:
    """Apply bounded critical growth shared by exit-block scenarios."""

    node.temperature_c = min(220.0, 22.0 + tick * 35.0)
    node.smoke_ppm = min(9000.0, 3.0 + tick * 1200.0)
    node.flame_intensity = min(1.0, tick * 0.3)


SCENARIO_TYPES: dict[str, type[Scenario]] = {
    scenario.name: scenario
    for scenario in (
        NormalScenario,
        SmoulderingScenario,
        FlashoverScenario,
        CorridorFireScenario,
        OccupancyCongestionScenario,
        SensorFailureScenario,
        CommunicationLossScenario,
        ExitBlockedScenario,
        TotalEvacuationFailureScenario,
    )
}


def create_scenario(name: str, context: ScenarioContext, seed: int) -> Scenario:
    """Construct a named scenario or raise a clear user-facing error."""

    try:
        return SCENARIO_TYPES[name](context, seed)
    except KeyError as error:
        choices = ", ".join(sorted(SCENARIO_TYPES))
        raise ValueError(
            f"Unknown scenario '{name}'. Choose one of: {choices}"
        ) from error
