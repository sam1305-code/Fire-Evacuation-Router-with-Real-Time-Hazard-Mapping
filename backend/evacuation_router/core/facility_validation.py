"""Graph-level semantic validation for parsed facility configurations."""

from collections import Counter, deque
from collections.abc import Iterable

from evacuation_router.models.facility import CorridorEdge, Facility, NodeType


class FacilitySemanticValidationError(ValueError):
    """Raised when a parsed facility is not a valid traversable graph."""

    def __init__(self, errors: Iterable[str]) -> None:
        """Create an exception containing deterministic validation messages."""

        self.errors = tuple(errors)
        super().__init__(
            "Facility semantic validation failed: " + "; ".join(self.errors)
        )


def validate_facility_semantics(facility: Facility) -> None:
    """Validate identity, references, traversal, occupancy, and exit reachability."""

    errors: list[str] = []
    node_ids = [node.id for node in facility.nodes]
    edge_ids = [edge.id for edge in facility.edges]

    if not facility.nodes:
        errors.append("facility must contain at least one node")
    if not facility.edges:
        errors.append("facility must contain at least one edge")
    if not facility.exits:
        errors.append("facility must contain at least one exit")

    errors.extend(_duplicate_errors(node_ids, "node ID"))
    errors.extend(_duplicate_errors(edge_ids, "edge ID"))
    errors.extend(_duplicate_errors(facility.exits, "exit ID"))

    nodes_by_id = {node.id: node for node in facility.nodes}
    valid_edges: list[CorridorEdge] = []
    directed_connections: dict[tuple[str, str], str] = {}

    for edge in facility.edges:
        endpoints_exist = True
        if edge.source not in nodes_by_id:
            errors.append(
                f"edge '{edge.id}' source node '{edge.source}' does not exist"
            )
            endpoints_exist = False
        if edge.target not in nodes_by_id:
            errors.append(
                f"edge '{edge.id}' target node '{edge.target}' does not exist"
            )
            endpoints_exist = False
        if edge.source == edge.target:
            errors.append(f"edge '{edge.id}' is a self-loop, which is not supported")
            endpoints_exist = False
        if endpoints_exist:
            valid_edges.append(edge)

        for connection in _directed_connections(edge):
            existing_edge_id = directed_connections.get(connection)
            if existing_edge_id is not None:
                errors.append(
                    "duplicate directed connection "
                    f"'{connection[0]}' -> '{connection[1]}' in edges "
                    f"'{existing_edge_id}' and '{edge.id}'"
                )
            else:
                directed_connections[connection] = edge.id

    for node in facility.nodes:
        if node.initial_occupancy > node.maximum_occupancy:
            errors.append(
                f"node '{node.id}' initial occupancy exceeds maximum occupancy"
            )

    for exit_id in facility.exits:
        exit_node = nodes_by_id.get(exit_id)
        if exit_node is None:
            errors.append(f"exit ID '{exit_id}' does not reference an existing node")
        elif exit_node.node_type is not NodeType.EXIT:
            errors.append(
                f"node '{exit_id}' is listed as an exit but is not typed EXIT"
            )

    if not errors:
        errors.extend(_reachability_errors(facility, valid_edges))

    if errors:
        raise FacilitySemanticValidationError(errors)


def _duplicate_errors(values: Iterable[str], label: str) -> list[str]:
    """Return stable duplicate identifier errors for a sequence."""

    counts = Counter(values)
    return [
        f"duplicate {label} '{value}'" for value in sorted(counts) if counts[value] > 1
    ]


def _directed_connections(edge: CorridorEdge) -> tuple[tuple[str, str], ...]:
    """Expand an edge into the directed connections that it defines."""

    forward = (edge.source, edge.target)
    if edge.bidirectional:
        return (forward, (edge.target, edge.source))
    return (forward,)


def _reachability_errors(
    facility: Facility, valid_edges: Iterable[CorridorEdge]
) -> list[str]:
    """Validate open-edge exit connectivity under directed traversal rules."""

    adjacency: dict[str, list[str]] = {node.id: [] for node in facility.nodes}
    incident_open_edges = {node.id: 0 for node in facility.nodes}

    for edge in valid_edges:
        if edge.explicitly_closed:
            continue
        adjacency[edge.source].append(edge.target)
        incident_open_edges[edge.source] += 1
        incident_open_edges[edge.target] += 1
        if edge.bidirectional:
            adjacency[edge.target].append(edge.source)

    errors: list[str] = []
    for exit_id in facility.exits:
        if incident_open_edges[exit_id] == 0:
            errors.append(f"exit node '{exit_id}' is disconnected from open corridors")

    exit_ids = set(facility.exits)
    for node in facility.nodes:
        if node.node_type is NodeType.ASSEMBLY_POINT:
            continue
        if not _can_reach_exit(node.id, exit_ids, adjacency):
            if node.initial_occupancy > 0:
                errors.append(f"occupied node '{node.id}' cannot reach any exit")
            else:
                errors.append(f"node '{node.id}' cannot reach any exit")
    return errors


def _can_reach_exit(
    start: str, exits: set[str], adjacency: dict[str, list[str]]
) -> bool:
    """Return whether directed open traversals lead from a node to an exit."""

    pending = deque([start])
    visited: set[str] = set()
    while pending:
        current = pending.popleft()
        if current in exits:
            return True
        if current in visited:
            continue
        visited.add(current)
        pending.extend(
            neighbour for neighbour in adjacency[current] if neighbour not in visited
        )
    return False
