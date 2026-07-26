"""Unit tests for telemetry structure and facility-aware validity rules."""

from datetime import UTC, datetime
from math import inf, nan
from typing import Any

import pytest
from conftest import SAMPLE_FACILITY_PATH
from evacuation_router.models.hazard import HazardConfig
from evacuation_router.models.telemetry import TelemetryPayload
from evacuation_router.services.facility_loader import load_facility
from evacuation_router.services.hazard_evaluator import (
    TelemetryDomainValidationError,
    evaluate_node_telemetry,
)
from factories import make_telemetry
from pydantic import ValidationError

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("sequence_number", -1),
        ("device_uptime_ms", -1),
        ("occupancy", -1),
        ("temperature_c", nan),
        ("smoke_ppm", inf),
        ("flame_intensity", -inf),
    ],
)
def test_unsafe_structural_values_are_rejected(field: str, value: Any) -> None:
    """Negative counters and non-finite measurements fail strict validation."""

    with pytest.raises(ValidationError):
        make_telemetry(**{field: value})


@pytest.mark.parametrize(
    "timestamp",
    ["not-a-time", "2026-01-01T12:00:00"],
)
def test_malformed_or_naive_timestamp_is_rejected(timestamp: str) -> None:
    """Telemetry timestamps must be valid and timezone-aware."""

    with pytest.raises(ValidationError, match="observed_at"):
        make_telemetry(observed_at=timestamp)


@pytest.mark.parametrize(
    ("overrides", "code"),
    [
        ({"node_id": "unknown"}, "unknown_node"),
        ({"occupancy": 25}, "occupancy_exceeds_maximum"),
        ({"temperature_c": -100.0}, "invalid_temperature"),
        ({"smoke_ppm": -1.0}, "invalid_smoke"),
        ({"flame_intensity": 1.1}, "invalid_flame"),
    ],
)
def test_facility_and_config_dependent_values_are_rejected(
    hazard_config: HazardConfig, overrides: dict[str, Any], code: str
) -> None:
    """Node, occupancy, and physical ranges use loaded configuration."""

    telemetry = make_telemetry(observed_at=NOW, **overrides)

    with pytest.raises(TelemetryDomainValidationError) as captured:
        evaluate_node_telemetry(
            telemetry,
            facility_graph=load_facility(SAMPLE_FACILITY_PATH),
            config=hazard_config,
            server_received_at=NOW,
            evaluated_at=NOW,
        )

    assert captured.value.code == code


def test_json_health_values_are_parsed_without_unsafe_coercion() -> None:
    """Exact enum strings are accepted while unknown states are rejected."""

    payload = make_telemetry().model_dump(mode="json")
    parsed = TelemetryPayload.model_validate(payload)
    assert parsed.sensor_health.value == "HEALTHY"

    payload["sensor_health"] = "BROKEN"
    with pytest.raises(ValidationError):
        TelemetryPayload.model_validate(payload)
