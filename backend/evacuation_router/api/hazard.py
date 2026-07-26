"""Isolated hazard calculation API."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, status

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.models.hazard import HazardConfig, HazardEvaluation
from evacuation_router.models.telemetry import TelemetryPayload
from evacuation_router.services.hazard_evaluator import (
    TelemetryDomainValidationError,
    evaluate_node_telemetry,
)

router = APIRouter(prefix="/api/hazard", tags=["hazard"])


@router.post("/evaluate", response_model=HazardEvaluation)
def evaluate_telemetry(
    telemetry: TelemetryPayload, request: Request
) -> HazardEvaluation:
    """Validate and evaluate one payload without persisting application state."""

    facility_graph: FacilityGraph = request.app.state.facility_graph
    hazard_config: HazardConfig = request.app.state.hazard_config
    received_at = datetime.now(UTC)
    try:
        return evaluate_node_telemetry(
            telemetry,
            facility_graph=facility_graph,
            config=hazard_config,
            server_received_at=received_at,
            evaluated_at=received_at,
        )
    except TelemetryDomainValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": error.code, "message": error.message},
        ) from error
