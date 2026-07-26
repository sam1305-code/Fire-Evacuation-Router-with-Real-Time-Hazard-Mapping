"""Typed test factories for telemetry and hazard evaluation."""

from datetime import UTC, datetime
from typing import Any

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.models.hazard import FreshnessState, HazardLevel
from evacuation_router.models.routing import NodeHazardInput
from evacuation_router.models.telemetry import TelemetryPayload


def make_telemetry(**overrides: Any) -> TelemetryPayload:
    """Create a valid default telemetry payload with selected overrides."""

    data: dict[str, Any] = {
        "node_id": "room-a",
        "sequence_number": 1,
        "device_uptime_ms": 1000,
        "observed_at": datetime(2026, 1, 1, 12, 0, tzinfo=UTC),
        "temperature_c": 25.0,
        "smoke_ppm": 5.0,
        "flame_intensity": 0.0,
        "occupancy": 10,
        "sensor_health": "HEALTHY",
        "communication_health": "ONLINE",
    }
    data.update(overrides)
    return TelemetryPayload.model_validate(data)


def make_node_hazard(**overrides: Any) -> NodeHazardInput:
    """Create a trusted safe routing hazard snapshot with selected overrides."""

    data: dict[str, Any] = {
        "node_id": "room-a",
        "physical_hazard": 0.0,
        "effective_hazard": 0.0,
        "confidence": 1.0,
        "hazard_level": HazardLevel.SAFE,
        "freshness_state": FreshnessState.FRESH,
    }
    data.update(overrides)
    return NodeHazardInput.model_validate(data)


def make_safe_hazards(graph: FacilityGraph) -> dict[str, NodeHazardInput]:
    """Create trusted zero-hazard snapshots for every facility node."""

    return {node.id: make_node_hazard(node_id=node.id) for node in graph.facility.nodes}
