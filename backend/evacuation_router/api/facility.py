"""Read-only facility configuration API."""

from fastapi import APIRouter, Request

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.models.facility import Facility

router = APIRouter(prefix="/api", tags=["facility"])


@router.get("/facility", response_model=Facility)
def get_facility(request: Request) -> Facility:
    """Return the immutable facility loaded when the application was created."""

    graph: FacilityGraph = request.app.state.facility_graph
    return graph.facility
