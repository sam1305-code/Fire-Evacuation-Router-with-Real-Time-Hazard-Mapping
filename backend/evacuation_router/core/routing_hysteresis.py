"""Deterministic, stateless hazard-block hysteresis."""

from evacuation_router.models.routing import RoutingConfig


def update_hazard_block_state(
    edge_hazard: float, *, previously_blocked: bool, config: RoutingConfig
) -> bool:
    """Apply separate block and unblock thresholds to one edge hazard."""

    if previously_blocked:
        return edge_hazard > config.hazard_unblock_threshold
    return edge_hazard >= config.critical_hazard_block_threshold
