"""Stateless safest-exit routing API."""

from fastapi import APIRouter, HTTPException, Request, status

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.models.routing import (
    RoutingConfig,
    RoutingRequest,
    RoutingResponse,
)
from evacuation_router.services.routing_service import (
    RoutingValidationError,
    route_safest_exit,
)

router = APIRouter(prefix="/api/routes", tags=["routing"])


@router.post("/evaluate", response_model=RoutingResponse)
def evaluate_route(payload: RoutingRequest, request: Request) -> RoutingResponse:
    """Calculate one route snapshot without storing telemetry or route state."""

    graph: FacilityGraph = request.app.state.facility_graph
    config: RoutingConfig = request.app.state.routing_config
    hazards = {}
    for hazard in payload.node_hazards:
        if hazard.node_id in hazards:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail={
                    "code": "duplicate_hazard_node",
                    "message": f"Duplicate hazard node '{hazard.node_id}'.",
                },
            )
        hazards[hazard.node_id] = hazard
    try:
        return route_safest_exit(
            graph=graph,
            origin=payload.origin,
            hazards=hazards,
            occupancy_overrides=payload.occupancy_overrides,
            edge_closure_overrides=payload.edge_closure_overrides,
            previous_edge_block_states=payload.previous_edge_block_states,
            previous_route=payload.previous_route,
            config=config,
        )
    except RoutingValidationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": error.code, "message": error.message},
        ) from error
