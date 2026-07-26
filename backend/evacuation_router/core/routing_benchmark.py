"""Descriptive benchmark utility for repeated stateless routing calculations."""

from collections.abc import Mapping
from math import ceil
from statistics import median

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.models.hazard import HazardEvaluation
from evacuation_router.models.routing import (
    NodeHazardInput,
    RoutingBenchmarkResult,
    RoutingConfig,
)
from evacuation_router.services.routing_service import route_safest_exit


def benchmark_routing(
    *,
    graph: FacilityGraph,
    origin: str,
    hazards: Mapping[str, NodeHazardInput | HazardEvaluation],
    config: RoutingConfig,
    run_count: int = 200,
) -> RoutingBenchmarkResult:
    """Run deterministic routing repeatedly and summarize measured latency."""

    if run_count <= 0:
        raise ValueError("run_count must be positive")
    latencies: list[float] = []
    signatures: set[tuple[str | None, tuple[str, ...], tuple[str, ...], float]] = set()
    for _ in range(run_count):
        response = route_safest_exit(
            graph=graph, origin=origin, hazards=hazards, config=config
        )
        result = response.result
        latencies.append(result.routing_latency_ms)
        signatures.add(
            (
                result.selected_exit,
                result.path,
                result.traversed_edge_ids,
                result.total_cost,
            )
        )
    ordered = sorted(latencies)
    p95_index = max(0, ceil(0.95 * run_count) - 1)
    return RoutingBenchmarkResult(
        run_count=run_count,
        median_ms=median(ordered),
        p95_ms=ordered[p95_index],
        maximum_ms=max(ordered),
        node_count=len(graph.facility.nodes),
        edge_count=len(graph.facility.edges),
        deterministic=len(signatures) == 1,
    )
