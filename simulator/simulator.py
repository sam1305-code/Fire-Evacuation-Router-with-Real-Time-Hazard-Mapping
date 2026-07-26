"""Deterministic multi-node scenario simulator independent of backend internals."""

from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from simulator.node import CommunicationHealth, SimulatedNode
from simulator.scenarios import Scenario, ScenarioContext, create_scenario

SIMULATION_EPOCH = datetime(2026, 1, 1, tzinfo=UTC)


class FireEvacuationSimulator:
    """Advance every configured facility node through a seeded scenario."""

    def __init__(
        self,
        facility: Mapping[str, Any],
        scenario_name: str,
        *,
        seed: int = 1,
        tick_duration_ms: int = 1000,
        started_at: datetime | None = None,
    ) -> None:
        if tick_duration_ms <= 0:
            raise ValueError("tick_duration_ms must be positive")
        self.tick_duration_ms = tick_duration_ms
        self.started_at = started_at or SIMULATION_EPOCH
        if self.started_at.tzinfo is None or self.started_at.utcoffset() is None:
            raise ValueError("started_at must include a timezone offset")
        facility_nodes = facility.get("nodes")
        if not isinstance(facility_nodes, list) or not facility_nodes:
            raise ValueError("facility must contain a non-empty nodes array")
        self.nodes = {
            str(item["id"]): SimulatedNode(
                node_id=str(item["id"]),
                initial_occupancy=int(item["initial_occupancy"]),
                maximum_occupancy=int(item["maximum_occupancy"]),
            )
            for item in facility_nodes
        }
        context = ScenarioContext(
            node_ids=tuple(self.nodes),
            corridor_ids=tuple(
                str(item["id"])
                for item in facility_nodes
                if item["node_type"] in {"CORRIDOR", "JUNCTION", "STAIRWELL"}
            ),
            exit_ids=tuple(str(value) for value in facility.get("exits", [])),
            occupied_ids=tuple(
                str(item["id"])
                for item in facility_nodes
                if int(item["initial_occupancy"]) > 0
            ),
        )
        self.scenario: Scenario = create_scenario(scenario_name, context, seed)
        self.tick_number = 0

    def tick(self) -> tuple[dict[str, Any], ...]:
        """Advance all devices and return transmit-capable payloads in stable order."""

        self.tick_number += 1
        for node in self.nodes.values():
            node.advance(self.tick_duration_ms)
        self.scenario.apply(self.tick_number, self.nodes)
        return tuple(
            node.telemetry(self.started_at)
            for node_id in sorted(self.nodes)
            if (node := self.nodes[node_id]).communication_health
            is not CommunicationHealth.OFFLINE
        )

    def reset(self) -> None:
        """Restore nodes, scenario random stream, and tick counter."""

        self.tick_number = 0
        self.scenario.reset()
        for node in self.nodes.values():
            node.reset()
