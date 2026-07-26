"""Explainable directional edge-cost calculation for routing."""

from dataclasses import dataclass

from evacuation_router.core.facility_graph import Traversal
from evacuation_router.core.normalization import clamp
from evacuation_router.models.hazard import FreshnessState, HazardLevel
from evacuation_router.models.routing import EdgeCostBreakdown, RoutingConfig


@dataclass(frozen=True, slots=True)
class RoutingNodeState:
    """Routing-specific hazard, trust, freshness, and occupancy snapshot."""

    node_id: str
    physical_hazard: float
    effective_hazard: float
    confidence: float
    hazard_level: HazardLevel
    freshness_state: FreshnessState
    occupancy: int
    missing_evaluation: bool

    @property
    def degraded(self) -> bool:
        """Return whether this node prevents a SAFE_ROUTE classification."""

        return (
            self.missing_evaluation
            or self.hazard_level is HazardLevel.UNKNOWN
            or self.freshness_state is not FreshnessState.FRESH
            or self.confidence < 1.0
        )


def calculate_edge_cost(
    traversal: Traversal,
    *,
    source_state: RoutingNodeState,
    target_state: RoutingNodeState,
    explicitly_closed: bool,
    hazard_blocked: bool,
    config: RoutingConfig,
) -> EdgeCostBreakdown:
    """Calculate a conservative directional cost and explicit block reasons."""

    edge = traversal.edge
    edge_hazard = max(source_state.effective_hazard, target_state.effective_hazard)
    edge_uncertainty = max(
        _node_uncertainty(source_state, config),
        _node_uncertainty(target_state, config),
    )
    congestion_ratio = min(
        target_state.occupancy / edge.capacity,
        config.maximum_congestion_ratio,
    )
    distance_cost = config.distance_weight * edge.distance_m
    hazard_cost = (
        config.hazard_weight * edge_hazard**config.hazard_exponent * edge.distance_m
    )
    congestion_cost = (
        config.congestion_weight
        * congestion_ratio**config.congestion_exponent
        * edge.distance_m
    )
    uncertainty_cost = config.uncertainty_weight * edge_uncertainty * edge.distance_m
    blocked_reasons: list[str] = []
    if explicitly_closed and config.block_explicitly_closed_edges:
        blocked_reasons.append("corridor is explicitly closed")
    if hazard_blocked:
        blocked_reasons.append("edge hazard is blocked by hysteresis policy")
    if config.block_unknown_nodes and (
        source_state.hazard_level is HazardLevel.UNKNOWN
        or target_state.hazard_level is HazardLevel.UNKNOWN
    ):
        blocked_reasons.append("edge contains an UNKNOWN node")
    if config.block_expired_nodes and (
        source_state.freshness_state is FreshnessState.EXPIRED
        or target_state.freshness_state is FreshnessState.EXPIRED
    ):
        blocked_reasons.append("edge contains an expired node evaluation")
    return EdgeCostBreakdown(
        edge_id=edge.id,
        source=traversal.source,
        target=traversal.target,
        distance_m=edge.distance_m,
        edge_hazard=edge_hazard,
        congestion_ratio=congestion_ratio,
        edge_uncertainty=edge_uncertainty,
        distance_cost=distance_cost,
        hazard_cost=hazard_cost,
        congestion_cost=congestion_cost,
        uncertainty_cost=uncertainty_cost,
        total_cost=distance_cost + hazard_cost + congestion_cost + uncertainty_cost,
        blocked=bool(blocked_reasons),
        blocked_reasons=tuple(blocked_reasons),
    )


def _node_uncertainty(state: RoutingNodeState, config: RoutingConfig) -> float:
    """Return the strongest routing-specific uncertainty indicator for a node."""

    penalties = [1.0 - state.confidence]
    if state.missing_evaluation or state.hazard_level is HazardLevel.UNKNOWN:
        penalties.append(config.unknown_node_penalty)
    if state.freshness_state is FreshnessState.STALE:
        penalties.append(config.stale_node_penalty)
    elif state.freshness_state is FreshnessState.EXPIRED:
        penalties.append(config.expired_node_penalty)
    return clamp(max(penalties))
