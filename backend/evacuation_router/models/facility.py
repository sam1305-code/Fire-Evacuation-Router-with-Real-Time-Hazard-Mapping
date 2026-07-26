"""Typed, immutable models for configurable facility graphs."""

from enum import StrEnum
from math import isfinite
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

Identifier = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=100,
        pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$",
    ),
]
DisplayName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
]
PositiveFloat = Annotated[float, Field(gt=0, allow_inf_nan=False)]
PositiveInt = Annotated[int, Field(gt=0)]
NonNegativeInt = Annotated[int, Field(ge=0)]


class NodeType(StrEnum):
    """Supported semantic roles for facility nodes."""

    ROOM = "ROOM"
    CORRIDOR = "CORRIDOR"
    JUNCTION = "JUNCTION"
    EXIT = "EXIT"
    STAIRWELL = "STAIRWELL"
    ASSEMBLY_POINT = "ASSEMBLY_POINT"


class FacilityModel(BaseModel):
    """Shared strict and immutable configuration for facility models."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class Coordinates(FacilityModel):
    """Physical visualization coordinates in metres on an optional floor."""

    x: float
    y: float
    floor: int | None = None

    @field_validator("x", "y")
    @classmethod
    def coordinates_must_be_finite(cls, value: float) -> float:
        """Reject coordinates that cannot be plotted or used by a heuristic."""

        if not isfinite(value):
            raise ValueError("coordinate must be a finite number")
        return value


class FacilityNode(FacilityModel):
    """A location at which occupants can be represented in the graph."""

    id: Identifier
    name: DisplayName
    node_type: NodeType
    coordinates: Coordinates
    initial_occupancy: NonNegativeInt
    maximum_occupancy: NonNegativeInt

    @field_validator("node_type", mode="before")
    @classmethod
    def parse_node_type(cls, value: Any) -> Any:
        """Convert an exact JSON enum string into its typed representation."""

        if isinstance(value, str):
            return NodeType(value)
        return value


class CorridorEdge(FacilityModel):
    """A directed or bidirectional traversable connection between two nodes."""

    id: Identifier
    source: Identifier
    target: Identifier
    distance_m: PositiveFloat
    capacity: PositiveInt
    bidirectional: bool
    explicitly_closed: bool


class Facility(FacilityModel):
    """Complete facility configuration before graph-level semantic validation."""

    id: Identifier
    name: DisplayName
    version: (
        Annotated[
            str,
            StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
        ]
        | None
    ) = None
    nodes: tuple[FacilityNode, ...]
    edges: tuple[CorridorEdge, ...]
    exits: tuple[Identifier, ...]

    @field_validator("nodes", "edges", "exits", mode="before")
    @classmethod
    def json_arrays_to_tuples(cls, value: Any) -> Any:
        """Convert JSON arrays to immutable tuples before strict validation."""

        if isinstance(value, list):
            return tuple(value)
        return value
