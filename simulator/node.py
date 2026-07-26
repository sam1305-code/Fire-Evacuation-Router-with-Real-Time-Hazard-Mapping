"""Independent deterministic ESP32-like simulated sensor node."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Any


class SensorHealth(StrEnum):
    """Wire-compatible simulated sensor health."""

    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"


class CommunicationHealth(StrEnum):
    """Wire-compatible simulated communication health."""

    ONLINE = "ONLINE"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"


@dataclass(slots=True)
class SimulatedNode:
    """Mutable local device state converted to strict telemetry at each tick."""

    node_id: str
    initial_occupancy: int
    maximum_occupancy: int
    sequence_number: int = 0
    uptime_ms: int = 0
    temperature_c: float = 22.0
    smoke_ppm: float = 3.0
    flame_intensity: float = 0.0
    occupancy: int = 0
    sensor_health: SensorHealth = SensorHealth.HEALTHY
    communication_health: CommunicationHealth = CommunicationHealth.ONLINE

    def __post_init__(self) -> None:
        self.occupancy = self.initial_occupancy

    def advance(self, tick_duration_ms: int) -> None:
        """Advance device counters exactly once per simulated tick."""

        self.sequence_number += 1
        self.uptime_ms += tick_duration_ms

    def reset(self) -> None:
        """Restore deterministic boot state."""

        self.sequence_number = 0
        self.uptime_ms = 0
        self.temperature_c = 22.0
        self.smoke_ppm = 3.0
        self.flame_intensity = 0.0
        self.occupancy = self.initial_occupancy
        self.sensor_health = SensorHealth.HEALTHY
        self.communication_health = CommunicationHealth.ONLINE

    def telemetry(self, started_at: datetime) -> dict[str, Any]:
        """Build a JSON-compatible payload matching `POST /api/telemetry`."""

        observed_at = started_at + timedelta(milliseconds=self.uptime_ms)
        return {
            "node_id": self.node_id,
            "sequence_number": self.sequence_number,
            "device_uptime_ms": self.uptime_ms,
            "observed_at": observed_at.isoformat(),
            "temperature_c": round(self.temperature_c, 3),
            "smoke_ppm": round(self.smoke_ppm, 3),
            "flame_intensity": round(self.flame_intensity, 4),
            "occupancy": self.occupancy,
            "sensor_health": self.sensor_health.value,
            "communication_health": self.communication_health.value,
        }
