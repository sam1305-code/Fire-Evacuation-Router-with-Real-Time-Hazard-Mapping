"""Unit tests for nonlinear physical, confidence, and effective hazard scoring."""

from datetime import UTC, datetime, timedelta

import pytest
from evacuation_router.core.confidence import calculate_confidence
from evacuation_router.core.freshness import evaluate_freshness
from evacuation_router.core.hazard_scoring import (
    calculate_physical_hazard,
    evaluate_hazard,
    normalize_telemetry,
)
from evacuation_router.models.hazard import (
    FreshnessState,
    HazardConfig,
    HazardLevel,
    NormalizedSensorValues,
)
from factories import make_telemetry

NOW = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize(
    ("overrides", "component"),
    [
        ({}, "safe"),
        ({"temperature_c": 100.0}, "temperature"),
        ({"smoke_ppm": 1200.0}, "smoke"),
        ({"flame_intensity": 1.0}, "flame"),
    ],
)
def test_single_signal_physical_hazard(
    hazard_config: HazardConfig, overrides: dict[str, float], component: str
) -> None:
    """Each nonlinear sensor component contributes independently."""

    telemetry = make_telemetry(observed_at=NOW, **overrides)
    normalized = normalize_telemetry(telemetry, hazard_config)
    physical, components = calculate_physical_hazard(normalized, hazard_config)

    if component == "safe":
        assert physical == 0.0
    else:
        assert getattr(components, component) > 0.0
        assert physical > 0.0


def test_combined_temperature_and_smoke_receive_reinforcement(
    hazard_config: HazardConfig,
) -> None:
    """Correlated temperature and smoke evidence increases physical risk."""

    normalized = NormalizedSensorValues(temperature=1.0, smoke=1.0, flame=0.0)
    physical, components = calculate_physical_hazard(normalized, hazard_config)

    assert components.combined_signal > 0.0
    assert components.reinforcement > 0.0
    assert physical > components.base_physical_risk


def test_reinforcement_configuration_changes_score(
    hazard_config: HazardConfig,
) -> None:
    """The reinforcement weight is independently configurable."""

    normalized = NormalizedSensorValues(temperature=0.8, smoke=0.8, flame=0.0)
    reinforced, _ = calculate_physical_hazard(normalized, hazard_config)
    no_reinforcement, _ = calculate_physical_hazard(
        normalized,
        hazard_config.model_copy(update={"combined_signal_reinforcement_weight": 0.0}),
    )

    assert reinforced > no_reinforcement


def test_all_high_signals_clamp_final_physical_score(
    hazard_config: HazardConfig,
) -> None:
    """All maximum signals cannot push physical hazard above one."""

    physical, _ = calculate_physical_hazard(
        NormalizedSensorValues(temperature=1.0, smoke=1.0, flame=1.0),
        hazard_config,
    )

    assert physical == 1.0


def test_nonlinear_temperature_component_escalates(
    hazard_config: HazardConfig,
) -> None:
    """The configured exponent makes the component nonlinear rather than binary."""

    _, middle = calculate_physical_hazard(
        NormalizedSensorValues(temperature=0.5, smoke=0.0, flame=0.0),
        hazard_config,
    )
    _, high = calculate_physical_hazard(
        NormalizedSensorValues(temperature=1.0, smoke=0.0, flame=0.0),
        hazard_config,
    )

    assert high.temperature > 2.0 * middle.temperature


@pytest.mark.parametrize(
    ("telemetry_overrides", "age_ms"),
    [
        ({}, 0),
        ({"sensor_health": "DEGRADED"}, 0),
        ({"sensor_health": "FAILED"}, 0),
        ({"communication_health": "DEGRADED"}, 0),
        ({"communication_health": "OFFLINE"}, 0),
        ({}, 6000),
        ({}, 16000),
        ({"temperature_c": None}, 0),
    ],
)
def test_confidence_factors_stay_in_unit_interval(
    hazard_config: HazardConfig,
    telemetry_overrides: dict[str, object],
    age_ms: int,
) -> None:
    """Health, communication, freshness, and missing fields reduce confidence."""

    observed_at = NOW - timedelta(milliseconds=age_ms)
    telemetry = make_telemetry(observed_at=observed_at, **telemetry_overrides)
    freshness = evaluate_freshness(
        telemetry,
        server_received_at=observed_at,
        evaluated_at=NOW,
        config=hazard_config,
    )
    confidence = calculate_confidence(telemetry, freshness, hazard_config)

    assert 0.0 <= confidence.overall <= 1.0
    if telemetry_overrides or age_ms:
        assert confidence.overall < 1.0
    else:
        assert confidence.overall == 1.0


def test_uncertainty_raises_effective_hazard(
    hazard_config: HazardConfig,
) -> None:
    """Reduced confidence conservatively raises a low physical score."""

    result = evaluate_hazard(
        make_telemetry(observed_at=NOW, sensor_health="DEGRADED"),
        server_received_at=NOW,
        evaluated_at=NOW,
        config=hazard_config,
    )

    assert result.uncertainty_penalty > 0.0
    assert result.effective_hazard > result.physical_hazard


def test_failed_sensor_never_produces_artificial_safety(
    hazard_config: HazardConfig,
) -> None:
    """A failed sensor produces conservative uncertainty and UNKNOWN classification."""

    result = evaluate_hazard(
        make_telemetry(observed_at=NOW, sensor_health="FAILED"),
        server_received_at=NOW,
        evaluated_at=NOW,
        config=hazard_config,
    )

    assert result.effective_hazard >= hazard_config.failed_sensor_penalty
    assert result.hazard_level is HazardLevel.UNKNOWN


def test_stale_dangerous_reading_remains_dangerous(
    hazard_config: HazardConfig,
) -> None:
    """Staleness does not erase strong physical evidence."""

    observed_at = NOW - timedelta(seconds=10)
    result = evaluate_hazard(
        make_telemetry(observed_at=observed_at, temperature_c=100.0, smoke_ppm=1200.0),
        server_received_at=NOW,
        evaluated_at=NOW,
        config=hazard_config,
    )

    assert result.freshness_state is FreshnessState.STALE
    assert result.hazard_level in (HazardLevel.DANGEROUS, HazardLevel.CRITICAL)


def test_expired_low_reading_is_unknown_and_elevated(
    hazard_config: HazardConfig,
) -> None:
    """Expired benign values cannot be classified as safe."""

    observed_at = NOW - timedelta(seconds=20)
    result = evaluate_hazard(
        make_telemetry(observed_at=observed_at),
        server_received_at=NOW,
        evaluated_at=NOW,
        config=hazard_config,
    )

    assert result.hazard_level is HazardLevel.UNKNOWN
    assert result.effective_hazard >= hazard_config.expired_data_penalty


def test_all_missing_sensor_values_are_unknown_not_safe(
    hazard_config: HazardConfig,
) -> None:
    """Complete absence of physical evidence triggers conservative UNKNOWN."""

    result = evaluate_hazard(
        make_telemetry(
            observed_at=NOW,
            temperature_c=None,
            smoke_ppm=None,
            flame_intensity=None,
        ),
        server_received_at=NOW,
        evaluated_at=NOW,
        config=hazard_config,
    )

    assert result.hazard_level is HazardLevel.UNKNOWN
    assert result.effective_hazard > hazard_config.safe_upper_bound
