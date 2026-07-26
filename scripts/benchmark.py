"""Reproduce development-only latency and simulator throughput measurements."""

import json
from datetime import UTC, datetime
from math import ceil
from pathlib import Path
from statistics import median
from time import perf_counter
from typing import Any

from evacuation_router.core.routing_benchmark import benchmark_routing
from evacuation_router.main import create_app
from evacuation_router.models.hazard import FreshnessState, HazardLevel
from evacuation_router.models.routing import NodeHazardInput
from evacuation_router.services.facility_loader import load_facility
from evacuation_router.services.routing_config_loader import load_routing_config
from evacuation_router.settings import Settings
from fastapi.testclient import TestClient

from simulator.simulator import FireEvacuationSimulator

ROOT = Path(__file__).resolve().parents[1]


def distribution(values: list[float]) -> dict[str, float]:
    """Return median, nearest-rank p95, and maximum for milliseconds."""

    ordered = sorted(values)
    return {
        "median_ms": median(ordered),
        "p95_ms": ordered[max(0, ceil(0.95 * len(ordered)) - 1)],
        "maximum_ms": max(ordered),
    }


def telemetry(sequence: int) -> dict[str, Any]:
    """Build one valid benchmark packet with an increasing sequence."""

    return {
        "node_id": "room-a",
        "sequence_number": sequence,
        "device_uptime_ms": sequence * 1000,
        "observed_at": datetime.now(UTC).isoformat(),
        "temperature_c": 25.0,
        "smoke_ppm": 5.0,
        "flame_intensity": 0.0,
        "occupancy": 10,
        "sensor_health": "HEALTHY",
        "communication_health": "ONLINE",
    }


def main() -> None:
    """Measure routing, in-process API/WS, and pure simulator generation."""

    graph = load_facility(ROOT / "configs/sample_facility.json")
    routing_config = load_routing_config(ROOT / "configs/routing_defaults.json")
    hazards = {
        node.id: NodeHazardInput(
            node_id=node.id,
            physical_hazard=0.0,
            effective_hazard=0.0,
            confidence=1.0,
            hazard_level=HazardLevel.SAFE,
            freshness_state=FreshnessState.FRESH,
        )
        for node in graph.facility.nodes
    }

    routing = benchmark_routing(
        graph=graph,
        origin="room-a",
        hazards=hazards,
        config=routing_config,
        run_count=1000,
    )

    app = create_app(Settings(enable_background_freshness_refresh=False))
    telemetry_latencies: list[float] = []
    websocket_latencies: list[float] = []
    with TestClient(app) as client:
        for sequence in range(1, 201):
            started = perf_counter()
            response = client.post("/api/telemetry", json=telemetry(sequence))
            response.raise_for_status()
            telemetry_latencies.append((perf_counter() - started) * 1000.0)
        client.post("/api/reset").raise_for_status()
        with client.websocket_connect("/ws/dashboard") as socket:
            socket.receive_json()
            for sequence in range(1, 101):
                started = perf_counter()
                response = client.post("/api/telemetry", json=telemetry(sequence))
                response.raise_for_status()
                socket.receive_json()
                websocket_latencies.append((perf_counter() - started) * 1000.0)

    facility = json.loads(
        (ROOT / "configs/sample_facility.json").read_text(encoding="utf-8")
    )
    simulator = FireEvacuationSimulator(facility, "smouldering", seed=42)
    started = perf_counter()
    payload_count = sum(len(simulator.tick()) for _ in range(1000))
    elapsed = perf_counter() - started

    report = {
        "routing": routing.model_dump(),
        "telemetry_http_in_process": {
            "run_count": 200,
            **distribution(telemetry_latencies),
        },
        "http_and_websocket_in_process": {
            "run_count": 100,
            **distribution(websocket_latencies),
        },
        "simulator_generation": {
            "tick_count": 1000,
            "payload_count": payload_count,
            "elapsed_seconds": elapsed,
            "payloads_per_second": payload_count / elapsed,
        },
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
