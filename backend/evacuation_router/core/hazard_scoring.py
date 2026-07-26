"""Explainable nonlinear physical and effective hazard calculations."""

from datetime import datetime

from evacuation_router.core.confidence import calculate_confidence
from evacuation_router.core.freshness import evaluate_freshness
from evacuation_router.core.normalization import clamp, normalize_to_unit_interval
from evacuation_router.models.hazard import (
    FreshnessState,
    HazardComponents,
    HazardConfig,
    HazardEvaluation,
    HazardLevel,
    NormalizedSensorValues,
)
from evacuation_router.models.telemetry import (
    CommunicationHealth,
    SensorHealth,
    TelemetryPayload,
)


def normalize_telemetry(
    telemetry: TelemetryPayload, config: HazardConfig
) -> NormalizedSensorValues:
    """Normalize each available physical sensor signal to [0, 1]."""

    return NormalizedSensorValues(
        temperature=(
            normalize_to_unit_interval(
                telemetry.temperature_c,
                config.baseline_temperature_c,
                config.critical_temperature_c,
            )
            if telemetry.temperature_c is not None
            else None
        ),
        smoke=(
            normalize_to_unit_interval(
                telemetry.smoke_ppm,
                config.baseline_smoke_ppm,
                config.critical_smoke_ppm,
            )
            if telemetry.smoke_ppm is not None
            else None
        ),
        flame=(
            normalize_to_unit_interval(
                telemetry.flame_intensity,
                config.minimum_flame_intensity,
                config.maximum_flame_intensity,
            )
            if telemetry.flame_intensity is not None
            else None
        ),
    )


def calculate_physical_hazard(
    normalized: NormalizedSensorValues, config: HazardConfig
) -> tuple[float, HazardComponents]:
    """Calculate weighted nonlinear risk plus cross-signal reinforcement."""

    temperature = normalized.temperature or 0.0
    smoke = normalized.smoke or 0.0
    flame = normalized.flame or 0.0
    temperature_component = (
        config.temperature_weight * temperature**config.temperature_exponent
    )
    smoke_component = config.smoke_weight * smoke**config.smoke_exponent
    flame_component = config.flame_weight * flame**config.flame_exponent
    base_risk = clamp(temperature_component + smoke_component + flame_component)
    combined_signal = clamp(
        (temperature * smoke + smoke * flame + temperature * flame) / 3.0
    )
    reinforcement = clamp(config.combined_signal_reinforcement_weight * combined_signal)
    physical_hazard = clamp(base_risk + reinforcement)
    return physical_hazard, HazardComponents(
        temperature=temperature_component,
        smoke=smoke_component,
        flame=flame_component,
        base_physical_risk=base_risk,
        combined_signal=combined_signal,
        reinforcement=reinforcement,
    )


def evaluate_hazard(
    telemetry: TelemetryPayload,
    *,
    server_received_at: datetime,
    evaluated_at: datetime,
    config: HazardConfig,
) -> HazardEvaluation:
    """Evaluate physical risk, confidence, uncertainty, and final severity."""

    freshness = evaluate_freshness(
        telemetry,
        server_received_at=server_received_at,
        evaluated_at=evaluated_at,
        config=config,
    )
    normalized = normalize_telemetry(telemetry, config)
    physical_hazard, components = calculate_physical_hazard(normalized, config)
    confidence = calculate_confidence(telemetry, freshness, config)
    degraded_reasons = _degraded_reasons(telemetry, normalized, freshness.state)
    uncertainty_penalty = _uncertainty_penalty(
        telemetry, normalized, freshness.state, confidence.overall, config
    )
    effective_hazard = clamp(physical_hazard + uncertainty_penalty)
    no_physical_fields = all(
        value is None
        for value in (normalized.temperature, normalized.smoke, normalized.flame)
    )
    insufficient_trust = (
        no_physical_fields
        or freshness.state is FreshnessState.EXPIRED
        or confidence.overall < config.unknown_below_confidence
    )
    hazard_level = (
        HazardLevel.UNKNOWN
        if insufficient_trust
        else classify_hazard(effective_hazard, config)
    )
    explanation = (
        "Sensor values are normalized to [0, 1] using configurable baselines.",
        "Physical hazard uses weighted nonlinear components and cross-signal "
        "reinforcement.",
        confidence.explanation,
        "Uncertainty is the maximum confidence-gap or applicable state penalty.",
        freshness.explanation,
    )
    return HazardEvaluation(
        node_id=telemetry.node_id,
        normalized_values=normalized,
        components=components,
        physical_hazard=physical_hazard,
        confidence=confidence,
        uncertainty_penalty=uncertainty_penalty,
        effective_hazard=effective_hazard,
        hazard_level=hazard_level,
        freshness_state=freshness.state,
        reading_age_ms=freshness.age_ms,
        degraded_reasons=degraded_reasons,
        explanation=explanation,
    )


def classify_hazard(score: float, config: HazardConfig) -> HazardLevel:
    """Classify a trusted effective hazard using monotonic configured bounds."""

    if score <= config.safe_upper_bound:
        return HazardLevel.SAFE
    if score <= config.caution_upper_bound:
        return HazardLevel.CAUTION
    if score <= config.dangerous_upper_bound:
        return HazardLevel.DANGEROUS
    return HazardLevel.CRITICAL


def _uncertainty_penalty(
    telemetry: TelemetryPayload,
    normalized: NormalizedSensorValues,
    freshness: FreshnessState,
    confidence: float,
    config: HazardConfig,
) -> float:
    """Use the strongest applicable penalty to avoid additive double counting."""

    penalties = [config.unknown_data_weight * (1.0 - confidence)]
    if freshness is FreshnessState.STALE:
        penalties.append(config.stale_data_penalty)
    elif freshness is FreshnessState.EXPIRED:
        penalties.append(config.expired_data_penalty)
    if telemetry.sensor_health is SensorHealth.DEGRADED:
        penalties.append(config.degraded_sensor_penalty)
    elif telemetry.sensor_health is SensorHealth.FAILED:
        penalties.append(config.failed_sensor_penalty)
    if telemetry.communication_health is CommunicationHealth.DEGRADED:
        penalties.append(config.degraded_communication_penalty)
    elif telemetry.communication_health is CommunicationHealth.OFFLINE:
        penalties.append(config.offline_communication_penalty)
    if any(
        value is None
        for value in (normalized.temperature, normalized.smoke, normalized.flame)
    ):
        penalties.append(config.missing_value_penalty)
    return clamp(max(penalties))


def _degraded_reasons(
    telemetry: TelemetryPayload,
    normalized: NormalizedSensorValues,
    freshness: FreshnessState,
) -> tuple[str, ...]:
    """Return stable human-readable reasons for reduced trust."""

    reasons: list[str] = []
    if telemetry.sensor_health is not SensorHealth.HEALTHY:
        reasons.append(f"Sensor health is {telemetry.sensor_health.value}.")
    if telemetry.communication_health is not CommunicationHealth.ONLINE:
        reasons.append(
            f"Communication health is {telemetry.communication_health.value}."
        )
    if freshness is not FreshnessState.FRESH:
        reasons.append(f"Telemetry freshness is {freshness.value}.")
    missing = [
        name
        for name, value in (
            ("temperature_c", normalized.temperature),
            ("smoke_ppm", normalized.smoke),
            ("flame_intensity", normalized.flame),
        )
        if value is None
    ]
    if missing:
        reasons.append("Missing sensor fields: " + ", ".join(missing) + ".")
    return tuple(reasons)
