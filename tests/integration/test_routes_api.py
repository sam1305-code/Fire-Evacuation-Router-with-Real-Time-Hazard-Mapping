"""Integration tests for the stateless routing API."""

from typing import Any

from evacuation_router.main import app
from httpx import ASGITransport, AsyncClient


def _hazard(node_id: str, **overrides: Any) -> dict[str, Any]:
    """Create one safe simplified routing hazard payload."""

    value: dict[str, Any] = {
        "node_id": node_id,
        "physical_hazard": 0.0,
        "effective_hazard": 0.0,
        "confidence": 1.0,
        "hazard_level": "SAFE",
        "freshness_state": "FRESH",
    }
    value.update(overrides)
    return value


def _safe_hazards() -> list[dict[str, Any]]:
    """Create trusted safe snapshots for every sample node."""

    return [_hazard(node.id) for node in app.state.facility_graph.facility.nodes]


async def _post(payload: dict[str, Any]) -> Any:
    """Post a route request using the in-process ASGI transport."""

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        return await client.post("/api/routes/evaluate", json=payload)


async def test_valid_route_response_exposes_full_breakdown() -> None:
    """A safe request returns route costs, latency, and block state."""

    response = await _post({"origin": "room-a", "node_hazards": _safe_hazards()})
    body = response.json()

    assert response.status_code == 200
    assert body["result"]["selected_exit"] == "exit-west"
    assert body["result"]["status"] == "SAFE_ROUTE"
    assert body["result"]["edge_costs"]
    assert body["result"]["routing_latency_ms"] >= 0.0
    assert "edge_hazard_block_states" in body


async def test_missing_hazards_are_unknown_and_degraded() -> None:
    """An empty hazard list receives conservative UNKNOWN treatment."""

    response = await _post({"origin": "room-a"})

    assert response.status_code == 200
    assert response.json()["result"]["status"] == "DEGRADED_ROUTE"
    assert response.json()["result"]["aggregate_uncertainty_cost"] > 0.0


async def test_invalid_node_and_edge_override_are_structured_errors() -> None:
    """Invalid stateless references produce stable HTTP 422 error codes."""

    node = await _post({"origin": "room-a", "node_hazards": [_hazard("missing")]})
    edge = await _post(
        {"origin": "room-a", "edge_closure_overrides": {"missing": True}}
    )

    assert node.status_code == 422
    assert node.json()["detail"]["code"] == "invalid_hazard_node"
    assert edge.status_code == 422
    assert edge.json()["detail"]["code"] == "invalid_edge_reference"


async def test_closer_exit_blocked_api_case() -> None:
    """Critical east hazard is reflected in API block state and exit selection."""

    hazards = _safe_hazards()
    for hazard in hazards:
        if hazard["node_id"] == "junction-east":
            hazard.update(
                physical_hazard=0.9,
                effective_hazard=0.9,
                hazard_level="CRITICAL",
            )
    response = await _post({"origin": "room-d", "node_hazards": hazards})

    assert response.status_code == 200
    assert response.json()["result"]["selected_exit"] == "exit-west"
    assert response.json()["edge_hazard_block_states"]["c08"]
