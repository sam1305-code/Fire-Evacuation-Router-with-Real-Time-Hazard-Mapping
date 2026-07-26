"""Unit tests for deterministic freshness assessment."""

from datetime import UTC, datetime, timedelta

import pytest
from evacuation_router.core.freshness import FreshnessError, evaluate_freshness
from evacuation_router.models.hazard import FreshnessState, HazardConfig
from factories import make_telemetry

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("age_ms", "expected_state"),
    [
        (1000, FreshnessState.FRESH),
        (6000, FreshnessState.STALE),
        (16000, FreshnessState.EXPIRED),
    ],
)
def test_freshness_states_are_deterministic(
    hazard_config: HazardConfig, age_ms: int, expected_state: FreshnessState
) -> None:
    """Injected evaluation times produce stable age classifications."""

    telemetry = make_telemetry(observed_at=NOW - timedelta(milliseconds=age_ms))
    result = evaluate_freshness(
        telemetry,
        server_received_at=NOW - timedelta(milliseconds=age_ms),
        evaluated_at=NOW,
        config=hazard_config,
    )

    assert result.age_ms == age_ms
    assert result.state is expected_state
    assert 0.0 <= result.confidence <= 1.0


def test_future_timestamp_within_tolerance_is_fresh(
    hazard_config: HazardConfig,
) -> None:
    """Small device clock skew is tolerated while server age remains authoritative."""

    telemetry = make_telemetry(observed_at=NOW + timedelta(seconds=1))
    result = evaluate_freshness(
        telemetry, server_received_at=NOW, evaluated_at=NOW, config=hazard_config
    )

    assert result.age_ms == 0.0
    assert result.state is FreshnessState.FRESH


def test_future_timestamp_beyond_tolerance_is_rejected(
    hazard_config: HazardConfig,
) -> None:
    """Excessive future device timestamps are not silently trusted."""

    telemetry = make_telemetry(observed_at=NOW + timedelta(seconds=3))

    with pytest.raises(FreshnessError, match="future clock-skew"):
        evaluate_freshness(
            telemetry, server_received_at=NOW, evaluated_at=NOW, config=hazard_config
        )


def test_server_receipt_age_cannot_be_hidden_by_device_timestamp(
    hazard_config: HazardConfig,
) -> None:
    """A newer device timestamp cannot make old server-held data fresh."""

    telemetry = make_telemetry(observed_at=NOW)
    result = evaluate_freshness(
        telemetry,
        server_received_at=NOW - timedelta(seconds=20),
        evaluated_at=NOW,
        config=hazard_config,
    )

    assert result.state is FreshnessState.EXPIRED
    assert result.age_ms == 20000.0
