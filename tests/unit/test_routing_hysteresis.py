"""Unit tests for deterministic edge block/unblock hysteresis."""

from evacuation_router.core.routing_hysteresis import update_hazard_block_state
from evacuation_router.models.routing import RoutingConfig


def test_edge_blocks_at_critical_threshold(routing_config: RoutingConfig) -> None:
    """An open edge blocks at the configured upper threshold."""

    assert update_hazard_block_state(
        routing_config.critical_hazard_block_threshold,
        previously_blocked=False,
        config=routing_config,
    )


def test_edge_remains_blocked_between_thresholds(
    routing_config: RoutingConfig,
) -> None:
    """A blocked edge stays blocked inside the hysteresis band."""

    midpoint = (
        routing_config.critical_hazard_block_threshold
        + routing_config.hazard_unblock_threshold
    ) / 2.0
    assert update_hazard_block_state(
        midpoint, previously_blocked=True, config=routing_config
    )


def test_edge_unblocks_at_lower_threshold(routing_config: RoutingConfig) -> None:
    """A blocked edge opens at or below the configured lower threshold."""

    assert not update_hazard_block_state(
        routing_config.hazard_unblock_threshold,
        previously_blocked=True,
        config=routing_config,
    )
