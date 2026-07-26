"""Unit tests for simulator HTTP error and retry behavior."""

import httpx
import pytest

from simulator.client import BackendClient, SimulatorClientError


async def test_validation_error_is_reported_without_retry() -> None:
    calls = 0

    def reject(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(422, json={"detail": {"code": "invalid_sensor"}})

    async with BackendClient(
        "http://test", retries=3, transport=httpx.MockTransport(reject)
    ) as client:
        with pytest.raises(SimulatorClientError, match="invalid_sensor"):
            await client.send_telemetry({"node_id": "room-a"})
    assert calls == 1


async def test_server_failure_retries_then_recovers() -> None:
    calls = 0

    def recover(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        if calls < 3:
            return httpx.Response(503, text="unavailable")
        return httpx.Response(200, json={"accepted": True})

    async with BackendClient(
        "http://test",
        retries=2,
        retry_delay_seconds=0.0,
        transport=httpx.MockTransport(recover),
    ) as client:
        assert await client.send_telemetry({}) == {"accepted": True}
    assert calls == 3


async def test_transport_failure_is_clear_after_bounded_retries() -> None:
    def unavailable(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused", request=request)

    async with BackendClient(
        "http://test",
        retries=1,
        retry_delay_seconds=0.0,
        transport=httpx.MockTransport(unavailable),
    ) as client:
        with pytest.raises(SimulatorClientError, match="after 2 attempts"):
            await client.facility()
