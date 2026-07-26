# Development performance report

Measurements were taken on 2026-07-26 on a macOS arm64 development host using
Python 3.12.1, Node 24.10.0, and the committed 13-node/14-edge sample facility.
CPU model details were not available to the sandbox. Results are development
observations, not capacity plans, hard-real-time guarantees, or hardware timing.

Reproduce software measurements with `python scripts/benchmark.py`; build sizes use
`npm --prefix frontend run build` and `make firmware-build`.

| Measurement | Runs | Median | p95 | Maximum |
|---|---:|---:|---:|---:|
| Manual A* safest-exit routing | 1,000 | 0.199 ms | 0.219 ms | 10.295 ms |
| Telemetry HTTP processing through in-process TestClient | 200 | 1.886 ms | 2.195 ms | 7.004 ms |
| HTTP acceptance plus WebSocket receipt through in-process TestClient | 100 | 2.349 ms | 2.683 ms | 2.971 ms |

The A* result signature was deterministic across all 1,000 runs. Telemetry timing
includes validation, hazard evaluation, affected route recomputation, atomic commit,
and acknowledgement. WebSocket timing includes the same in-process update and client
receipt; it excludes real network, proxy, rendering, and browser scheduling latency.

Pure seeded smouldering-scenario generation produced 13,000 packets over 1,000 ticks
in 0.0387 seconds, approximately 335,849 packets/second. This is a CPU-loop
measurement without HTTP, configured tick pacing, or sleep time and should not be
interpreted as supported backend throughput.

## Frontend bundle

The production build emitted a 0.46 kB HTML shell, 9.31 kB CSS (3.02 kB gzip), and
207.33 kB JavaScript (65.25 kB gzip). Browser parsing, SVG rendering, and interactive
frame timing were not benchmarked.

## Firmware size

The initial Milestone 8 build used 1,145,417 bytes of flash (87.4%) and 51,900 bytes
of RAM allocation. Removing unnecessary C++ formatted-stream machinery while
preserving exact telemetry output reduced it to:

- flash: 934,253 / 1,310,720 bytes (71.3%);
- RAM: 47,508 / 327,680 bytes (14.5%);
- flash saved: 211,164 bytes;
- RAM saved: 4,392 bytes.

The largest retained groups are the Arduino/ESP32 runtime, Wi-Fi/lwIP, HTTPClient,
mbedTLS/X.509/cryptography for configurable HTTPS, diagnostics/formatting, and flash
constants. Removing HTTPS would reduce dependencies but would violate the configured
transport feature and weaken deployment options. Further reduction is not justified
without feature-specific hardware validation. See `firmware.md` for linker evidence.

## Test coverage

`make coverage` measured 91% overall Python statement coverage: 1,785 of 1,968
statements. Core facility, hazard, routing, state, API, and simulator domain modules
are heavily exercised. The largest intentional gap is the simulator CLI process and
terminal boundary; smaller gaps include periodic background-refresh cancellation,
filesystem error branches, and WebSocket network-exception cleanup. These are covered
through integration or manual smoke boundaries where appropriate. Firmware GPIO,
Wi-Fi/NTP, Arduino framework behavior, browser rendering, Nginx, and Docker are not
part of Python line coverage. Raising the percentage with tests that merely execute
terminal plumbing is not preferred over meaningful boundary coverage.
