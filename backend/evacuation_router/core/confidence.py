"""Explainable multiplicative confidence calculation."""

from math import prod

from evacuation_router.core.normalization import clamp
from evacuation_router.models.hazard import (
    ConfidenceEvaluation,
    ConfidenceFactors,
    FreshnessEvaluation,
    HazardConfig,
)
from evacuation_router.models.telemetry import (
    CommunicationHealth,
    SensorHealth,
    TelemetryPayload,
)


def calculate_confidence(
    telemetry: TelemetryPayload,
    freshness: FreshnessEvaluation,
    config: HazardConfig,
) -> ConfidenceEvaluation:
    """Multiply independent trust factors into an overall confidence score."""

    sensor_factor = {
        SensorHealth.HEALTHY: config.healthy_sensor_confidence,
        SensorHealth.DEGRADED: config.degraded_sensor_confidence,
        SensorHealth.FAILED: config.failed_sensor_confidence,
    }[telemetry.sensor_health]
    communication_factor = {
        CommunicationHealth.ONLINE: config.online_communication_confidence,
        CommunicationHealth.DEGRADED: config.degraded_communication_confidence,
        CommunicationHealth.OFFLINE: config.offline_communication_confidence,
    }[telemetry.communication_health]
    present_fields = sum(
        value is not None
        for value in (
            telemetry.temperature_c,
            telemetry.smoke_ppm,
            telemetry.flame_intensity,
        )
    )
    completeness = present_fields / 3.0
    factors = ConfidenceFactors(
        sensor_health=sensor_factor,
        communication_health=communication_factor,
        freshness=freshness.confidence,
        field_completeness=completeness,
        field_validity=1.0,
    )
    overall = clamp(
        prod(
            (
                factors.sensor_health,
                factors.communication_health,
                factors.freshness,
                factors.field_completeness,
                factors.field_validity,
            )
        )
    )
    return ConfidenceEvaluation(
        overall=overall,
        factors=factors,
        explanation=(
            "Confidence is the product of sensor health, communication health, "
            "freshness, field completeness, and field validity factors."
        ),
    )
