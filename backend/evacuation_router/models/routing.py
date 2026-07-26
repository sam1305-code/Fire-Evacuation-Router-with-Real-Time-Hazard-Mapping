"""Immutable configuration, request, and result models for routing."""

from enum import StrEnum
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from evacuation_router.models.hazard import FreshnessState, HazardLevel

UnitInterval = Annotated[float, Field(ge=0.0, le=1.0, allow_inf_nan=False)]
NonNegativeFloat = Annotated[float, Field(ge=0.0, allow_inf_nan=False)]
PositiveFloat = Annotated[float, Field(gt=0.0, allow_inf_nan=False)]
NonNegativeInteger = Annotated[int, Field(ge=0)]


class RouteStatus(StrEnum):
    """Safety classification for a calculated route result."""

    SAFE_ROUTE = "SAFE_ROUTE"
    DEGRADED_ROUTE = "DEGRADED_ROUTE"
    NO_SAFE_ROUTE = "NO_SAFE_ROUTE"
    FALLBACK_ANALYSIS = "FALLBACK_ANALYSIS"


class RoutingModel(BaseModel):
    """Shared strict and immutable routing model configuration."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")


class RoutingConfig(RoutingModel):
    """Validated coefficients and policies for custom A* routing."""

    version: str
    distance_weight: NonNegativeFloat
    hazard_weight: NonNegativeFloat
    congestion_weight: NonNegativeFloat
    uncertainty_weight: NonNegativeFloat
    critical_hazard_block_threshold: UnitInterval
    hazard_unblock_threshold: UnitInterval
    unknown_hazard_floor: UnitInterval
    unknown_node_penalty: UnitInterval
    stale_node_penalty: UnitInterval
    expired_node_penalty: UnitInterval
    block_explicitly_closed_edges: bool
    block_unknown_nodes: bool
    block_expired_nodes: bool
    maximum_congestion_ratio: PositiveFloat
    congestion_exponent: PositiveFloat
    hazard_exponent: PositiveFloat
    minimum_route_change_improvement: NonNegativeFloat
    fallback_enabled: bool
    fallback_allow_hazard_blocked: bool
    fallback_allow_explicitly_closed: bool
    heuristic_weight: UnitInterval

    @model_validator(mode="after")
    def validate_consistency(self) -> "RoutingConfig":
        """Validate hysteresis, useful costs, and admissible heuristic settings."""

        errors: list[str] = []
        if self.critical_hazard_block_threshold <= self.hazard_unblock_threshold:
            errors.append("critical block threshold must exceed unblock threshold")
        if (
            self.distance_weight
            + self.hazard_weight
            + self.congestion_weight
            + self.uncertainty_weight
            <= 0.0
        ):
            errors.append("at least one routing cost weight must be positive")
        if self.heuristic_weight > 1.0:
            errors.append("heuristic_weight must not exceed 1.0 in optimal mode")
        if errors:
            raise ValueError("; ".join(errors))
        return self


class EdgeCostBreakdown(RoutingModel):
    """Explainable directional traversal cost for one corridor edge."""

    edge_id: str
    source: str
    target: str
    distance_m: NonNegativeFloat
    edge_hazard: UnitInterval
    congestion_ratio: NonNegativeFloat
    edge_uncertainty: UnitInterval
    distance_cost: NonNegativeFloat
    hazard_cost: NonNegativeFloat
    congestion_cost: NonNegativeFloat
    uncertainty_cost: NonNegativeFloat
    total_cost: NonNegativeFloat
    blocked: bool
    blocked_reasons: tuple[str, ...]


class NodeHazardInput(RoutingModel):
    """Simplified immutable hazard snapshot required by routing."""

    node_id: str
    physical_hazard: UnitInterval
    effective_hazard: UnitInterval
    confidence: UnitInterval
    hazard_level: HazardLevel
    freshness_state: FreshnessState

    @field_validator("hazard_level", mode="before")
    @classmethod
    def parse_hazard_level(cls, value: Any) -> Any:
        """Parse an exact JSON hazard-level string."""

        return HazardLevel(value) if isinstance(value, str) else value

    @field_validator("freshness_state", mode="before")
    @classmethod
    def parse_freshness_state(cls, value: Any) -> Any:
        """Parse an exact JSON freshness-state string."""

        return FreshnessState(value) if isinstance(value, str) else value


class PreviousRoute(RoutingModel):
    """Minimal prior route used for stateless stability selection."""

    selected_exit: str
    path: tuple[str, ...]
    traversed_edge_ids: tuple[str, ...]
    total_cost: NonNegativeFloat

    @field_validator("path", "traversed_edge_ids", mode="before")
    @classmethod
    def json_arrays_to_tuples(cls, value: Any) -> Any:
        """Convert JSON arrays to immutable tuple fields."""

        return tuple(value) if isinstance(value, list) else value


class RoutingRequest(RoutingModel):
    """Stateless routing calculation request."""

    origin: str
    node_hazards: tuple[NodeHazardInput, ...] = ()
    occupancy_overrides: dict[str, NonNegativeInteger] = Field(default_factory=dict)
    edge_closure_overrides: dict[str, bool] = Field(default_factory=dict)
    previous_edge_block_states: dict[str, bool] = Field(default_factory=dict)
    previous_route: PreviousRoute | None = None

    @field_validator("node_hazards", mode="before")
    @classmethod
    def hazards_to_tuple(cls, value: Any) -> Any:
        """Convert a JSON array of hazard results to an immutable tuple."""

        return tuple(value) if isinstance(value, list) else value


class RouteResult(RoutingModel):
    """Complete safest-exit routing result and cost explanation."""

    origin: str
    selected_exit: str | None
    path: tuple[str, ...]
    traversed_edge_ids: tuple[str, ...]
    edge_costs: tuple[EdgeCostBreakdown, ...]
    total_cost: NonNegativeFloat
    total_distance: NonNegativeFloat
    aggregate_hazard_cost: NonNegativeFloat
    aggregate_congestion_cost: NonNegativeFloat
    aggregate_uncertainty_cost: NonNegativeFloat
    blocked_edges_considered: tuple[EdgeCostBreakdown, ...]
    unreachable_exits: tuple[str, ...]
    status: RouteStatus
    routing_latency_ms: NonNegativeFloat
    expanded_node_count: NonNegativeInteger
    explanation: tuple[str, ...]
    configuration_version: str


class RoutingResponse(RoutingModel):
    """Route result plus explicit updated hazard-block state."""

    result: RouteResult
    edge_hazard_block_states: dict[str, bool]


class RoutingBenchmarkResult(RoutingModel):
    """Descriptive routing latency measurements over repeated runs."""

    run_count: Annotated[int, Field(gt=0)]
    median_ms: NonNegativeFloat
    p95_ms: NonNegativeFloat
    maximum_ms: NonNegativeFloat
    node_count: NonNegativeInteger
    edge_count: NonNegativeInteger
    deterministic: bool
