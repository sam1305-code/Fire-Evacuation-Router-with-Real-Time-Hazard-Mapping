"""FastAPI application assembly."""

from fastapi import FastAPI

from evacuation_router.api.health import router as health_router
from evacuation_router.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""

    application_settings = settings or get_settings()
    application = FastAPI(
        title=application_settings.application_name,
        version=application_settings.application_version,
    )
    application.state.settings = application_settings
    application.include_router(
        health_router,
        prefix=application_settings.api_prefix,
    )
    return application


app = create_app()
