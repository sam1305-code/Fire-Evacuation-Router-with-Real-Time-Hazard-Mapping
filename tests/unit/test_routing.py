"""Unit tests for custom A* safest-exit routing policies."""

from datetime import UTC, datetime

import pytest
from conftest import SAMPLE_FACILITY_PATH
from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.core.routing_costs import RoutingNodeState, calculate_edge_cost
from evacuation_router.models.hazard import (
    FreshnessState,
    HazardConfig,
    HazardEvaluation,
    HazardLevel,
)
from evacuation_router.models.routing import (
    NodeHazardInput,
    PreviousRoute,
    RouteResult,
    RouteStatus,
    RoutingConfig,
)
from evacuation_router.services.facility_loader import load_facility
from evacuation_router.services.hazard_evaluator import evaluate_node_telemetry
from evacuation_router.services.routing_service import (
    RoutingValidationError,
    route_safest_exit,
)
from factories import make_node_hazard, make_safe_hazards, make_telemetry
from pydantic import ValidationError


@pytest.fixture
def graph() -> FacilityGraph:
    """Return the validated sample graph."""

    return load_facility(SAMPLE_FACILITY_PATH)


def test_shortest_safe_route_and_path_reconstruction(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Zero hazard selects the expected optimal route and reconstructed edges."""

    result = _route(graph, routing_config, "room-a")

    assert result.selected_exit == "exit-west"
    assert result.path == ("room-a", "corridor-west", "exit-west")
    assert result.traversed_edge_ids == ("c01", "c06")
    assert result.total_cost == 13.0
    assert result.total_distance == 13.0
    assert result.status is RouteStatus.SAFE_ROUTE


def test_cyclic_graph_terminates_and_tie_is_deterministic(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Cyclic alternatives terminate and equal-cost exits resolve by exit ID."""

    result = _route(graph, routing_config, "junction-center")

    assert result.selected_exit == "exit-east"
    assert result.total_distance == 12.0
    assert 0 < result.expanded_node_count <= len(graph.facility.nodes)


def test_one_way_edge_is_not_traversed_in_reverse(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """The east junction cannot reverse the stairwell-to-east one-way edge."""

    result = route_safest_exit(
        graph=graph,
        origin="junction-east",
        hazards=make_safe_hazards(graph),
        edge_closure_overrides={"c11": True},
        config=routing_config,
    ).result

    assert "c13" not in result.traversed_edge_ids


def test_invalid_origin_and_exit_origin(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Unknown origins fail while an exit origin returns a zero-cost route."""

    with pytest.raises(RoutingValidationError, match="does not exist"):
        route_safest_exit(
            graph=graph, origin="missing", hazards={}, config=routing_config
        )
    result = _route(graph, routing_config, "exit-west")
    assert result.path == ("exit-west",)
    assert result.total_cost == 0.0


def test_one_unreachable_exit_is_excluded(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """A closed west exit is excluded while east remains selectable."""

    result = route_safest_exit(
        graph=graph,
        origin="junction-center",
        hazards=make_safe_hazards(graph),
        edge_closure_overrides={"c06": True},
        config=routing_config,
    ).result

    assert result.selected_exit == "exit-east"
    assert "exit-west" in result.unreachable_exits


def test_all_explicitly_closed_exits_return_no_safe_route(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Fallback never silently traverses explicit closures by default."""

    result = route_safest_exit(
        graph=graph,
        origin="junction-center",
        hazards=make_safe_hazards(graph),
        edge_closure_overrides={"c06": True, "c11": True},
        config=routing_config,
    ).result

    assert result.status is RouteStatus.NO_SAFE_ROUTE
    assert result.selected_exit is None
    assert set(result.unreachable_exits) == {"exit-east", "exit-west"}


def test_closer_critical_exit_is_blocked_for_farther_exit(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Critical east-side hazard sends room D toward the farther west exit."""

    hazards = make_safe_hazards(graph)
    hazards["junction-east"] = make_node_hazard(
        node_id="junction-east",
        physical_hazard=0.9,
        effective_hazard=0.9,
        hazard_level="CRITICAL",
    )
    response = route_safest_exit(
        graph=graph,
        origin="room-d",
        hazards=hazards,
        config=routing_config,
    )

    assert response.result.selected_exit == "exit-west"
    assert response.edge_hazard_block_states["c08"]
    assert any(
        edge.edge_id == "c08" and edge.blocked
        for edge in response.result.blocked_edges_considered
    )


def test_farther_safer_exit_beats_subcritical_high_risk_exit(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Subcritical east hazard changes total-cost selection without blocking."""

    hazards = make_safe_hazards(graph)
    hazards["junction-east"] = make_node_hazard(
        node_id="junction-east",
        physical_hazard=0.8,
        effective_hazard=0.8,
        hazard_level="CRITICAL",
    )
    response = route_safest_exit(
        graph=graph,
        origin="room-d",
        hazards=hazards,
        config=routing_config,
    )

    assert response.result.selected_exit == "exit-west"
    assert not response.edge_hazard_block_states["c08"]


def test_high_smoke_evaluation_changes_route(
    graph: FacilityGraph,
    routing_config: RoutingConfig,
    hazard_config: HazardConfig,
) -> None:
    """A real high-smoke hazard evaluation changes route-cost selection."""

    now = datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
    hazards: dict[str, NodeHazardInput | HazardEvaluation] = {
        **make_safe_hazards(graph)
    }
    smoke_evaluation = evaluate_node_telemetry(
        make_telemetry(
            node_id="junction-east",
            observed_at=now,
            smoke_ppm=1200.0,
            occupancy=0,
        ),
        facility_graph=graph,
        config=hazard_config,
        server_received_at=now,
        evaluated_at=now,
    )
    hazards["junction-east"] = smoke_evaluation

    result = route_safest_exit(
        graph=graph,
        origin="room-d",
        hazards=hazards,
        config=routing_config,
    ).result

    assert result.selected_exit == "exit-west"


def test_unknown_missing_data_is_penalized_and_never_safe(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Missing evaluations receive conservative costs and degraded status."""

    result = route_safest_exit(
        graph=graph, origin="room-a", hazards={}, config=routing_config
    ).result

    assert result.status is RouteStatus.DEGRADED_ROUTE
    assert result.aggregate_hazard_cost > 0.0
    assert result.aggregate_uncertainty_cost > 0.0


@pytest.mark.parametrize(
    ("freshness", "level"),
    [("STALE", "CAUTION"), ("EXPIRED", "UNKNOWN")],
)
def test_stale_and_expired_nodes_degrade_route(
    graph: FacilityGraph,
    routing_config: RoutingConfig,
    freshness: str,
    level: str,
) -> None:
    """Stale, expired, and UNKNOWN nodes cannot produce SAFE_ROUTE."""

    hazards = make_safe_hazards(graph)
    hazards["corridor-west"] = make_node_hazard(
        node_id="corridor-west",
        effective_hazard=0.3,
        confidence=0.7,
        hazard_level=level,
        freshness_state=freshness,
    )
    result = route_safest_exit(
        graph=graph, origin="room-a", hazards=hazards, config=routing_config
    ).result

    assert result.status is RouteStatus.DEGRADED_ROUTE
    assert result.aggregate_uncertainty_cost > 0.0


def test_explicit_closure_blocks_with_reason(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """An override closes the west exit corridor with an explicit reason."""

    result = route_safest_exit(
        graph=graph,
        origin="room-a",
        hazards=make_safe_hazards(graph),
        edge_closure_overrides={"c06": True},
        config=routing_config,
    ).result

    assert result.selected_exit == "exit-east"
    assert any(
        edge.edge_id == "c06"
        and any("explicitly closed" in reason for reason in edge.blocked_reasons)
        for edge in result.blocked_edges_considered
    )


def test_congestion_changes_selected_exit(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Destination occupancy on the east corridor reroutes the junction west."""

    result = route_safest_exit(
        graph=graph,
        origin="junction-center",
        hazards=make_safe_hazards(graph),
        occupancy_overrides={"junction-east": 20},
        config=routing_config,
    ).result

    assert result.selected_exit == "exit-west"


def test_zero_and_above_capacity_congestion_cost(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Zero occupancy is free; occupancy above edge capacity costs more."""

    traversal = next(
        item for item in graph.adjacency("corridor-west") if item.edge.id == "c01"
    )
    source = _node_state("corridor-west", 0)
    zero = calculate_edge_cost(
        traversal,
        source_state=source,
        target_state=_node_state("room-a", 0),
        explicitly_closed=False,
        hazard_blocked=False,
        config=routing_config,
    )
    crowded = calculate_edge_cost(
        traversal,
        source_state=source,
        target_state=_node_state("room-a", 24),
        explicitly_closed=False,
        hazard_blocked=False,
        config=routing_config,
    )

    assert zero.congestion_cost == 0.0
    assert crowded.congestion_ratio > 1.0
    assert crowded.congestion_cost > 0.0


def test_invalid_occupancy_and_edge_override_are_rejected(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Overrides must reference valid facility objects and occupancy ranges."""

    with pytest.raises(RoutingValidationError, match="between 0"):
        route_safest_exit(
            graph=graph,
            origin="room-a",
            hazards={},
            occupancy_overrides={"room-a": 25},
            config=routing_config,
        )
    with pytest.raises(RoutingValidationError, match="does not exist"):
        route_safest_exit(
            graph=graph,
            origin="room-a",
            hazards={},
            edge_closure_overrides={"missing": True},
            config=routing_config,
        )


def test_fallback_analysis_is_never_safe(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Hazard-relaxed diagnostics are explicitly labelled as fallback."""

    hazards = make_safe_hazards(graph)
    for node_id in ("exit-west", "exit-east"):
        hazards[node_id] = make_node_hazard(
            node_id=node_id,
            physical_hazard=1.0,
            effective_hazard=1.0,
            hazard_level="CRITICAL",
        )
    result = route_safest_exit(
        graph=graph, origin="junction-center", hazards=hazards, config=routing_config
    ).result

    assert result.status is RouteStatus.FALLBACK_ANALYSIS
    assert "not a safe route" in result.explanation[0]


def test_cost_breakdown_aggregates_and_latency(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Edge and route totals remain explainable and measured."""

    result = _route(graph, routing_config, "room-a")

    for edge in result.edge_costs:
        assert edge.total_cost == pytest.approx(
            edge.distance_cost
            + edge.hazard_cost
            + edge.congestion_cost
            + edge.uncertainty_cost
        )
    assert result.total_cost == pytest.approx(
        sum(edge.total_cost for edge in result.edge_costs)
    )
    assert result.aggregate_hazard_cost == pytest.approx(
        sum(edge.hazard_cost for edge in result.edge_costs)
    )
    assert result.routing_latency_ms >= 0.0


def test_route_stability_retains_changes_and_replaces(
    graph: FacilityGraph, routing_config: RoutingConfig
) -> None:
    """Valid prior routes honor improvement threshold; blocked routes never persist."""

    previous = PreviousRoute(
        selected_exit="exit-east",
        path=(
            "room-a",
            "corridor-west",
            "junction-center",
            "junction-east",
            "exit-east",
        ),
        traversed_edge_ids=("c01", "c04", "c10", "c11"),
        total_cost=21.0,
    )
    hazards = make_safe_hazards(graph)
    retained = route_safest_exit(
        graph=graph,
        origin="room-a",
        hazards=hazards,
        previous_route=previous,
        config=routing_config.model_copy(
            update={"minimum_route_change_improvement": 20.0}
        ),
    ).result
    changed = route_safest_exit(
        graph=graph,
        origin="room-a",
        hazards=hazards,
        previous_route=previous,
        config=routing_config,
    ).result
    unsafe = route_safest_exit(
        graph=graph,
        origin="room-a",
        hazards=hazards,
        previous_route=previous,
        edge_closure_overrides={"c11": True},
        config=routing_config,
    ).result
    degraded_hazards = make_safe_hazards(graph)
    degraded_hazards["junction-east"] = make_node_hazard(
        node_id="junction-east",
        effective_hazard=0.3,
        confidence=0.5,
        hazard_level="UNKNOWN",
        freshness_state="STALE",
    )
    degraded_previous = route_safest_exit(
        graph=graph,
        origin="room-a",
        hazards=degraded_hazards,
        previous_route=previous,
        config=routing_config.model_copy(
            update={"minimum_route_change_improvement": 100.0}
        ),
    ).result

    assert retained.selected_exit == "exit-east"
    assert "Retained" in retained.explanation[0]
    assert changed.selected_exit == "exit-west"
    assert unsafe.selected_exit == "exit-west"
    assert "replaced immediately" in unsafe.explanation[-1]
    assert degraded_previous.selected_exit == "exit-west"
    assert "replaced immediately" in degraded_previous.explanation[-1]


def test_config_rejects_invalid_hysteresis(routing_config: RoutingConfig) -> None:
    """Block threshold must remain above the unblock threshold."""

    values = routing_config.model_dump()
    values["critical_hazard_block_threshold"] = 0.5
    with pytest.raises(ValidationError, match="must exceed"):
        RoutingConfig.model_validate(values)


def _route(graph: FacilityGraph, config: RoutingConfig, origin: str) -> RouteResult:
    """Route with trusted zero-hazard snapshots for every node."""

    return route_safest_exit(
        graph=graph, origin=origin, hazards=make_safe_hazards(graph), config=config
    ).result


def _node_state(node_id: str, occupancy: int) -> RoutingNodeState:
    """Build a trusted node state for direct edge-cost tests."""

    return RoutingNodeState(
        node_id=node_id,
        physical_hazard=0.0,
        effective_hazard=0.0,
        confidence=1.0,
        hazard_level=HazardLevel.SAFE,
        freshness_state=FreshnessState.FRESH,
        occupancy=occupancy,
        missing_evaluation=False,
    )
