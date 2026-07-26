"""Typed test factories for telemetry and hazard evaluation."""

from datetime import UTC, datetime
from typing import Any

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
