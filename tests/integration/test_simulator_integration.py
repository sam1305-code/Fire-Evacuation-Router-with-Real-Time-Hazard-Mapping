"""Public HTTP integration tests for simulator-driven state and routes."""

from datetime import UTC, datetime
from typing import Any

import httpx
from evacuation_router.main import create_app
from evacuation_router.settings import Settings

from simulator.client import BackendClient
from simulator.engine import SimulatorEngine
from simulator.simulator import FireEvacuationSimulator


async def run_scenario(name: str, ticks: int) -> tuple[dict[str, Any], dict[str, Any]]:
    """Run a scenario solely through ASGI-hosted public HTTP endpoints."""

    app = create_app(Settings(enable_background_freshness_refresh=False))
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with BackendClient(
            "http://test", retries=0, transport=transport
        ) as client:
            facility = await client.facility()
            before = await client.state()
            simulator = FireEvacuationSimulator(
                facility,
                name,
                seed=1,
                started_at=datetime.now(UTC),
            )
            engine = SimulatorEngine(simulator, client, tick_rate_seconds=0.001)
            await engine.run(maximum_ticks=ticks)
            return before, await client.state()


async def test_congestion_updates_occupancy_and_routes() -> None:
    before, after = await run_scenario("congestion", 8)
    initial = {node["node_id"]: node["occupancy"] for node in before["node_states"]}
    current = {node["node_id"]: node["occupancy"] for node in after["node_states"]}
    assert any(current[node_id] > initial[node_id] for node_id in current)
    assert after["snapshot_version"] > before["snapshot_version"]


async def test_corridor_fire_changes_stored_routes() -> None:
    before, after = await run_scenario("corridor-fire", 6)
    assert after["route_version"] > before["route_version"]
    assert after["route_change_history"]


async def test_total_failure_reaches_no_safe_route() -> None:
    _before, after = await run_scenario("total-failure", 5)
    assert after["system_mode"] == "NO_SAFE_ROUTE"
