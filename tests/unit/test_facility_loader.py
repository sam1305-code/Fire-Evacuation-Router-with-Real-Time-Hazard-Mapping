"""Tests for facility JSON loading, validation, and graph access."""

import json
from copy import deepcopy
from pathlib import Path
from typing import Any, cast

import pytest
from conftest import SAMPLE_FACILITY_PATH, FacilityData, FacilityWriter
from evacuation_router.models.facility import NodeType
from evacuation_router.services.facility_loader import (
    FacilityFileNotFoundError,
    FacilityGraphValidationError,
    FacilityJSONError,
    FacilityModelValidationError,
    load_facility,
)


def test_sample_facility_loads_with_expected_structure() -> None:
    """The committed sample is a valid and realistically sized graph."""

    graph = load_facility(SAMPLE_FACILITY_PATH)

    assert len(graph.facility.nodes) == 13
    assert len(graph.facility.edges) == 14
    assert graph.facility.exits == ("exit-west", "exit-east")
    assert tuple(node.id for node in graph.exits()) == ("exit-west", "exit-east")
    assert graph.node("stairwell-1").node_type is NodeType.STAIRWELL
    assert graph.edge("c01").distance_m == 5.0
    assert graph.coordinates("junction-center").x == 8.0
    assert graph.explicitly_closed_edges() == ()


def test_graph_adjacency_is_deterministic_and_honours_direction() -> None:
    """Bidirectional edges reverse, while one-way edges do not."""

    graph = load_facility(SAMPLE_FACILITY_PATH)

    room_a_neighbours = tuple(node.id for node in graph.neighbours("room-a"))
    west_neighbours = tuple(node.id for node in graph.neighbours("corridor-west"))
    stairwell_neighbours = tuple(node.id for node in graph.neighbours("stairwell-1"))
    east_neighbours = tuple(node.id for node in graph.neighbours("junction-east"))

    assert room_a_neighbours == ("corridor-west",)
    assert west_neighbours == ("exit-west", "junction-center", "room-a", "room-b")
    assert "junction-east" in stairwell_neighbours
    assert "stairwell-1" not in east_neighbours


def test_occupied_node_lookup_preserves_configuration_order() -> None:
    """Only nodes with non-zero initial occupancy are returned."""

    graph = load_facility(SAMPLE_FACILITY_PATH)

    assert tuple(node.id for node in graph.occupied_nodes()) == (
        "room-a",
        "room-b",
        "room-d",
        "room-e",
    )


def test_closed_edges_can_be_excluded_from_adjacency(
    facility_data: FacilityData, write_facility: FacilityWriter
) -> None:
    """The graph retains closure state and supports open-only adjacency."""

    _edge_by_id(facility_data, "c10")["explicitly_closed"] = True
    graph = load_facility(write_facility(facility_data))

    all_edge_ids = tuple(
        traversal.edge.id for traversal in graph.adjacency("junction-center")
    )
    open_edge_ids = tuple(
        traversal.edge.id
        for traversal in graph.adjacency("junction-center", include_closed=False)
    )
    assert "c10" in all_edge_ids
    assert "c10" not in open_edge_ids
    assert tuple(edge.id for edge in graph.explicitly_closed_edges()) == ("c10",)


def test_missing_file_has_specific_error(tmp_path: Path) -> None:
    """A missing path is distinguishable from malformed configuration."""

    missing_path = tmp_path / "missing.json"

    with pytest.raises(FacilityFileNotFoundError, match="does not exist"):
        load_facility(missing_path)


def test_malformed_json_has_location(tmp_path: Path) -> None:
    """Malformed JSON reports its source location."""

    path = tmp_path / "facility.json"
    path.write_text('{"id":', encoding="utf-8")

    with pytest.raises(FacilityJSONError, match=r"line 1, column 7"):
        load_facility(path)


@pytest.mark.parametrize(
    ("mutation", "message"),
    [
        (
            lambda data: _nodes(data).append(deepcopy(_nodes(data)[0])),
            "duplicate node ID",
        ),
        (
            lambda data: _edges(data).append(deepcopy(_edges(data)[0])),
            "duplicate edge ID",
        ),
        (
            lambda data: data.update(exits=["exit-west", "exit-west"]),
            "duplicate exit ID",
        ),
        (lambda data: _edges(data)[0].update(source="unknown"), "does not exist"),
        (lambda data: data.update(exits=["unknown"]), "does not reference"),
        (lambda data: data.update(exits=["room-a"]), "not typed EXIT"),
        (lambda data: data.update(exits=[]), "at least one exit"),
        (
            lambda data: _edges(data).append(
                {
                    **deepcopy(_edges(data)[0]),
                    "id": "duplicate-connection",
                }
            ),
            "duplicate directed connection",
        ),
        (
            lambda data: _edges(data)[0].update(source="room-a", target="room-a"),
            "self-loop",
        ),
    ],
    ids=[
        "duplicate-node",
        "duplicate-edge-id",
        "duplicate-exit-id",
        "missing-endpoint",
        "unknown-exit",
        "non-exit-node",
        "no-exits",
        "duplicate-connection",
        "self-loop",
    ],
)
def test_semantically_invalid_facilities_are_rejected(
    facility_data: FacilityData,
    write_facility: FacilityWriter,
    mutation: Any,
    message: str,
) -> None:
    """Invalid identifiers and graph relationships fail semantic validation."""

    mutation(facility_data)

    with pytest.raises(FacilityGraphValidationError, match=message):
        load_facility(write_facility(facility_data))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("distance_m", -1.0, "greater than 0"),
        ("distance_m", 0.0, "greater than 0"),
        ("capacity", 0, "greater than 0"),
        ("bidirectional", "yes", "valid boolean"),
    ],
)
def test_invalid_edge_fields_are_rejected(
    facility_data: FacilityData,
    write_facility: FacilityWriter,
    field: str,
    value: Any,
    message: str,
) -> None:
    """Distance, capacity, and traversal flags use strict field validation."""

    _edges(facility_data)[0][field] = value

    with pytest.raises(FacilityModelValidationError, match=message):
        load_facility(write_facility(facility_data))


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("initial_occupancy", -1, "greater than or equal to 0"),
        ("maximum_occupancy", -1, "greater than or equal to 0"),
    ],
)
def test_negative_occupancy_is_rejected(
    facility_data: FacilityData,
    write_facility: FacilityWriter,
    field: str,
    value: int,
    message: str,
) -> None:
    """Occupancy values cannot be negative."""

    _nodes(facility_data)[0][field] = value

    with pytest.raises(FacilityModelValidationError, match=message):
        load_facility(write_facility(facility_data))


def test_initial_occupancy_above_maximum_is_rejected(
    facility_data: FacilityData, write_facility: FacilityWriter
) -> None:
    """Initial occupancy cannot exceed the configured room maximum."""

    _nodes(facility_data)[0]["initial_occupancy"] = 25

    with pytest.raises(FacilityGraphValidationError, match="exceeds maximum"):
        load_facility(write_facility(facility_data))


@pytest.mark.parametrize(
    ("field", "message"),
    [
        ("nodes", "at least one node"),
        ("edges", "at least one edge"),
    ],
)
def test_empty_graph_collections_are_rejected(
    facility_data: FacilityData,
    write_facility: FacilityWriter,
    field: str,
    message: str,
) -> None:
    """A facility requires both nodes and traversable edges."""

    facility_data[field] = []

    with pytest.raises(FacilityGraphValidationError, match=message):
        load_facility(write_facility(facility_data))


def test_unreachable_occupied_node_is_rejected(
    facility_data: FacilityData, write_facility: FacilityWriter
) -> None:
    """Closing the sole link from an occupied room makes the graph invalid."""

    _edges(facility_data)[0]["explicitly_closed"] = True

    with pytest.raises(FacilityGraphValidationError, match="occupied node 'room-a'"):
        load_facility(write_facility(facility_data))


def test_disconnected_exit_is_rejected(
    facility_data: FacilityData, write_facility: FacilityWriter
) -> None:
    """An exit must have at least one incident open corridor."""

    _edge_by_id(facility_data, "c06")["explicitly_closed"] = True

    with pytest.raises(FacilityGraphValidationError, match=r"exit-west.*disconnected"):
        load_facility(write_facility(facility_data))


def test_invalid_coordinates_are_rejected(
    facility_data: FacilityData, tmp_path: Path
) -> None:
    """Non-finite coordinates cannot enter the graph model."""

    _nodes(facility_data)[0]["coordinates"]["x"] = float("nan")
    path = tmp_path / "facility.json"
    path.write_text(json.dumps(facility_data, allow_nan=True), encoding="utf-8")

    with pytest.raises(FacilityModelValidationError, match="finite number"):
        load_facility(path)


def _nodes(data: FacilityData) -> list[dict[str, Any]]:
    """Return the mutable node list from test facility data."""

    return cast(list[dict[str, Any]], data["nodes"])


def _edges(data: FacilityData) -> list[dict[str, Any]]:
    """Return the mutable edge list from test facility data."""

    return cast(list[dict[str, Any]], data["edges"])


def _edge_by_id(data: FacilityData, edge_id: str) -> dict[str, Any]:
    """Find an edge in mutable test data by identifier."""

    return next(edge for edge in _edges(data) if edge["id"] == edge_id)
