"""Descriptive and generous-bound benchmark tests for sample routing."""

from conftest import SAMPLE_FACILITY_PATH
from evacuation_router.core.routing_benchmark import benchmark_routing
from evacuation_router.models.routing import RoutingConfig
from evacuation_router.services.facility_loader import load_facility
from factories import make_safe_hazards


def test_repeated_benchmark_reports_distribution(
    routing_config: RoutingConfig,
) -> None:
    """Repeated routing reports deterministic median, p95, and maximum latency."""

    graph = load_facility(SAMPLE_FACILITY_PATH)
    benchmark = benchmark_routing(
        graph=graph,
        origin="room-a",
        hazards=make_safe_hazards(graph),
        config=routing_config,
        run_count=100,
    )

    assert benchmark.run_count == 100
    assert benchmark.node_count == 13
    assert benchmark.edge_count == 14
    assert 0.0 <= benchmark.median_ms <= benchmark.p95_ms <= benchmark.maximum_ms
    assert benchmark.deterministic
    assert benchmark.maximum_ms < 1000.0
