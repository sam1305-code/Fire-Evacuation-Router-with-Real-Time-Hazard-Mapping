"""Integration tests for the health endpoint."""

from evacuation_router.main import app
from httpx import ASGITransport, AsyncClient


async def test_health_endpoint_returns_expected_response() -> None:
    """The health endpoint returns the stable default response contract."""

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "Dynamic Fire Evacuation Router",
        "version": "0.1.0",
        "mode": "simulation",
    }


async def test_health_endpoint_returns_json_content_type() -> None:
    """The health endpoint identifies its response as JSON."""

    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as client:
        response = await client.get("/health")

    assert response.headers["content-type"] == "application/json"
