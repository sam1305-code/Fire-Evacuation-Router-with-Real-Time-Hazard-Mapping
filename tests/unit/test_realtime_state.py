"""Unit tests for deterministic authoritative state transitions."""

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from evacuation_router.core.state_store import RealtimeStateManager, StateMutationError
from evacuation_router.models.hazard import HazardConfig
from evacuation_router.models.routing import RoutingConfig
from evacuation_router.services.facility_loader import load_facility
from factories import make_telemetry
from pydantic import ValidationError

SAMPLE_FACILITY_PATH = (
    Path(__file__).resolve().parents[2] / "configs" / "sample_facility.json"
)


class MutableClock:
    """Small controllable timezone-aware test clock."""

    def __init__(self) -> None:
        self.now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now


@pytest.fixture
def clock() -> MutableClock:
    return MutableClock()


@pytest.fixture
def state_manager(
    hazard_config: HazardConfig, routing_config: RoutingConfig, clock: MutableClock
) -> RealtimeStateManager:
    return RealtimeStateManager(
        graph=load_facility(SAMPLE_FACILITY_PATH),
        hazard_config=hazard_config,
        routing_config=routing_config,
        maximum_route_history_entries=2,
        clock=clock,
    )


async def test_initial_state_is_deterministic_and_immutable(
    state_manager: RealtimeStateManager,
) -> None:
    snapshot = await state_manager.snapshot()
    assert snapshot.snapshot_version == 1
    assert snapshot.route_version == 1
    assert {route.origin for route in snapshot.routes} == {
        "room-a",
        "room-b",
        "room-d",
        "room-e",
    }
    with pytest.raises(ValidationError):
        snapshot.snapshot_version = 4


async def test_acceptance_sequence_and_last_known_good_policy(
    state_manager: RealtimeStateManager,
) -> None:
    accepted = await state_manager.ingest(make_telemetry(sequence_number=10))
    assert accepted.accepted_sequence == 10
    with pytest.raises(StateMutationError, match="already accepted"):
        await state_manager.ingest(make_telemetry(sequence_number=10))
    with pytest.raises(StateMutationError, match="older"):
        await state_manager.ingest(make_telemetry(sequence_number=9))

    before = await state_manager.snapshot()
    with pytest.raises(StateMutationError):
        await state_manager.ingest(
            make_telemetry(sequence_number=11, temperature_c=999.0)
        )
    after = await state_manager.snapshot()
    assert after == before
    corrected = await state_manager.ingest(make_telemetry(sequence_number=11))
    assert corrected.accepted_sequence == 11


async def test_atomic_snapshot_contains_matching_hazard(
    state_manager: RealtimeStateManager,
) -> None:
    await state_manager.ingest(make_telemetry())
    snapshot = await state_manager.snapshot()
    room = next(node for node in snapshot.node_states if node.node_id == "room-a")
    assert room.telemetry_state.current_accepted_telemetry is not None
    assert room.latest_hazard is not None
    assert room.latest_hazard.node_id == room.node_id
    assert room.occupancy == 10


async def test_concurrent_updates_remain_consistent(
    state_manager: RealtimeStateManager,
) -> None:
    results = await asyncio.gather(
        state_manager.ingest(make_telemetry(sequence_number=1)),
        state_manager.ingest(make_telemetry(sequence_number=2)),
        return_exceptions=True,
    )
    assert sum(not isinstance(result, Exception) for result in results) >= 1
    snapshot = await state_manager.snapshot()
    room = next(node for node in snapshot.node_states if node.node_id == "room-a")
    assert room.latest_hazard is not None
    assert room.telemetry_state.last_accepted_sequence_number in {1, 2}


async def test_freshness_refresh_only_mutates_on_transition(
    state_manager: RealtimeStateManager, clock: MutableClock
) -> None:
    await state_manager.ingest(make_telemetry())
    assert await state_manager.refresh_freshness() is None
    clock.now += timedelta(seconds=6)
    refreshed = await state_manager.refresh_freshness()
    assert refreshed is not None
    assert refreshed.snapshot_version == 3
    assert await state_manager.refresh_freshness() is None


async def test_reset_restores_versions_and_clears_telemetry(
    state_manager: RealtimeStateManager,
) -> None:
    await state_manager.ingest(make_telemetry())
    reset = await state_manager.reset()
    assert (reset.snapshot_version, reset.route_version) == (1, 1)
    assert not reset.route_change_history
    assert all(
        node.telemetry_state.last_accepted_sequence_number is None
        for node in reset.node_states
    )
