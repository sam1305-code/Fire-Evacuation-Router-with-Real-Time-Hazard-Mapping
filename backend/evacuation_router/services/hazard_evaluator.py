"""Application service for isolated facility-aware hazard evaluation."""

from datetime import datetime

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.core.freshness import FreshnessError
from evacuation_router.core.hazard_scoring import evaluate_hazard
from evacuation_router.models.hazard import HazardConfig, HazardEvaluation
from evacuation_router.models.telemetry import TelemetryPayload


class TelemetryDomainValidationError(ValueError):
    """Raised when typed telemetry is incompatible with facility or sensor rules."""

    def __init__(self, code: str, message: str) -> None:
        """Create a structured domain validation failure."""

        self.code = code
        self.message = message
        super().__init__(message)


def evaluate_node_telemetry(
    telemetry: TelemetryPayload,
    *,
    facility_graph: FacilityGraph,
    config: HazardConfig,
    server_received_at: datetime,
    evaluated_at: datetime,
) -> HazardEvaluation:
    """Validate node context and calculate one non-persistent hazard result."""

    try:
        node = facility_graph.node(telemetry.node_id)
    except KeyError as error:
        raise TelemetryDomainValidationError(
            "unknown_node",
            f"Telemetry node_id '{telemetry.node_id}' is not in the active facility.",
        ) from error
    if telemetry.occupancy > node.maximum_occupancy:
        raise TelemetryDomainValidationError(
            "occupancy_exceeds_maximum",
            f"occupancy {telemetry.occupancy} exceeds node '{node.id}' maximum "
            f"occupancy {node.maximum_occupancy}",
        )
    _validate_sensor_ranges(telemetry, config)
    try:
        return evaluate_hazard(
            telemetry,
            server_received_at=server_received_at,
            evaluated_at=evaluated_at,
            config=config,
        )
    except FreshnessError as error:
        raise TelemetryDomainValidationError("invalid_freshness", str(error)) from error


def _validate_sensor_ranges(telemetry: TelemetryPayload, config: HazardConfig) -> None:
    """Reject physically impossible or unsupported sensor values explicitly."""

    if telemetry.temperature_c is not None and not (
        config.minimum_valid_temperature_c
        <= telemetry.temperature_c
        <= config.maximum_valid_temperature_c
    ):
        raise TelemetryDomainValidationError(
            "invalid_temperature",
            "temperature_c is outside the configured valid sensor range",
        )
    if telemetry.smoke_ppm is not None and not (
        0.0 <= telemetry.smoke_ppm <= config.maximum_valid_smoke_ppm
    ):
        raise TelemetryDomainValidationError(
            "invalid_smoke",
            "smoke_ppm is outside the configured valid sensor range",
        )
    if telemetry.flame_intensity is not None and not (
        config.minimum_flame_intensity
        <= telemetry.flame_intensity
        <= config.maximum_flame_intensity
    ):
        raise TelemetryDomainValidationError(
            "invalid_flame",
            "flame_intensity is outside the configured valid sensor range",
        )
