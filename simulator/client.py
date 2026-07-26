"""Resilient asynchronous client for the simulator's public HTTP boundary."""

import asyncio
from collections.abc import Mapping
from typing import Any

import httpx


class SimulatorClientError(RuntimeError):
    """Raised when a public backend request cannot be completed safely."""


class BackendClient:
    """Call only documented backend endpoints with bounded retries."""

    def __init__(
        self,
        base_url: str,
        *,
        retries: int = 3,
        retry_delay_seconds: float = 0.25,
        timeout_seconds: float = 5.0,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if retries < 0:
            raise ValueError("retries must be non-negative")
        self.retries = retries
        self.retry_delay_seconds = retry_delay_seconds
        self._client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            timeout=timeout_seconds,
            transport=transport,
        )

    async def __aenter__(self) -> "BackendClient":
        return self

    async def __aexit__(self, *_args: object) -> None:
        await self.close()

    async def facility(self) -> dict[str, Any]:
        """Fetch active facility configuration from the public API."""

        return await self._request("GET", "/api/facility")

    async def send_telemetry(self, payload: Mapping[str, Any]) -> dict[str, Any]:
        """Submit one node payload and return its accepted acknowledgement."""

        return await self._request("POST", "/api/telemetry", json=dict(payload))

    async def state(self) -> dict[str, Any]:
        """Fetch the current authoritative state snapshot."""

        return await self._request("GET", "/api/state")

    async def reset(self) -> dict[str, Any]:
        """Reset backend development/demo state through its public endpoint."""

        return await self._request("POST", "/api/reset")

    async def close(self) -> None:
        """Close the HTTP connection pool."""

        await self._client.aclose()

    async def _request(
        self, method: str, path: str, *, json: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        """Retry transport/server failures while preserving validation errors."""

        for attempt in range(self.retries + 1):
            try:
                response = await self._client.request(method, path, json=json)
            except httpx.RequestError as error:
                if attempt == self.retries:
                    raise SimulatorClientError(
                        f"Backend unavailable after {attempt + 1} attempts: {error}"
                    ) from error
            else:
                if response.status_code < 400:
                    data: dict[str, Any] = response.json()
                    return data
                if response.status_code < 500:
                    raise SimulatorClientError(
                        f"Backend rejected {path} with {response.status_code}: "
                        f"{response.text}"
                    )
                if attempt == self.retries:
                    raise SimulatorClientError(
                        f"Backend failed {path} with {response.status_code}: "
                        f"{response.text}"
                    )
            await asyncio.sleep(self.retry_delay_seconds)
        raise AssertionError("bounded retry loop must return or raise")
