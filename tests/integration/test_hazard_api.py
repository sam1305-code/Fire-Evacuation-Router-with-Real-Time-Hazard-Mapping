"""Integration tests for isolated hazard evaluation API."""

from datetime import UTC, datetime
from typing import Any

from evacuation_router.main import app
from httpx import ASGITransport, AsyncClient


def _payload(**overrides: Any) -> dict[str, Any]:
    """Build a valid JSON telemetry request."""

    payload: dict[str, Any] = {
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
    payload.update(overrides)
    return payload


async def _post(payload: dict[str, Any]) -> Any:
    """Post telemetry through the in-process ASGI transport."""

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        return await client.post("/api/hazard/evaluate", json=payload)


async def test_valid_safe_evaluation_contains_complete_breakdown() -> None:
    """A healthy benign reading returns every explainable result section."""

    response = await _post(_payload())
    body = response.json()

    assert response.status_code == 200
    assert body["hazard_level"] == "SAFE"
    assert body["node_id"] == "room-a"
    assert set(body) == {
        "node_id",
        "normalized_values",
        "components",
        "physical_hazard",
        "confidence",
        "uncertainty_penalty",
        "effective_hazard",
        "hazard_level",
        "freshness_state",
        "reading_age_ms",
        "degraded_reasons",
        "explanation",
    }
    assert set(body["components"]) == {
        "temperature",
        "smoke",
        "flame",
        "base_physical_risk",
        "combined_signal",
        "reinforcement",
    }


async def test_dangerous_and_degraded_evaluations() -> None:
    """High signals escalate, while degraded health adds uncertainty."""

    dangerous = await _post(
        _payload(temperature_c=100.0, smoke_ppm=1200.0, flame_intensity=1.0)
    )
    degraded = await _post(_payload(sensor_health="DEGRADED"))

    assert dangerous.status_code == 200
    assert dangerous.json()["hazard_level"] == "CRITICAL"
    assert degraded.status_code == 200
    assert degraded.json()["uncertainty_penalty"] > 0.0
    assert degraded.json()["degraded_reasons"]


async def test_unknown_node_and_invalid_occupancy_have_structured_errors() -> None:
    """Facility-aware failures expose stable codes and readable messages."""

    unknown = await _post(_payload(node_id="unknown"))
    occupancy = await _post(_payload(occupancy=25))

    assert unknown.status_code == 422
    assert unknown.json()["detail"]["code"] == "unknown_node"
    assert occupancy.status_code == 422
    assert occupancy.json()["detail"]["code"] == "occupancy_exceeds_maximum"


async def test_malformed_payload_is_rejected() -> None:
    """FastAPI returns structured validation details for malformed telemetry."""

    response = await _post(_payload(observed_at="not-a-time", sequence_number=-1))

    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


async def test_evaluation_does_not_mutate_facility_configuration() -> None:
    """The isolated calculation endpoint leaves application facility state unchanged."""

    before = app.state.facility_graph.facility.model_dump(mode="json")
    response = await _post(_payload(temperature_c=80.0))
    after = app.state.facility_graph.facility.model_dump(mode="json")

    assert response.status_code == 200
    assert after == before
