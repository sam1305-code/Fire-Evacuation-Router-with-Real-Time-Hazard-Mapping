# Dynamic safest-exit routing

## Scope and safety status

Milestone 4 performs stateless routing over one validated facility and one supplied hazard/occupancy snapshot. It does not ingest WebSockets, maintain global telemetry, predict fire spread, or control physical guidance hardware.

This is an engineering prototype, not a certified life-safety system. Coefficients and policies in `configs/routing_defaults.json` are demonstration values and require professional validation before any real-world use.

## Graph and traversal

Rooms, corridors, junctions, stairwells, and exits are graph nodes. Corridor edges retain physical distance, capacity, direction, and explicit closure state. A bidirectional corridor contributes two directional traversals; a one-way corridor contributes only `source → target`.

The routing service validates the origin, hazard node IDs, occupancy node IDs/ranges, closure edge IDs, and prior block-state edge IDs. Missing hazard evaluations are never silently considered safe.

## Edge hazard and UNKNOWN

For directional traversal `u → v`:

```text
edge_hazard = max(u.effective_hazard, v.effective_hazard)
```

An `UNKNOWN` evaluation is raised to at least `unknown_hazard_floor`. A missing evaluation is represented internally as `UNKNOWN`, `EXPIRED`, zero confidence, and the configured hazard floor. Routing uncertainty is the maximum of `1 - confidence` and applicable UNKNOWN/stale/expired routing penalties.

The effective hazard already contains sensor-fusion uncertainty. Routing deliberately adds a separate uncertainty cost because data trust affects route preference independently from estimated hazard severity. The two terms are exposed separately rather than hidden inside one coefficient.

`UNKNOWN` or missing data makes any traversed route `DEGRADED_ROUTE`; it can never produce `SAFE_ROUTE`. Configuration may additionally block UNKNOWN or expired nodes.

## Congestion

Directional congestion uses destination-node occupancy:

```text
ratio = min(destination_occupancy / corridor_capacity,
            maximum_congestion_ratio)

congestion_cost = congestion_weight
                × ratio ^ congestion_exponent
                × distance_m
```

Zero occupancy adds zero congestion cost. Occupancy above corridor capacity is supported and penalized nonlinearly; the ratio is capped only for numerical stability. Facility validation guarantees positive corridor capacity. Occupancy overrides must remain within the node's configured maximum.

## Edge cost

```text
distance_cost = distance_weight × distance_m

hazard_cost = hazard_weight
            × edge_hazard ^ hazard_exponent
            × distance_m

uncertainty_cost = uncertainty_weight
                 × edge_uncertainty
                 × distance_m

total_cost = distance_cost
           + hazard_cost
           + congestion_cost
           + uncertainty_cost
```

Every traversed edge returns all component values, distance, normalized inputs, total, block state, and block reasons. Route aggregates are sums of those same breakdowns; cost logic is not duplicated in A*.

## Blocking and hysteresis

- Explicit closures block traversal when `block_explicitly_closed_edges` is enabled.
- An unblocked edge becomes hazard-blocked at `edge_hazard >= critical_hazard_block_threshold`.
- A previously blocked edge remains blocked while hazard is above `hazard_unblock_threshold`.
- It opens at or below the unblock threshold.
- Explicit closure is evaluated independently and overrides hazard unblocking.
- Prior block state is request input; updated state is response output. There is no hidden mutable state.

## Custom A*

The production search uses only Python's standard library:

- heap-based open set;
- best g-score, distance, and path-key tracking;
- f-score ordering;
- predecessor node/edge tracking;
- expanded set;
- deterministic path reconstruction; and
- explicit unreachable results.

One A* search runs independently for each configured exit. Reachable candidates are ordered by:

1. total risk-adjusted cost;
2. total physical distance; and
3. lexicographic exit ID.

This evaluates all exits rather than selecting the nearest geometric exit first.

## Heuristic admissibility

The heuristic contains only a guaranteed lower bound on distance cost:

```text
h(n) = euclidean_2d(n, goal)
     × geometry_scale
     × distance_weight
     × heuristic_weight
```

`geometry_scale` is the minimum of `1.0` and each same-floor corridor's `distance_m / geometric_length`. Therefore scaled straight-line distance cannot exceed a path's configured corridor distance. `heuristic_weight` is constrained to `[0, 1]`. Hazard, congestion, and uncertainty are non-negative and are never included in the heuristic.

If node and goal floors differ, the heuristic is zero because vertical physical distance is not modeled. A zero heuristic remains optimal and reduces A* to Dijkstra behavior for that search.

## Route status

- `SAFE_ROUTE`: every traversed node has fresh, fully confident, non-UNKNOWN data; no block or fallback is traversed.
- `DEGRADED_ROUTE`: traversable normal route containing missing, UNKNOWN, stale, expired, or reduced-confidence data.
- `NO_SAFE_ROUTE`: no exit is reachable under normal rules and no configured fallback path exists.
- `FALLBACK_ANALYSIS`: diagnostic path found only after explicitly configured constraint relaxation. It is never labelled safe.

Fallback defaults allow analysis across hazard-blocked edges but not explicitly closed corridors. The result states why normal routing failed. This analysis must not be used as an automatic safe evacuation instruction.

## Route stability

The optional previous route is request data, not hidden state. It is reconstructed and repriced using the current snapshot. A valid previous route is retained when:

```text
previous_current_cost - candidate_cost
    < minimum_route_change_improvement
```

It changes when improvement meets the threshold. A malformed, directionally invalid, unknown-exit, or currently blocked previous path is replaced immediately; stability never retains an unsafe route.

## Latency

Routing uses `time.perf_counter_ns()` and reports milliseconds. Timing covers input-normalized routing calculation—node snapshots, edge costs, block updates, searches, selection, fallback, and stability—but excludes HTTP serialization.

## Worked sample route

With fresh zero-hazard snapshots and default initial occupancy, `room-a` selects:

```text
room-a → corridor-west → exit-west
edges: c01, c06
distance: 13 m
total cost: 13
status: SAFE_ROUTE
```

Making `junction-east` critically hazardous blocks adjacent east-side corridors and sends `room-d` through the central and west corridors to `exit-west`, even though the east exit is geometrically closer.

## Limitations

- Routing is stateless and operates only on request snapshots.
- Floor-to-floor heuristic distance falls back to zero.
- Occupancy is a node snapshot, not a pedestrian-flow simulation.
- Fallback analysis is diagnostic and not certified guidance.
- Route latency measurements are development observations, not hard real-time guarantees.
- No predictive fire spread, global state, WebSockets, simulator, dashboard, or firmware integration is implemented yet.
