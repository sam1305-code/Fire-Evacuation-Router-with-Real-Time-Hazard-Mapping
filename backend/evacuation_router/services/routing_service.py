"""Stateless safest-exit routing orchestration."""

from collections.abc import Mapping
from time import perf_counter_ns

from evacuation_router.core.astar import AStarResult, TraversalKey, astar_to_exit
from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.core.routing_costs import (
    RoutingNodeState,
    calculate_edge_cost,
)
from evacuation_router.core.routing_hysteresis import update_hazard_block_state
from evacuation_router.models.facility import NodeType
from evacuation_router.models.hazard import (
    FreshnessState,
    HazardEvaluation,
    HazardLevel,
)
from evacuation_router.models.routing import (
    EdgeCostBreakdown,
    NodeHazardInput,
    PreviousRoute,
    RouteResult,
    RouteStatus,
    RoutingConfig,
    RoutingResponse,
)


class RoutingValidationError(ValueError):
    """Raised when stateless routing inputs reference invalid facility data."""

    def __init__(self, code: str, message: str) -> None:
        """Create a structured routing validation failure."""

        self.code = code
        self.message = message
        super().__init__(message)


def hazard_input_from_evaluation(evaluation: HazardEvaluation) -> NodeHazardInput:
    """Extract the immutable subset of a hazard result needed by routing."""

    return NodeHazardInput(
        node_id=evaluation.node_id,
        physical_hazard=evaluation.physical_hazard,
        effective_hazard=evaluation.effective_hazard,
        confidence=evaluation.confidence.overall,
        hazard_level=evaluation.hazard_level,
        freshness_state=evaluation.freshness_state,
    )


def route_safest_exit(
    *,
    graph: FacilityGraph,
    origin: str,
    hazards: Mapping[str, NodeHazardInput | HazardEvaluation],
    config: RoutingConfig,
    occupancy_overrides: Mapping[str, int] | None = None,
    edge_closure_overrides: Mapping[str, bool] | None = None,
    previous_edge_block_states: Mapping[str, bool] | None = None,
    previous_route: PreviousRoute | None = None,
) -> RoutingResponse:
    """Validate inputs, calculate all exit candidates, and measure routing latency."""

    occupancy = occupancy_overrides or {}
    closures = edge_closure_overrides or {}
    prior_blocks = previous_edge_block_states or {}
    normalized_hazards = {
        node_id: (
            hazard_input_from_evaluation(value)
            if isinstance(value, HazardEvaluation)
            else value
        )
        for node_id, value in hazards.items()
    }
    _validate_inputs(
        graph, origin, normalized_hazards, occupancy, closures, prior_blocks
    )
    start_ns = perf_counter_ns()
    response = _calculate_routes(
        graph=graph,
        origin=origin,
        hazards=normalized_hazards,
        occupancy_overrides=occupancy,
        edge_closure_overrides=closures,
        previous_edge_block_states=prior_blocks,
        previous_route=previous_route,
        config=config,
    )
    latency_ms = (perf_counter_ns() - start_ns) / 1_000_000.0
    return response.model_copy(
        update={
            "result": response.result.model_copy(
                update={"routing_latency_ms": latency_ms}
            )
        }
    )


def _calculate_routes(
    *,
    graph: FacilityGraph,
    origin: str,
    hazards: Mapping[str, NodeHazardInput],
    occupancy_overrides: Mapping[str, int],
    edge_closure_overrides: Mapping[str, bool],
    previous_edge_block_states: Mapping[str, bool],
    previous_route: PreviousRoute | None,
    config: RoutingConfig,
) -> RoutingResponse:
    """Calculate edge snapshots and select the safest normal or fallback route."""

    node_states = _build_node_states(graph, hazards, occupancy_overrides, config)
    edge_costs, block_states = _build_edge_costs(
        graph,
        node_states,
        edge_closure_overrides,
        previous_edge_block_states,
        config,
    )
    blocked = tuple(
        sorted(
            (cost for cost in edge_costs.values() if cost.blocked),
            key=lambda cost: (cost.edge_id, cost.source, cost.target),
        )
    )
    candidates: list[tuple[str, AStarResult]] = []
    unreachable: list[str] = []
    for exit_id in graph.facility.exits:
        candidate = astar_to_exit(
            graph,
            origin=origin,
            goal=exit_id,
            edge_costs=edge_costs,
            config=config,
        )
        if candidate is None:
            unreachable.append(exit_id)
        else:
            candidates.append((exit_id, candidate))
    if candidates:
        selected_exit, selected = min(
            candidates,
            key=lambda item: (
                item[1].total_cost,
                item[1].total_distance,
                item[0],
            ),
        )
        result = _route_result(
            graph=graph,
            origin=origin,
            selected_exit=selected_exit,
            search=selected,
            edge_costs=edge_costs,
            node_states=node_states,
            blocked=blocked,
            unreachable=tuple(sorted(unreachable)),
            status=None,
            config=config,
            explanation=("Selected the lowest total risk-adjusted exit route.",),
        )
        result = _apply_stability(
            result,
            previous_route=previous_route,
            graph=graph,
            edge_costs=edge_costs,
            node_states=node_states,
            blocked=blocked,
            unreachable=tuple(sorted(unreachable)),
            config=config,
        )
        return RoutingResponse(result=result, edge_hazard_block_states=block_states)

    fallback = _fallback_route(graph, origin, edge_costs, config)
    if fallback is not None:
        selected_exit, selected = fallback
        result = _route_result(
            graph=graph,
            origin=origin,
            selected_exit=selected_exit,
            search=selected,
            edge_costs=edge_costs,
            node_states=node_states,
            blocked=blocked,
            unreachable=tuple(sorted(graph.facility.exits)),
            status=RouteStatus.FALLBACK_ANALYSIS,
            config=config,
            explanation=(
                "No normal safe route exists; this diagnostic fallback relaxes "
                "configured hazard constraints and is not a safe route.",
            ),
        )
        return RoutingResponse(result=result, edge_hazard_block_states=block_states)

    result = RouteResult(
        origin=origin,
        selected_exit=None,
        path=(),
        traversed_edge_ids=(),
        edge_costs=(),
        total_cost=0.0,
        total_distance=0.0,
        aggregate_hazard_cost=0.0,
        aggregate_congestion_cost=0.0,
        aggregate_uncertainty_cost=0.0,
        blocked_edges_considered=blocked,
        unreachable_exits=tuple(sorted(graph.facility.exits)),
        status=RouteStatus.NO_SAFE_ROUTE,
        routing_latency_ms=0.0,
        expanded_node_count=0,
        explanation=(
            "No exit is reachable under normal or configured fallback rules.",
        ),
        configuration_version=config.version,
    )
    return RoutingResponse(result=result, edge_hazard_block_states=block_states)


def _build_node_states(
    graph: FacilityGraph,
    hazards: Mapping[str, NodeHazardInput],
    occupancy_overrides: Mapping[str, int],
    config: RoutingConfig,
) -> dict[str, RoutingNodeState]:
    """Build conservative node snapshots; missing hazard data is UNKNOWN."""

    states: dict[str, RoutingNodeState] = {}
    for node in graph.facility.nodes:
        hazard = hazards.get(node.id)
        occupancy = occupancy_overrides.get(node.id, node.initial_occupancy)
        if hazard is None:
            states[node.id] = RoutingNodeState(
                node_id=node.id,
                physical_hazard=0.0,
                effective_hazard=config.unknown_hazard_floor,
                confidence=0.0,
                hazard_level=HazardLevel.UNKNOWN,
                freshness_state=FreshnessState.EXPIRED,
                occupancy=occupancy,
                missing_evaluation=True,
            )
        else:
            effective = (
                max(hazard.effective_hazard, config.unknown_hazard_floor)
                if hazard.hazard_level is HazardLevel.UNKNOWN
                else hazard.effective_hazard
            )
            states[node.id] = RoutingNodeState(
                node_id=node.id,
                physical_hazard=hazard.physical_hazard,
                effective_hazard=effective,
                confidence=hazard.confidence,
                hazard_level=hazard.hazard_level,
                freshness_state=hazard.freshness_state,
                occupancy=occupancy,
                missing_evaluation=False,
            )
    return states


def _build_edge_costs(
    graph: FacilityGraph,
    node_states: Mapping[str, RoutingNodeState],
    closure_overrides: Mapping[str, bool],
    previous_blocks: Mapping[str, bool],
    config: RoutingConfig,
) -> tuple[dict[TraversalKey, EdgeCostBreakdown], dict[str, bool]]:
    """Build directional costs and updated explicit block-state output."""

    block_states: dict[str, bool] = {}
    for edge in graph.facility.edges:
        edge_hazard = max(
            node_states[edge.source].effective_hazard,
            node_states[edge.target].effective_hazard,
        )
        block_states[edge.id] = update_hazard_block_state(
            edge_hazard,
            previously_blocked=previous_blocks.get(edge.id, False),
            config=config,
        )
    costs: dict[TraversalKey, EdgeCostBreakdown] = {}
    for node in graph.facility.nodes:
        for traversal in graph.adjacency(node.id):
            explicit = closure_overrides.get(
                traversal.edge.id, traversal.edge.explicitly_closed
            )
            costs[(traversal.edge.id, traversal.source, traversal.target)] = (
                calculate_edge_cost(
                    traversal,
                    source_state=node_states[traversal.source],
                    target_state=node_states[traversal.target],
                    explicitly_closed=explicit,
                    hazard_blocked=block_states[traversal.edge.id],
                    config=config,
                )
            )
    return costs, block_states


def _route_result(
    *,
    graph: FacilityGraph,
    origin: str,
    selected_exit: str,
    search: AStarResult,
    edge_costs: Mapping[TraversalKey, EdgeCostBreakdown],
    node_states: Mapping[str, RoutingNodeState],
    blocked: tuple[EdgeCostBreakdown, ...],
    unreachable: tuple[str, ...],
    status: RouteStatus | None,
    config: RoutingConfig,
    explanation: tuple[str, ...],
) -> RouteResult:
    """Build aggregate route output from a reconstructed A* path."""

    traversed = tuple(
        edge_costs[(edge_id, source, target)]
        for edge_id, source, target in zip(
            search.edge_ids, search.path[:-1], search.path[1:], strict=True
        )
    )
    route_status = status or (
        RouteStatus.DEGRADED_ROUTE
        if any(node_states[node_id].degraded for node_id in search.path)
        else RouteStatus.SAFE_ROUTE
    )
    return RouteResult(
        origin=origin,
        selected_exit=selected_exit,
        path=search.path,
        traversed_edge_ids=search.edge_ids,
        edge_costs=traversed,
        total_cost=sum(edge.total_cost for edge in traversed),
        total_distance=sum(edge.distance_m for edge in traversed),
        aggregate_hazard_cost=sum(edge.hazard_cost for edge in traversed),
        aggregate_congestion_cost=sum(edge.congestion_cost for edge in traversed),
        aggregate_uncertainty_cost=sum(edge.uncertainty_cost for edge in traversed),
        blocked_edges_considered=blocked,
        unreachable_exits=unreachable,
        status=route_status,
        routing_latency_ms=0.0,
        expanded_node_count=search.expanded_node_count,
        explanation=explanation,
        configuration_version=config.version,
    )


def _fallback_route(
    graph: FacilityGraph,
    origin: str,
    edge_costs: dict[TraversalKey, EdgeCostBreakdown],
    config: RoutingConfig,
) -> tuple[str, AStarResult] | None:
    """Calculate a clearly labelled diagnostic path under configured relaxation."""

    if not config.fallback_enabled:
        return None
    candidates: list[tuple[str, AStarResult]] = []
    for exit_id in graph.facility.exits:
        candidate = astar_to_exit(
            graph,
            origin=origin,
            goal=exit_id,
            edge_costs=edge_costs,
            config=config,
            allow_hazard_blocked=config.fallback_allow_hazard_blocked,
            allow_explicitly_closed=config.fallback_allow_explicitly_closed,
        )
        if candidate is not None:
            candidates.append((exit_id, candidate))
    if not candidates:
        return None
    return min(
        candidates,
        key=lambda item: (item[1].total_cost, item[1].total_distance, item[0]),
    )


def _apply_stability(
    candidate: RouteResult,
    *,
    previous_route: PreviousRoute | None,
    graph: FacilityGraph,
    edge_costs: Mapping[TraversalKey, EdgeCostBreakdown],
    node_states: Mapping[str, RoutingNodeState],
    blocked: tuple[EdgeCostBreakdown, ...],
    unreachable: tuple[str, ...],
    config: RoutingConfig,
) -> RouteResult:
    """Retain a valid previous route when improvement is below the threshold."""

    if previous_route is None:
        return candidate
    previous = _recalculate_previous(
        previous_route, candidate.origin, graph, edge_costs, node_states
    )
    if previous is None:
        return candidate.model_copy(
            update={
                "explanation": (
                    *candidate.explanation,
                    "Previous route was invalid or blocked and was replaced "
                    "immediately.",
                )
            }
        )
    improvement = previous.total_cost - candidate.total_cost
    if improvement >= config.minimum_route_change_improvement:
        return candidate.model_copy(
            update={
                "explanation": (
                    *candidate.explanation,
                    "Candidate improvement met the route-change threshold.",
                )
            }
        )
    return _route_result(
        graph=graph,
        origin=candidate.origin,
        selected_exit=previous_route.selected_exit,
        search=previous,
        edge_costs=edge_costs,
        node_states=node_states,
        blocked=blocked,
        unreachable=unreachable,
        status=None,
        config=config,
        explanation=(
            "Retained the valid previous route because candidate improvement "
            "was below the configured threshold.",
        ),
    )


def _recalculate_previous(
    previous: PreviousRoute,
    origin: str,
    graph: FacilityGraph,
    edge_costs: Mapping[TraversalKey, EdgeCostBreakdown],
    node_states: Mapping[str, RoutingNodeState],
) -> AStarResult | None:
    """Validate and recalculate a prior path against the current snapshot."""

    if (
        not previous.path
        or previous.path[0] != origin
        or previous.path[-1] != previous.selected_exit
        or previous.selected_exit not in graph.facility.exits
        or len(previous.traversed_edge_ids) != len(previous.path) - 1
        or any(
            node_id not in node_states or node_states[node_id].degraded
            for node_id in previous.path
        )
    ):
        return None
    traversed: list[EdgeCostBreakdown] = []
    for edge_id, source, target in zip(
        previous.traversed_edge_ids,
        previous.path[:-1],
        previous.path[1:],
        strict=True,
    ):
        breakdown = edge_costs.get((edge_id, source, target))
        if breakdown is None or breakdown.blocked:
            return None
        traversed.append(breakdown)
    try:
        graph.node(previous.selected_exit)
    except KeyError:
        return None
    return AStarResult(
        path=previous.path,
        edge_ids=previous.traversed_edge_ids,
        total_cost=sum(edge.total_cost for edge in traversed),
        total_distance=sum(edge.distance_m for edge in traversed),
        expanded_node_count=0,
    )


def _validate_inputs(
    graph: FacilityGraph,
    origin: str,
    hazards: Mapping[str, NodeHazardInput],
    occupancy: Mapping[str, int],
    closures: Mapping[str, bool],
    prior_blocks: Mapping[str, bool],
) -> None:
    """Validate all stateless routing references before timing the calculation."""

    try:
        origin_node = graph.node(origin)
    except KeyError as error:
        raise RoutingValidationError(
            "invalid_origin", f"Origin node '{origin}' does not exist."
        ) from error
    if origin_node.node_type is NodeType.ASSEMBLY_POINT:
        raise RoutingValidationError(
            "invalid_origin", "Assembly points are not indoor routing origins."
        )
    for key, hazard in hazards.items():
        if key != hazard.node_id:
            raise RoutingValidationError(
                "hazard_key_mismatch", f"Hazard key '{key}' does not match node_id."
            )
        try:
            graph.node(key)
        except KeyError as error:
            raise RoutingValidationError(
                "invalid_hazard_node", f"Hazard node '{key}' does not exist."
            ) from error
    for node_id, value in occupancy.items():
        try:
            node = graph.node(node_id)
        except KeyError as error:
            raise RoutingValidationError(
                "invalid_occupancy_node", f"Occupancy node '{node_id}' does not exist."
            ) from error
        if value < 0 or value > node.maximum_occupancy:
            raise RoutingValidationError(
                "invalid_occupancy",
                f"Occupancy for '{node_id}' must be between 0 and "
                f"{node.maximum_occupancy}.",
            )
    for edge_id in (*closures, *prior_blocks):
        try:
            graph.edge(edge_id)
        except KeyError as error:
            raise RoutingValidationError(
                "invalid_edge_reference", f"Edge '{edge_id}' does not exist."
            ) from error
