"""Dashboard WebSocket fan-out with per-client latest-value backpressure."""

import asyncio

from fastapi import WebSocket

from evacuation_router.models.state import SystemSnapshot


class WebSocketManager:
    """Manage independent client sender tasks and bounded snapshot queues."""

    def __init__(self) -> None:
        self._clients: dict[
            WebSocket, tuple[asyncio.Queue[SystemSnapshot], asyncio.Task[None]]
        ] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, snapshot: SystemSnapshot) -> None:
        """Accept a client and enqueue its initial authoritative snapshot."""

        await websocket.accept()
        queue: asyncio.Queue[SystemSnapshot] = asyncio.Queue(maxsize=1)
        queue.put_nowait(snapshot)
        task = asyncio.create_task(self._sender(websocket, queue))
        async with self._lock:
            self._clients[websocket] = (queue, task)

    async def disconnect(self, websocket: WebSocket) -> None:
        """Remove and cancel one client without affecting peers."""

        async with self._lock:
            client = self._clients.pop(websocket, None)
        if client is not None:
            client[1].cancel()
            await asyncio.gather(client[1], return_exceptions=True)

    async def broadcast(self, snapshot: SystemSnapshot) -> None:
        """Offer the newest snapshot to every client without network waits."""

        async with self._lock:
            clients = tuple(self._clients.values())
        for queue, _task in clients:
            if queue.full():
                queue.get_nowait()
                queue.task_done()
            queue.put_nowait(snapshot)

    async def close(self) -> None:
        """Cancel all sender tasks during application shutdown."""

        async with self._lock:
            clients = tuple(self._clients.items())
            self._clients.clear()
        for websocket, (_queue, task) in clients:
            task.cancel()
            await websocket.close()
        await asyncio.gather(
            *(client[1][1] for client in clients), return_exceptions=True
        )

    async def _sender(
        self, websocket: WebSocket, queue: asyncio.Queue[SystemSnapshot]
    ) -> None:
        """Serialize queued snapshots for one client."""

        try:
            while True:
                snapshot = await queue.get()
                try:
                    await websocket.send_json(snapshot.model_dump(mode="json"))
                finally:
                    queue.task_done()
        except Exception:
            async with self._lock:
                self._clients.pop(websocket, None)
