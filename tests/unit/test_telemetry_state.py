"""Unit tests for accepted sequence and last-known-good state transitions."""

from datetime import UTC, datetime, timedelta

import pytest
from evacuation_router.core.hazard_scoring import evaluate_hazard
from evacuation_router.core.telemetry_state import (
    TelemetrySequenceError,
    accept_telemetry,
    decide_last_known_good_reuse,
    reject_telemetry,
)
from evacuation_router.models.hazard import HazardConfig, NodeTelemetryState
from evacuation_router.models.telemetry import TelemetryPayload
from factories import make_telemetry
from pydantic import ValidationError

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


def test_invalid_sequence_ten_does_not_advance_accepted_sequence() -> None:
    """A rejected domain-invalid packet leaves authoritative state untouched."""

    state = NodeTelemetryState()
    invalid = make_telemetry(observed_at=NOW, sequence_number=10, occupancy=25)

    rejected = reject_telemetry(state, invalid)

    assert rejected is state
    assert rejected.last_accepted_sequence_number is None
    assert rejected.current_accepted_telemetry is None


def test_corrected_sequence_ten_is_accepted_after_rejection(
    hazard_config: HazardConfig,
) -> None:
    """Rejecting sequence 10 does not block a corrected retransmission of 10."""

    state = reject_telemetry(
        NodeTelemetryState(),
        make_telemetry(observed_at=NOW, sequence_number=10, occupancy=25),
    )
    corrected = make_telemetry(observed_at=NOW, sequence_number=10, occupancy=10)

    accepted = _accept(state, corrected, hazard_config)

    assert accepted.last_accepted_sequence_number == 10
    assert accepted.current_accepted_telemetry == corrected
    assert accepted.last_known_good_telemetry == corrected


def test_duplicate_accepted_sequence_ten_is_rejected(
    hazard_config: HazardConfig,
) -> None:
    """A sequence that was accepted successfully is deterministically rejected."""

    telemetry = make_telemetry(observed_at=NOW, sequence_number=10)
    state = _accept(NodeTelemetryState(), telemetry, hazard_config)

    with pytest.raises(TelemetrySequenceError, match="greater than"):
        _accept(state, telemetry, hazard_config)


def test_older_sequence_nine_is_rejected_after_ten(
    hazard_config: HazardConfig,
) -> None:
    """Packets older than the authoritative accepted sequence are rejected."""

    state = _accept(
        NodeTelemetryState(),
        make_telemetry(observed_at=NOW, sequence_number=10),
        hazard_config,
    )

    with pytest.raises(TelemetrySequenceError, match="greater than"):
        _accept(
            state,
            make_telemetry(observed_at=NOW, sequence_number=9),
            hazard_config,
        )


def test_invalid_sequence_eleven_does_not_overwrite_last_known_good(
    hazard_config: HazardConfig,
) -> None:
    """Rejected sequence 11 preserves all data accepted from sequence 10."""

    accepted_ten = make_telemetry(observed_at=NOW, sequence_number=10)
    state = _accept(NodeTelemetryState(), accepted_ten, hazard_config)
    invalid_eleven = make_telemetry(observed_at=NOW, sequence_number=11, occupancy=25)

    rejected = reject_telemetry(state, invalid_eleven)

    assert rejected is state
    assert rejected.last_accepted_sequence_number == 10
    assert rejected.current_accepted_telemetry == accepted_ten
    assert rejected.last_known_good_telemetry == accepted_ten
    assert rejected.last_valid_hazard_result == state.last_valid_hazard_result


def test_valid_sequence_eleven_is_accepted_after_invalid_eleven(
    hazard_config: HazardConfig,
) -> None:
    """A corrected sequence 11 advances state after an invalid 11 was rejected."""

    state = _accept(
        NodeTelemetryState(),
        make_telemetry(observed_at=NOW, sequence_number=10),
        hazard_config,
    )
    state_after_rejection = reject_telemetry(
        state,
        make_telemetry(observed_at=NOW, sequence_number=11, occupancy=25),
    )
    corrected_eleven = make_telemetry(observed_at=NOW, sequence_number=11, occupancy=10)

    accepted = _accept(state_after_rejection, corrected_eleven, hazard_config)

    assert accepted.last_accepted_sequence_number == 11
    assert accepted.current_accepted_telemetry == corrected_eleven
    assert accepted.last_known_good_telemetry == corrected_eleven


def test_state_remains_immutable(hazard_config: HazardConfig) -> None:
    """Transitions return new models and frozen state rejects assignment."""

    original = NodeTelemetryState()
    telemetry = make_telemetry(observed_at=NOW, sequence_number=10)
    accepted = _accept(original, telemetry, hazard_config)

    assert accepted is not original
    assert original.last_accepted_sequence_number is None
    with pytest.raises(ValidationError, match="frozen"):
        accepted.last_accepted_sequence_number = 11


def test_last_known_good_grace_period_and_expiry(
    hazard_config: HazardConfig,
) -> None:
    """Historical good data is reusable only inside its configured grace period."""

    state = _accept(
        NodeTelemetryState(),
        make_telemetry(observed_at=NOW, sequence_number=10),
        hazard_config,
    )
    inside = decide_last_known_good_reuse(
        state,
        evaluated_at=NOW + timedelta(milliseconds=9999),
        grace_period_ms=hazard_config.last_known_good_grace_period_ms,
    )
    outside = decide_last_known_good_reuse(
        state,
        evaluated_at=NOW + timedelta(milliseconds=10001),
        grace_period_ms=hazard_config.last_known_good_grace_period_ms,
    )

    assert inside.may_reuse and not inside.must_be_unknown
    assert not outside.may_reuse and outside.must_be_unknown


def _accept(
    state: NodeTelemetryState,
    telemetry: TelemetryPayload,
    config: HazardConfig,
) -> NodeTelemetryState:
    """Evaluate and accept one valid telemetry packet for state tests."""

    result = evaluate_hazard(
        telemetry, server_received_at=NOW, evaluated_at=NOW, config=config
    )
    return accept_telemetry(
        state,
        telemetry,
        server_received_at=NOW,
        hazard_result=result,
    )
