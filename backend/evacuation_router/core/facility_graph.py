"""Deterministic graph access helpers for validated facilities."""

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType

from evacuation_router.models.facility import (
    Coordinates,
    CorridorEdge,
    Facility,
    FacilityNode,
)


@dataclass(frozen=True, slots=True)
class Traversal:
    """One allowed direction through a configured corridor edge."""

    edge: CorridorEdge
    source: str
    target: str

    @property
    def explicitly_closed(self) -> bool:
        """Expose whether this traversal is administratively closed."""

        return self.edge.explicitly_closed


class FacilityGraph:
    """Immutable indexed view of a semantically validated facility."""

    def __init__(self, facility: Facility) -> None:
        """Build deterministic indexes without performing route search."""

        self._facility = facility
        self._nodes: Mapping[str, FacilityNode] = MappingProxyType(
            {node.id: node for node in facility.nodes}
        )
        self._edges: Mapping[str, CorridorEdge] = MappingProxyType(
            {edge.id: edge for edge in facility.edges}
        )
        adjacency: dict[str, list[Traversal]] = {node.id: [] for node in facility.nodes}
        for edge in facility.edges:
            adjacency[edge.source].append(
                Traversal(edge=edge, source=edge.source, target=edge.target)
            )
            if edge.bidirectional:
                adjacency[edge.target].append(
                    Traversal(edge=edge, source=edge.target, target=edge.source)
                )
        self._adjacency: Mapping[str, tuple[Traversal, ...]] = MappingProxyType(
            {
                node_id: tuple(
                    sorted(traversals, key=lambda item: (item.target, item.edge.id))
                )
                for node_id, traversals in adjacency.items()
            }
        )

    @property
    def facility(self) -> Facility:
        """Return the immutable source facility model."""

        return self._facility

    def node(self, node_id: str) -> FacilityNode:
        """Look up a node, raising ``KeyError`` for an unknown identifier."""

        return self._nodes[node_id]

    def edge(self, edge_id: str) -> CorridorEdge:
        """Look up an edge, raising ``KeyError`` for an unknown identifier."""

        return self._edges[edge_id]

    def adjacency(
        self, node_id: str, *, include_closed: bool = True
    ) -> tuple[Traversal, ...]:
        """Return outbound traversals in stable target and edge order."""

        traversals = self._adjacency[node_id]
        if include_closed:
            return traversals
        return tuple(item for item in traversals if not item.explicitly_closed)

    def neighbours(
        self, node_id: str, *, include_closed: bool = True
    ) -> tuple[FacilityNode, ...]:
        """Return outbound neighbouring nodes under directed traversal rules."""

        return tuple(
            self._nodes[item.target]
            for item in self.adjacency(node_id, include_closed=include_closed)
        )

    def exits(self) -> tuple[FacilityNode, ...]:
        """Return configured exits in their stable configuration order."""

        return tuple(self._nodes[exit_id] for exit_id in self._facility.exits)

    def coordinates(self, node_id: str) -> Coordinates:
        """Return physical coordinates for a node."""

        return self.node(node_id).coordinates

    def occupied_nodes(self) -> tuple[FacilityNode, ...]:
        """Return nodes whose configured initial occupancy is non-zero."""

        return tuple(
            node for node in self._facility.nodes if node.initial_occupancy > 0
        )

    def explicitly_closed_edges(self) -> tuple[CorridorEdge, ...]:
        """Return explicitly closed edges in configuration order."""

        return tuple(edge for edge in self._facility.edges if edge.explicitly_closed)
