"""FastAPI application assembly."""

from fastapi import FastAPI

from evacuation_router.api.facility import router as facility_router
from evacuation_router.api.hazard import router as hazard_router
from evacuation_router.api.health import router as health_router
from evacuation_router.api.routes import router as routes_router
from evacuation_router.services.facility_loader import load_facility
from evacuation_router.services.hazard_config_loader import load_hazard_config
from evacuation_router.services.routing_config_loader import load_routing_config
from evacuation_router.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""

    application_settings = settings or get_settings()
    facility_graph = load_facility(application_settings.facility_config_path)
    hazard_config = load_hazard_config(application_settings.hazard_config_path)
    routing_config = load_routing_config(application_settings.routing_config_path)
    application = FastAPI(
        title=application_settings.application_name,
        version=application_settings.application_version,
    )
    application.state.settings = application_settings
    application.state.facility_graph = facility_graph
    application.state.hazard_config = hazard_config
    application.state.routing_config = routing_config
    application.include_router(
        health_router,
        prefix=application_settings.api_prefix,
    )
    application.include_router(
        facility_router,
        prefix=application_settings.api_prefix,
    )
    application.include_router(
        hazard_router,
        prefix=application_settings.api_prefix,
    )
    application.include_router(
        routes_router,
        prefix=application_settings.api_prefix,
    )
    return application


app = create_app()
