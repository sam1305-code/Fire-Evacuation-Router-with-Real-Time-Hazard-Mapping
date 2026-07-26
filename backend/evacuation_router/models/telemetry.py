"""Immutable telemetry models for individual facility nodes."""

from datetime import datetime
from enum import StrEnum
from math import isfinite
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator

from evacuation_router.models.facility import Identifier

NonNegativeInteger = Annotated[int, Field(ge=0)]
FiniteFloat = Annotated[float, Field(allow_inf_nan=False)]


class SensorHealth(StrEnum):
    """Self-reported health of a node's sensing subsystem."""

    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    FAILED = "FAILED"


class CommunicationHealth(StrEnum):
    """Health of the node's communication path."""

    ONLINE = "ONLINE"
    DEGRADED = "DEGRADED"
    OFFLINE = "OFFLINE"


class TelemetryPayload(BaseModel):
    """A strict, immutable sensor reading received from one facility node."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    node_id: Identifier
    sequence_number: NonNegativeInteger
    device_uptime_ms: NonNegativeInteger
    observed_at: datetime
    temperature_c: FiniteFloat | None
    smoke_ppm: FiniteFloat | None
    flame_intensity: FiniteFloat | None
    occupancy: NonNegativeInteger
    sensor_health: SensorHealth
    communication_health: CommunicationHealth

    @field_validator("sensor_health", mode="before")
    @classmethod
    def parse_sensor_health(cls, value: Any) -> Any:
        """Convert an exact JSON sensor-health string."""

        if isinstance(value, str):
            return SensorHealth(value)
        return value

    @field_validator("communication_health", mode="before")
    @classmethod
    def parse_communication_health(cls, value: Any) -> Any:
        """Convert an exact JSON communication-health string."""

        if isinstance(value, str):
            return CommunicationHealth(value)
        return value

    @field_validator("observed_at", mode="before")
    @classmethod
    def parse_timestamp(cls, value: Any) -> Any:
        """Parse an ISO-8601 string while rejecting malformed timestamps."""

        if not isinstance(value, str):
            return value
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(
                "observed_at must be a valid ISO-8601 timestamp"
            ) from error

    @field_validator("observed_at")
    @classmethod
    def timestamp_must_be_timezone_aware(cls, value: datetime) -> datetime:
        """Reject ambiguous device timestamps without a UTC offset."""

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("observed_at must include a timezone offset")
        return value

    @field_validator("temperature_c", "smoke_ppm", "flame_intensity")
    @classmethod
    def sensor_value_must_be_finite(cls, value: float | None) -> float | None:
        """Reject non-finite sensor values before any calculation."""

        if value is not None and not isfinite(value):
            raise ValueError("sensor value must be finite")
        return value
