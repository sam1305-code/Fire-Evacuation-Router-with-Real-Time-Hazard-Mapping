# Routing benchmark results

## Environment

- Date: 2026-07-26
- Platform: macOS 26.5.1, Apple arm64
- Python: 3.12.1
- Facility: `configs/sample_facility.json`
- Nodes: 13
- Edges: 14
- Origin: `room-a`
- Input: fresh, fully confident, zero-hazard snapshots for all nodes
- Runs: 1,000

## Results

| Metric | Measured latency |
|---|---:|
| Median | 0.2022295 ms |
| p95 | 0.243209 ms |
| Maximum | 0.855167 ms |

All 1,000 runs returned the same selected exit, node path, edge path, and total cost.

The benchmark uses the repository's `benchmark_routing` utility and measures routing calculation with `perf_counter_ns()`. It excludes HTTP parsing and serialization. These are local development measurements on a small demonstration graph, not hard real-time guarantees and not evidence of certified life-safety performance. Different machines, graph sizes, inputs, and concurrent workloads will produce different results.
