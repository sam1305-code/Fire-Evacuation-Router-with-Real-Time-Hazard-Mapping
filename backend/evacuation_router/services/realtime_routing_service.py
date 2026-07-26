"""Background freshness refresh orchestration."""

import asyncio

from evacuation_router.core.state_store import RealtimeStateManager
from evacuation_router.services.websocket_manager import WebSocketManager


async def run_freshness_refresh(
    state_manager: RealtimeStateManager,
    websocket_manager: WebSocketManager,
    interval_seconds: float,
) -> None:
    """Refresh freshness at a configured cadence until lifecycle cancellation."""

    while True:
        await asyncio.sleep(interval_seconds)
        snapshot = await state_manager.refresh_freshness()
        if snapshot is not None:
            await websocket_manager.broadcast(snapshot)
