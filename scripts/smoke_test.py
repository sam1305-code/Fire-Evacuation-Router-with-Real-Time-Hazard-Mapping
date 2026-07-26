"""Exercise the deployed public HTTP and WebSocket boundaries."""

import argparse
import asyncio
import json
from datetime import UTC, datetime

import httpx
import websockets


async def run(base_url: str, frontend_url: str | None) -> None:
    """Verify one deterministic end-to-end update through public interfaces."""

    async with httpx.AsyncClient(base_url=base_url, timeout=10.0) as client:
        health = await client.get("/health")
        health.raise_for_status()
        facility = await client.get("/api/facility")
        facility.raise_for_status()
        initial = await client.get("/api/state")
        initial.raise_for_status()
        reset = await client.post("/api/reset")
        reset.raise_for_status()

        ws_url = base_url.replace("http://", "ws://").replace("https://", "wss://")
        async with websockets.connect(f"{ws_url}/ws/dashboard") as websocket:
            first = await asyncio.wait_for(websocket.recv(), timeout=5.0)
            if json.loads(first)["snapshot_version"] != 1:
                raise RuntimeError("WebSocket initial snapshot was not version 1")
            telemetry = {
                "node_id": "room-a",
                "sequence_number": 1,
                "device_uptime_ms": 1000,
                "observed_at": datetime.now(UTC).isoformat(),
                "temperature_c": 25.0,
                "smoke_ppm": 5.0,
                "flame_intensity": 0.0,
                "occupancy": 10,
                "sensor_health": "HEALTHY",
                "communication_health": "ONLINE",
            }
            accepted = await client.post("/api/telemetry", json=telemetry)
            accepted.raise_for_status()
            update = await asyncio.wait_for(websocket.recv(), timeout=5.0)
            if json.loads(update)["snapshot_version"] != 2:
                raise RuntimeError("WebSocket update was not version 2")
        route = await client.get("/api/routes/room-a")
        route.raise_for_status()

    if frontend_url is not None:
        async with httpx.AsyncClient(timeout=10.0) as frontend:
            response = await frontend.get(frontend_url)
            response.raise_for_status()
            if "Evacuation Router Control Room" not in response.text:
                raise RuntimeError("frontend HTML did not contain the project title")
    print("smoke-test: passed")


def main() -> None:
    """Parse command-line settings and run the asynchronous smoke check."""

    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--frontend-url")
    args = parser.parse_args()
    asyncio.run(run(args.base_url.rstrip("/"), args.frontend_url))


if __name__ == "__main__":
    main()
