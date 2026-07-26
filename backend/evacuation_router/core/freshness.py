"""Deterministic telemetry freshness evaluation."""

from datetime import datetime, timedelta

from evacuation_router.models.hazard import (
    FreshnessEvaluation,
    FreshnessState,
    HazardConfig,
)
from evacuation_router.models.telemetry import TelemetryPayload


class FreshnessError(ValueError):
    """Raised when freshness cannot be evaluated safely."""


def evaluate_freshness(
    telemetry: TelemetryPayload,
    *,
    server_received_at: datetime,
    evaluated_at: datetime,
    config: HazardConfig,
) -> FreshnessEvaluation:
    """Evaluate age using both server receipt and device observation timestamps."""

    _require_aware(server_received_at, "server_received_at")
    _require_aware(evaluated_at, "evaluated_at")
    server_age_ms = _milliseconds(evaluated_at - server_received_at)
    if server_age_ms < 0.0:
        raise FreshnessError("evaluated_at must not precede server_received_at")

    observation_age_ms = _milliseconds(evaluated_at - telemetry.observed_at)
    if observation_age_ms < -config.allowed_future_clock_skew_ms:
        raise FreshnessError(
            "observed_at exceeds the allowed future clock-skew tolerance"
        )
    age_ms = max(server_age_ms, observation_age_ms, 0.0)

    if age_ms <= config.stale_after_ms:
        state = FreshnessState.FRESH
        penalty = 0.0
        explanation = "Reading is within the configured fresh-data window."
    elif age_ms <= config.expired_after_ms:
        state = FreshnessState.STALE
        penalty = config.stale_data_penalty
        explanation = "Reading is stale and retained with reduced confidence."
    else:
        state = FreshnessState.EXPIRED
        penalty = config.expired_data_penalty
        explanation = "Reading is expired and cannot be classified as normally trusted."

    return FreshnessEvaluation(
        age_ms=age_ms,
        state=state,
        confidence=1.0 - penalty,
        penalty=penalty,
        explanation=explanation,
    )


def _require_aware(value: datetime, name: str) -> None:
    """Require a timezone-aware datetime at calculation boundaries."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise FreshnessError(f"{name} must include a timezone offset")


def _milliseconds(delta: timedelta) -> float:
    """Convert a time delta to milliseconds."""

    return delta.total_seconds() * 1000.0
