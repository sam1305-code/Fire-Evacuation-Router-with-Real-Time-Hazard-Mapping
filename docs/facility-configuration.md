# Facility configuration

Facility layouts are external JSON documents. Python source contains no built-in floor plan. At process creation, the application loads the path selected by `EVAC_FACILITY_CONFIG_PATH`, parses it into immutable typed models, validates graph semantics, and builds deterministic lookup indexes. The default is `configs/sample_facility.json`.

The machine-readable JSON Schema is `configs/facility.schema.json`. Pydantic performs the authoritative runtime field validation, followed by graph-level semantic validation.

## Top-level schema

| Field | Type | Meaning |
|---|---|---|
| `id` | identifier string | Stable facility identifier |
| `name` | non-empty string | Human-readable facility name |
| `version` | optional string | Configuration revision supplied by its author |
| `nodes` | array of nodes | Ordered graph locations |
| `edges` | array of edges | Ordered traversable corridors |
| `exits` | array of node IDs | Ordered set of evacuation exits |

Identifiers must begin with an ASCII letter or digit and may then contain letters, digits, hyphens, and underscores. They are case-sensitive and must be unique within their relevant collection.

## Node fields

| Field | Type | Meaning |
|---|---|---|
| `id` | identifier string | Stable node identifier |
| `name` | non-empty string | Display name |
| `node_type` | node-type enum | Semantic role |
| `coordinates.x` | finite number | Horizontal position in metres |
| `coordinates.y` | finite number | Vertical position in metres |
| `coordinates.floor` | optional integer | Floor identifier; omitted or `null` when not needed |
| `initial_occupancy` | integer ≥ 0 | People present when the facility state is initialized |
| `maximum_occupancy` | integer ≥ 0 | Configured maximum people represented at the node |

Supported node types are:

- `ROOM`
- `CORRIDOR`
- `JUNCTION`
- `EXIT`
- `STAIRWELL`
- `ASSEMBLY_POINT`

Coordinates define a shared, metre-based plotting space for each floor. They support later visualization and A* heuristic work; no route search is implemented in Milestone 2.

## Edge fields

| Field | Type | Meaning |
|---|---|---|
| `id` | identifier string | Stable corridor identifier |
| `source` | node ID | Forward traversal origin |
| `target` | node ID | Forward traversal destination |
| `distance_m` | number > 0 | Physical corridor length in metres |
| `capacity` | integer > 0 | Prototype concurrent person capacity |
| `bidirectional` | boolean | Whether reverse traversal is also permitted |
| `explicitly_closed` | boolean | Administrative corridor closure state |

Every edge defines traversal from `source` to `target`. A bidirectional edge additionally defines traversal from `target` to `source`. A one-way edge does not create that reverse traversal. Self-loops are not supported.

Closed edges remain available through graph lookup so the API can expose their state, but open-only adjacency excludes them. Closed edges are also excluded when validating exit reachability.

Corridor capacity is a prototype graph parameter measured in people. It does not represent a certified egress capacity and requires professional validation before any real-world use.

## Occupancy semantics

`initial_occupancy` is the starting number of people associated with a node. It must not exceed `maximum_occupancy`. Milestone 2 does not update occupancy dynamically. Runtime telemetry and congestion behavior remain planned.

An occupied non-assembly node must be able to reach at least one configured exit using open edges and their defined traversal directions. Missing connectivity therefore fails startup instead of allowing an unsafe empty or partial graph.

## Exit semantics and connectivity policy

Each item in `exits` must:

- be unique;
- reference an existing node;
- reference a node whose `node_type` is `EXIT`; and
- have at least one incident open corridor.

The facility need not be one undirected connected component. Instead, every non-assembly node must have a directed path to at least one exit through edges that are not explicitly closed. This policy supports one-way movement while ensuring every traversable internal location has an evacuation destination.

An isolated `ASSEMBLY_POINT` is allowed because it can represent an external visualization landmark rather than an indoor routing origin. If connected, its edge direction is still preserved. Other isolated nodes are invalid. Occupied nodes receive a specific reachability error.

## Semantic validation rules

The loader rejects:

- facilities without nodes, edges, or exits;
- duplicate node, edge, or exit IDs;
- missing edge source or target nodes;
- unsupported self-loops;
- duplicate directed connections, including overlaps introduced by bidirectional edges;
- non-positive distance or corridor capacity;
- non-boolean direction or closure flags;
- negative occupancy or initial occupancy above maximum;
- non-finite coordinates;
- unknown exit IDs or exits whose node type is not `EXIT`;
- exits disconnected from open corridors; and
- any non-assembly node that cannot reach an exit through open directed traversals.

Malformed JSON, typed-model failures, and semantic graph failures use distinct exception types so startup errors identify the appropriate configuration layer.

## Minimal example

```json
{
  "id": "small-office",
  "name": "Small Office",
  "version": "1.0",
  "nodes": [
    {
      "id": "room-1",
      "name": "Office",
      "node_type": "ROOM",
      "coordinates": {"x": 0.0, "y": 0.0, "floor": 1},
      "initial_occupancy": 3,
      "maximum_occupancy": 8
    },
    {
      "id": "exit-1",
      "name": "Main Exit",
      "node_type": "EXIT",
      "coordinates": {"x": 5.0, "y": 0.0, "floor": 1},
      "initial_occupancy": 0,
      "maximum_occupancy": 10
    }
  ],
  "edges": [
    {
      "id": "corridor-1",
      "source": "room-1",
      "target": "exit-1",
      "distance_m": 5.0,
      "capacity": 6,
      "bidirectional": true,
      "explicitly_closed": false
    }
  ],
  "exits": ["exit-1"]
}
```

## Sample facility overview

`configs/sample_facility.json` contains 13 nodes and 14 corridors on one demonstration floor. It includes five rooms, corridor and junction nodes, two exits, one stairwell, one external assembly point, several occupied rooms, unequal corridor distances and capacities, and alternate paths between the west and east sides.

Most corridors are bidirectional. The stairwell-to-east-junction corridor and exit-to-assembly corridor demonstrate one-way traversal. All corridors are open by default, so the sample starts as a valid fully usable prototype configuration.

## Selecting another configuration

Use an environment variable before starting the API:

```bash
export EVAC_FACILITY_CONFIG_PATH="configs/custom_facility.json"
make run
```

Relative paths are resolved from the process working directory. Running repository commands from the repository root is therefore recommended. Absolute paths are accepted when needed, but committed configuration and documentation must not contain machine-specific paths.
