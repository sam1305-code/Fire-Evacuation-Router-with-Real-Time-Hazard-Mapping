"""Continuous timing, pause, resume, and reset orchestration."""

import asyncio
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from typing import Any, Protocol

from simulator.simulator import FireEvacuationSimulator

TickObserver = Callable[[int, int], Awaitable[None]]
ControlReader = Callable[[], str]


class TelemetryClient(Protocol):
    """Public HTTP operations required by the timing engine."""

    async def send_telemetry(self, payload: dict[str, Any]) -> dict[str, Any]: ...

    async def reset(self) -> dict[str, Any]: ...


class SimulatorEngine:
    """Drive deterministic ticks over HTTP at a configurable wall-clock rate."""

    def __init__(
        self,
        simulator: FireEvacuationSimulator,
        client: TelemetryClient,
        *,
        tick_rate_seconds: float = 1.0,
        speed_multiplier: float = 1.0,
        observer: TickObserver | None = None,
        control_reader: ControlReader | None = None,
    ) -> None:
        if tick_rate_seconds <= 0.0:
            raise ValueError("tick_rate_seconds must be positive")
        if speed_multiplier not in {1.0, 2.0, 5.0, 10.0}:
            raise ValueError("speed_multiplier must be one of 1, 2, 5, or 10")
        self.simulator = simulator
        self.client = client
        self.tick_rate_seconds = tick_rate_seconds
        self.speed_multiplier = speed_multiplier
        self.observer = observer
        self.control_reader = control_reader
        self._running = False
        self._pause_event = asyncio.Event()
        self._pause_event.set()

    @property
    def paused(self) -> bool:
        """Return whether tick generation is currently paused."""

        return not self._pause_event.is_set()

    def pause(self) -> None:
        """Pause before the next tick without losing device state."""

        self._pause_event.clear()

    def resume(self) -> None:
        """Resume tick generation."""

        self._pause_event.set()

    async def reset(self) -> None:
        """Reset both simulator state and backend runtime state."""

        self.simulator.reset()
        await self.client.reset()

    async def run(self, *, maximum_ticks: int | None = None) -> None:
        """Run continuously, or for a deterministic finite number of ticks."""

        if maximum_ticks is not None and maximum_ticks <= 0:
            raise ValueError("maximum_ticks must be positive when provided")
        self._running = True
        completed = 0
        try:
            while self._running and (
                maximum_ticks is None or completed < maximum_ticks
            ):
                if self.control_reader is not None:
                    command = self.control_reader()
                    if command == "pause":
                        await asyncio.sleep(0.1)
                        continue
                    if command == "reset":
                        await self.reset()
                await self._pause_event.wait()
                payloads = self.simulator.tick()
                accepted = 0
                for payload in payloads:
                    transport_payload = {
                        **payload,
                        "observed_at": datetime.now(UTC).isoformat(),
                    }
                    response = await self.client.send_telemetry(transport_payload)
                    accepted += int(response.get("accepted") is True)
                completed += 1
                if self.observer is not None:
                    await self.observer(self.simulator.tick_number, accepted)
                if maximum_ticks is None or completed < maximum_ticks:
                    await asyncio.sleep(self.tick_rate_seconds / self.speed_multiplier)
        finally:
            self._running = False

    def stop(self) -> None:
        """Request clean termination after the active public API call."""

        self._running = False
        self._pause_event.set()
