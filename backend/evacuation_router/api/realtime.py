"""Authoritative real-time state HTTP and WebSocket adapters."""

from fastapi import (
    APIRouter,
    HTTPException,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)

from evacuation_router.core.state_store import RealtimeStateManager, StateMutationError
from evacuation_router.models.routing import RouteResult
from evacuation_router.models.state import SystemSnapshot, TelemetryIngestionResponse
from evacuation_router.models.telemetry import TelemetryPayload
from evacuation_router.services.telemetry_service import ingest_and_broadcast
from evacuation_router.services.websocket_manager import WebSocketManager

router = APIRouter(tags=["real-time state"])


@router.post("/api/telemetry", response_model=TelemetryIngestionResponse)
async def ingest_telemetry(
    telemetry: TelemetryPayload, request: Request
) -> TelemetryIngestionResponse:
    """Validate and atomically accept telemetry into authoritative state."""

    try:
        return await ingest_and_broadcast(
            telemetry,
            state_manager=request.app.state.state_manager,
            websocket_manager=request.app.state.websocket_manager,
        )
    except StateMutationError as error:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"code": error.code, "message": error.message},
        ) from error


@router.get("/api/state", response_model=SystemSnapshot)
async def get_state(request: Request) -> SystemSnapshot:
    """Return the latest complete immutable authoritative snapshot."""

    manager: RealtimeStateManager = request.app.state.state_manager
    return await manager.snapshot()


@router.get("/api/routes/{origin}", response_model=RouteResult)
async def get_stored_route(origin: str, request: Request) -> RouteResult:
    """Return the latest stored route for a tracked origin."""

    try:
        manager: RealtimeStateManager = request.app.state.state_manager
        return await manager.route(origin)
    except StateMutationError as error:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"code": error.code, "message": error.message},
        ) from error


@router.post("/api/reset", response_model=SystemSnapshot)
async def reset_state(request: Request) -> SystemSnapshot:
    """Reset development/demo runtime state to facility initial conditions."""

    if not request.app.state.settings.enable_reset_endpoint:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "code": "reset_disabled",
                "message": "reset endpoint is disabled in this deployment",
            },
        )

    manager: RealtimeStateManager = request.app.state.state_manager
    websocket_manager: WebSocketManager = request.app.state.websocket_manager
    snapshot = await manager.reset()
    await websocket_manager.broadcast(snapshot)
    return snapshot


@router.websocket("/ws/dashboard")
async def dashboard_socket(websocket: WebSocket) -> None:
    """Send the initial and each subsequently completed state snapshot."""

    state_manager: RealtimeStateManager = websocket.app.state.state_manager
    manager: WebSocketManager = websocket.app.state.websocket_manager
    await manager.connect(websocket, await state_manager.snapshot())
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        await manager.disconnect(websocket)
