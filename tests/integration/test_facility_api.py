"""Integration tests for the read-only facility API."""

import json

from conftest import SAMPLE_FACILITY_PATH
from evacuation_router.main import app
from httpx import ASGITransport, AsyncClient


async def test_facility_endpoint_returns_loaded_sample() -> None:
    """The endpoint publishes the stable typed facility configuration."""

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/api/facility")

    payload = response.json()
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert payload == json.loads(SAMPLE_FACILITY_PATH.read_text(encoding="utf-8"))
    assert payload["id"] == "honeywell-demo-floor"
    assert len(payload["nodes"]) == 13
    assert len(payload["edges"]) == 14
    assert payload["exits"] == ["exit-west", "exit-east"]
