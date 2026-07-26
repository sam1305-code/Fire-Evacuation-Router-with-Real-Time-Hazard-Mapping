"""Small immutable state transitions for sequence and last-known-good support."""

from datetime import datetime

from evacuation_router.models.hazard import (
    HazardEvaluation,
    LastKnownGoodDecision,
    NodeTelemetryState,
)
from evacuation_router.models.telemetry import TelemetryPayload


class TelemetrySequenceError(ValueError):
    """Raised when telemetry does not advance the accepted sequence."""


def is_sequence_acceptable(state: NodeTelemetryState, sequence_number: int) -> bool:
    """Return whether a sequence strictly advances the node state."""

    return (
        state.last_accepted_sequence_number is None
        or sequence_number > state.last_accepted_sequence_number
    )


def accept_telemetry(
    state: NodeTelemetryState,
    telemetry: TelemetryPayload,
    *,
    server_received_at: datetime,
    hazard_result: HazardEvaluation,
) -> NodeTelemetryState:
    """Accept fully validated telemetry and advance authoritative sequence state."""

    _require_aware(server_received_at)
    if not is_sequence_acceptable(state, telemetry.sequence_number):
        raise TelemetrySequenceError(
            "sequence_number must be greater than the last accepted sequence"
        )
    if hazard_result.node_id != telemetry.node_id:
        raise ValueError(
            "hazard result node_id must match the accepted telemetry node_id"
        )
    return state.model_copy(
        update={
            "current_accepted_telemetry": telemetry,
            "last_known_good_telemetry": telemetry,
            "last_accepted_sequence_number": telemetry.sequence_number,
            "last_accepted_server_receipt_time": server_received_at,
            "last_known_good_receipt_time": server_received_at,
            "last_valid_hazard_result": hazard_result,
        }
    )


def reject_telemetry(
    state: NodeTelemetryState, _rejected_telemetry: TelemetryPayload
) -> NodeTelemetryState:
    """Leave accepted state unchanged after domain or sensor validation fails."""

    return state


def decide_last_known_good_reuse(
    state: NodeTelemetryState,
    *,
    evaluated_at: datetime,
    grace_period_ms: int,
) -> LastKnownGoodDecision:
    """Decide whether historical good telemetry remains inside its grace period."""

    _require_aware(evaluated_at)
    if grace_period_ms <= 0:
        raise ValueError("grace_period_ms must be positive")
    if (
        state.last_known_good_telemetry is None
        or state.last_known_good_receipt_time is None
    ):
        return LastKnownGoodDecision(
            may_reuse=False,
            must_be_unknown=True,
            age_ms=None,
            explanation="No last-known-good telemetry is available.",
        )
    _require_aware(state.last_known_good_receipt_time)
    age_ms = (
        evaluated_at - state.last_known_good_receipt_time
    ).total_seconds() * 1000.0
    if age_ms < 0.0:
        raise ValueError("evaluated_at must not precede last-known-good receipt time")
    may_reuse = age_ms <= grace_period_ms
    return LastKnownGoodDecision(
        may_reuse=may_reuse,
        must_be_unknown=not may_reuse,
        age_ms=age_ms,
        explanation=(
            "Last-known-good telemetry remains within the configured grace period."
            if may_reuse
            else "Last-known-good grace period has expired; state must be UNKNOWN."
        ),
    )


def _require_aware(value: datetime) -> None:
    """Reject ambiguous state timestamps."""

    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("state timestamps must include a timezone offset")
