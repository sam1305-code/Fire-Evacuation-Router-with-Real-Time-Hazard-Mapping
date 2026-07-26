"""Manual heap-based A* search over a validated FacilityGraph."""

from dataclasses import dataclass
from heapq import heappop, heappush
from math import hypot, inf

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.models.routing import EdgeCostBreakdown, RoutingConfig

TraversalKey = tuple[str, str, str]


@dataclass(frozen=True, slots=True)
class AStarResult:
    """Internal path-search result for one requested exit."""

    path: tuple[str, ...]
    edge_ids: tuple[str, ...]
    total_cost: float
    total_distance: float
    expanded_node_count: int


def astar_to_exit(
    graph: FacilityGraph,
    *,
    origin: str,
    goal: str,
    edge_costs: dict[TraversalKey, EdgeCostBreakdown],
    config: RoutingConfig,
    allow_hazard_blocked: bool = False,
    allow_explicitly_closed: bool = False,
) -> AStarResult | None:
    """Find the optimal risk-adjusted path to one exit using custom A*."""

    if origin == goal:
        return AStarResult((origin,), (), 0.0, 0.0, 0)
    geometry_scale = _geometry_scale(graph)
    open_heap: list[tuple[float, float, float, tuple[str, ...], str]] = []
    start_path = (origin,)
    heappush(
        open_heap,
        (
            _heuristic(graph, origin, goal, geometry_scale, config),
            0.0,
            0.0,
            start_path,
            origin,
        ),
    )
    best: dict[str, tuple[float, float, tuple[str, ...]]] = {
        origin: (0.0, 0.0, start_path)
    }
    came_from: dict[str, tuple[str, str]] = {}
    expanded: set[str] = set()

    while open_heap:
        _, current_cost, current_distance, path_key, current = heappop(open_heap)
        if current in expanded:
            continue
        if best.get(current) != (current_cost, current_distance, path_key):
            continue
        if current == goal:
            path, edge_ids = _reconstruct(came_from, origin, goal)
            return AStarResult(
                path, edge_ids, current_cost, current_distance, len(expanded)
            )
        expanded.add(current)
        for traversal in graph.adjacency(current):
            breakdown = edge_costs[(traversal.edge.id, current, traversal.target)]
            if not _can_traverse(
                breakdown,
                allow_hazard_blocked=allow_hazard_blocked,
                allow_explicitly_closed=allow_explicitly_closed,
            ):
                continue
            target = traversal.target
            if target in expanded:
                continue
            new_cost = current_cost + breakdown.total_cost
            new_distance = current_distance + breakdown.distance_m
            new_path = (*path_key, target)
            candidate = (new_cost, new_distance, new_path)
            if candidate >= best.get(target, (inf, inf, ("~",))):
                continue
            best[target] = candidate
            came_from[target] = (current, traversal.edge.id)
            heuristic = _heuristic(graph, target, goal, geometry_scale, config)
            heappush(
                open_heap,
                (
                    new_cost + heuristic,
                    new_cost,
                    new_distance,
                    new_path,
                    target,
                ),
            )
    return None


def _can_traverse(
    breakdown: EdgeCostBreakdown,
    *,
    allow_hazard_blocked: bool,
    allow_explicitly_closed: bool,
) -> bool:
    """Apply normal or explicitly requested fallback relaxation."""

    if not breakdown.blocked:
        return True
    for reason in breakdown.blocked_reasons:
        if "explicitly closed" in reason and not allow_explicitly_closed:
            return False
        if "hazard" in reason and not allow_hazard_blocked:
            return False
        if ("UNKNOWN" in reason or "expired" in reason) and not allow_hazard_blocked:
            return False
    return True


def _reconstruct(
    came_from: dict[str, tuple[str, str]], origin: str, goal: str
) -> tuple[tuple[str, ...], tuple[str, ...]]:
    """Reconstruct ordered node and edge identifiers from predecessors."""

    nodes = [goal]
    edges: list[str] = []
    current = goal
    while current != origin:
        previous, edge_id = came_from[current]
        nodes.append(previous)
        edges.append(edge_id)
        current = previous
    nodes.reverse()
    edges.reverse()
    return tuple(nodes), tuple(edges)


def _geometry_scale(graph: FacilityGraph) -> float:
    """Bound Euclidean distance by configured corridor distances."""

    ratios: list[float] = [1.0]
    for edge in graph.facility.edges:
        source = graph.coordinates(edge.source)
        target = graph.coordinates(edge.target)
        if source.floor != target.floor:
            continue
        geometric = hypot(target.x - source.x, target.y - source.y)
        if geometric > 0.0:
            ratios.append(edge.distance_m / geometric)
    return min(ratios)


def _heuristic(
    graph: FacilityGraph,
    node_id: str,
    goal_id: str,
    geometry_scale: float,
    config: RoutingConfig,
) -> float:
    """Return an admissible distance-only lower bound, or zero across floors."""

    node = graph.coordinates(node_id)
    goal = graph.coordinates(goal_id)
    if node.floor != goal.floor:
        return 0.0
    euclidean = hypot(goal.x - node.x, goal.y - node.y)
    return euclidean * geometry_scale * config.distance_weight * config.heuristic_weight
