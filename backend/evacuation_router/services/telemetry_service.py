"""Application service coordinating atomic ingestion and post-lock broadcast."""

from evacuation_router.core.state_store import RealtimeStateManager
from evacuation_router.models.state import TelemetryIngestionResponse
from evacuation_router.models.telemetry import TelemetryPayload
from evacuation_router.services.websocket_manager import WebSocketManager


async def ingest_and_broadcast(
    telemetry: TelemetryPayload,
    *,
    state_manager: RealtimeStateManager,
    websocket_manager: WebSocketManager,
) -> TelemetryIngestionResponse:
    """Commit telemetry, then broadcast its completed snapshot outside the lock."""

    response = await state_manager.ingest(telemetry)
    await websocket_manager.broadcast(await state_manager.snapshot())
    return response
