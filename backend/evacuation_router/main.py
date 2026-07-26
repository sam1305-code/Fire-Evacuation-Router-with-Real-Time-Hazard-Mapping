"""FastAPI application assembly and lifecycle-owned runtime services."""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse, Response

from evacuation_router.api.facility import router as facility_router
from evacuation_router.api.hazard import router as hazard_router
from evacuation_router.api.health import router as health_router
from evacuation_router.api.realtime import router as realtime_router
from evacuation_router.api.routes import router as routes_router
from evacuation_router.core.state_store import RealtimeStateManager
from evacuation_router.services.facility_loader import load_facility
from evacuation_router.services.hazard_config_loader import load_hazard_config
from evacuation_router.services.realtime_routing_service import run_freshness_refresh
from evacuation_router.services.routing_config_loader import load_routing_config
from evacuation_router.services.websocket_manager import WebSocketManager
from evacuation_router.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the FastAPI application."""

    application_settings = settings or get_settings()
    facility_graph = load_facility(application_settings.facility_config_path)
    hazard_config = load_hazard_config(application_settings.hazard_config_path)
    routing_config = load_routing_config(application_settings.routing_config_path)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        websocket_manager = WebSocketManager()
        state_manager = RealtimeStateManager(
            graph=facility_graph,
            hazard_config=hazard_config,
            routing_config=routing_config,
            auto_track_occupied_nodes=application_settings.auto_track_occupied_nodes,
            default_route_origins=tuple(
                value.strip()
                for value in application_settings.default_route_origins.split(",")
                if value.strip()
            ),
            maximum_route_history_entries=(
                application_settings.maximum_route_history_entries
            ),
        )
        app.state.state_manager = state_manager
        app.state.websocket_manager = websocket_manager
        refresh_task: asyncio.Task[None] | None = None
        if application_settings.enable_background_freshness_refresh:
            refresh_task = asyncio.create_task(
                run_freshness_refresh(
                    state_manager,
                    websocket_manager,
                    application_settings.freshness_refresh_interval_seconds,
                )
            )
        try:
            yield
        finally:
            if refresh_task is not None:
                refresh_task.cancel()
                await asyncio.gather(refresh_task, return_exceptions=True)
            await websocket_manager.close()

    application = FastAPI(
        title=application_settings.application_name,
        version=application_settings.application_version,
        lifespan=lifespan,
    )
    application.state.settings = application_settings
    application.state.facility_graph = facility_graph
    application.state.hazard_config = hazard_config
    application.state.routing_config = routing_config

    @application.middleware("http")
    async def reject_oversized_declared_body(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Reject declared HTTP bodies larger than the configured prototype limit."""

        content_length = request.headers.get("content-length")
        if content_length is not None:
            try:
                declared_size = int(content_length)
            except ValueError:
                return JSONResponse(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    content={"detail": "invalid Content-Length header"},
                )
            if declared_size > application_settings.maximum_request_body_bytes:
                return JSONResponse(
                    status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                    content={"detail": "request body exceeds configured limit"},
                )
        return await call_next(request)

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
    application.include_router(realtime_router, prefix=application_settings.api_prefix)
    return application


app = create_app()
