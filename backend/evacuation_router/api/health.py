"""Health-check API endpoint."""

from fastapi import APIRouter, Request

from evacuation_router.models.health import HealthResponse
from evacuation_router.settings import Settings

router = APIRouter(tags=["system"])


@router.get("/health", response_model=HealthResponse)
def get_health(request: Request) -> HealthResponse:
    """Report the API process status and configured operating mode."""

    settings: Settings = request.app.state.settings
    return HealthResponse(
        status="healthy",
        application=settings.application_name,
        version=settings.application_version,
        mode=settings.operating_mode,
    )
