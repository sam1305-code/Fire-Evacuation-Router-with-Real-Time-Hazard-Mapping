"""Immutable configuration and result models for hazard evaluation."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, model_validator

from evacuation_router.models.telemetry import TelemetryPayload

UnitInterval = Annotated[float, Field(ge=0.0, le=1.0, allow_inf_nan=False)]
FiniteFloat = Annotated[float, Field(allow_inf_nan=False)]
NonNegativeFloat = Annotated[float, Field(ge=0.0, allow_inf_nan=False)]
PositiveFloat = Annotated[float, Field(gt=0.0, allow_inf_nan=False)]
PositiveInteger = Annotated[int, Field(gt=0)]


class FreshnessState(StrEnum):
    """Age classification for telemetry used during evaluation."""

    FRESH = "FRESH"
    STALE = "STALE"
    EXPIRED = "EXPIRED"


class HazardLevel(StrEnum):
    """Human-readable classification of an effective hazard score."""

    SAFE = "SAFE"
    CAUTION = "CAUTION"
    DANGEROUS = "DANGEROUS"
    CRITICAL = "CRITICAL"
    UNKNOWN = "UNKNOWN"


class HazardConfig(BaseModel):
    """Validated engineering-demo parameters for sensor fusion."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    baseline_temperature_c: FiniteFloat
    critical_temperature_c: FiniteFloat
    minimum_valid_temperature_c: FiniteFloat
    maximum_valid_temperature_c: FiniteFloat
    baseline_smoke_ppm: NonNegativeFloat
    critical_smoke_ppm: PositiveFloat
    maximum_valid_smoke_ppm: PositiveFloat
    minimum_flame_intensity: NonNegativeFloat
    maximum_flame_intensity: PositiveFloat

    temperature_weight: UnitInterval
    smoke_weight: UnitInterval
    flame_weight: UnitInterval
    combined_signal_reinforcement_weight: UnitInterval
    temperature_exponent: PositiveFloat
    smoke_exponent: PositiveFloat
    flame_exponent: PositiveFloat

    stale_after_ms: PositiveInteger
    expired_after_ms: PositiveInteger
    last_known_good_grace_period_ms: PositiveInteger
    allowed_future_clock_skew_ms: NonNegativeFloat

    healthy_sensor_confidence: UnitInterval
    degraded_sensor_confidence: UnitInterval
    failed_sensor_confidence: UnitInterval
    online_communication_confidence: UnitInterval
    degraded_communication_confidence: UnitInterval
    offline_communication_confidence: UnitInterval

    unknown_data_weight: UnitInterval
    stale_data_penalty: UnitInterval
    expired_data_penalty: UnitInterval
    degraded_sensor_penalty: UnitInterval
    failed_sensor_penalty: UnitInterval
    degraded_communication_penalty: UnitInterval
    offline_communication_penalty: UnitInterval
    missing_value_penalty: UnitInterval

    safe_upper_bound: UnitInterval
    caution_upper_bound: UnitInterval
    dangerous_upper_bound: UnitInterval
    unknown_below_confidence: UnitInterval

    @model_validator(mode="after")
    def validate_consistency(self) -> "HazardConfig":
        """Validate ranges, ordered thresholds, and normalized weights."""

        errors: list[str] = []
        if self.baseline_temperature_c >= self.critical_temperature_c:
            errors.append("baseline_temperature_c must be below critical_temperature_c")
        if self.minimum_valid_temperature_c > self.baseline_temperature_c:
            errors.append(
                "minimum_valid_temperature_c must not exceed baseline_temperature_c"
            )
        if self.maximum_valid_temperature_c < self.critical_temperature_c:
            errors.append(
                "maximum_valid_temperature_c must not be below critical_temperature_c"
            )
        if self.baseline_smoke_ppm >= self.critical_smoke_ppm:
            errors.append("baseline_smoke_ppm must be below critical_smoke_ppm")
        if self.maximum_valid_smoke_ppm < self.critical_smoke_ppm:
            errors.append(
                "maximum_valid_smoke_ppm must not be below critical_smoke_ppm"
            )
        if self.minimum_flame_intensity >= self.maximum_flame_intensity:
            errors.append(
                "minimum_flame_intensity must be below maximum_flame_intensity"
            )
        weight_sum = self.temperature_weight + self.smoke_weight + self.flame_weight
        if abs(weight_sum - 1.0) > 1e-9:
            errors.append("primary sensor weights must sum to 1.0")
        if self.stale_after_ms >= self.expired_after_ms:
            errors.append("stale_after_ms must be below expired_after_ms")
        if not (
            self.safe_upper_bound
            < self.caution_upper_bound
            < self.dangerous_upper_bound
            < 1.0
        ):
            errors.append(
                "hazard bounds must increase and dangerous_upper_bound must be below 1"
            )
        if errors:
            raise ValueError("; ".join(errors))
        return self


class FreshnessEvaluation(BaseModel):
    """Deterministic age assessment for one telemetry reading."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    age_ms: NonNegativeFloat
    state: FreshnessState
    confidence: UnitInterval
    penalty: UnitInterval
    explanation: str


class NormalizedSensorValues(BaseModel):
    """Available sensor values normalized to the closed interval [0, 1]."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    temperature: UnitInterval | None
    smoke: UnitInterval | None
    flame: UnitInterval | None


class HazardComponents(BaseModel):
    """Explainable contributions to physical hazard."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    temperature: UnitInterval
    smoke: UnitInterval
    flame: UnitInterval
    base_physical_risk: UnitInterval
    combined_signal: UnitInterval
    reinforcement: UnitInterval


class ConfidenceFactors(BaseModel):
    """Individual factors multiplied to obtain overall confidence."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    sensor_health: UnitInterval
    communication_health: UnitInterval
    freshness: UnitInterval
    field_completeness: UnitInterval
    field_validity: UnitInterval


class ConfidenceEvaluation(BaseModel):
    """Overall confidence and its explainable factors."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    overall: UnitInterval
    factors: ConfidenceFactors
    explanation: str


class HazardEvaluation(BaseModel):
    """Complete result of isolated telemetry hazard evaluation."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    node_id: str
    normalized_values: NormalizedSensorValues
    components: HazardComponents
    physical_hazard: UnitInterval
    confidence: ConfidenceEvaluation
    uncertainty_penalty: UnitInterval
    effective_hazard: UnitInterval
    hazard_level: HazardLevel
    freshness_state: FreshnessState
    reading_age_ms: NonNegativeFloat
    degraded_reasons: tuple[str, ...]
    explanation: tuple[str, ...]


class LastKnownGoodDecision(BaseModel):
    """Decision describing whether historical telemetry may be reused."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    may_reuse: bool
    must_be_unknown: bool
    age_ms: NonNegativeFloat | None
    explanation: str


class NodeTelemetryState(BaseModel):
    """Immutable accepted and last-known-good telemetry state for one node."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    current_accepted_telemetry: TelemetryPayload | None = None
    last_known_good_telemetry: TelemetryPayload | None = None
    last_accepted_sequence_number: int | None = None
    last_accepted_server_receipt_time: datetime | None = None
    last_known_good_receipt_time: datetime | None = None
    last_valid_hazard_result: HazardEvaluation | None = None
