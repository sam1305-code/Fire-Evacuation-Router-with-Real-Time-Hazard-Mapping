"""Immutable public models for authoritative real-time application state."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

from evacuation_router.models.hazard import HazardEvaluation, NodeTelemetryState
from evacuation_router.models.routing import RouteResult

NonNegativeInteger = Annotated[int, Field(ge=0)]


class SystemMode(StrEnum):
    """Precedence-ordered operating modes exposed to clients."""

    NORMAL = "NORMAL"
    DEGRADED = "DEGRADED"
    EMERGENCY = "EMERGENCY"
    NO_SAFE_ROUTE = "NO_SAFE_ROUTE"


class RouteChangeReason(StrEnum):
    """Stable reason codes for material stored-route changes."""

    HAZARD_INCREASED = "HAZARD_INCREASED"
    HAZARD_DECREASED = "HAZARD_DECREASED"
    EDGE_BLOCKED = "EDGE_BLOCKED"
    EDGE_UNBLOCKED = "EDGE_UNBLOCKED"
    CONGESTION_CHANGED = "CONGESTION_CHANGED"
    EXIT_CHANGED = "EXIT_CHANGED"
    ROUTE_RECOVERED = "ROUTE_RECOVERED"
    NO_SAFE_ROUTE = "NO_SAFE_ROUTE"
    DATA_BECAME_STALE = "DATA_BECAME_STALE"
    DATA_RECOVERED = "DATA_RECOVERED"
    UNKNOWN_DATA = "UNKNOWN_DATA"
    PATH_CHANGED = "PATH_CHANGED"
    STATUS_CHANGED = "STATUS_CHANGED"


class RouteChangeEvent(BaseModel):
    """One immutable, safety-relevant route transition."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    timestamp: datetime
    route_version: NonNegativeInteger
    origin: str
    previous_exit: str | None
    new_exit: str | None
    previous_path: tuple[str, ...]
    new_path: tuple[str, ...]
    previous_status: str | None
    new_status: str
    reason_codes: tuple[RouteChangeReason, ...]
    explanation: str
    triggering_node_id: str | None
    triggering_telemetry_sequence: int | None


class NodeStateSnapshot(BaseModel):
    """Public immutable state for one facility node."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    node_id: str
    telemetry_state: NodeTelemetryState
    latest_hazard: HazardEvaluation | None
    occupancy: NonNegativeInteger
    degraded_reasons: tuple[str, ...]


class EdgeStateSnapshot(BaseModel):
    """Public immutable closure and hazard-block state for one edge."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    edge_id: str
    explicitly_closed: bool
    hazard_blocked: bool


class SystemSnapshot(BaseModel):
    """Stable JSON-serializable view of completed authoritative state."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    snapshot_version: NonNegativeInteger
    route_version: NonNegativeInteger
    generated_at: datetime
    system_mode: SystemMode
    facility_id: str
    facility_version: str | None
    node_states: tuple[NodeStateSnapshot, ...]
    edge_states: tuple[EdgeStateSnapshot, ...]
    routes: tuple[RouteResult, ...]
    route_change_history: tuple[RouteChangeEvent, ...]
    active_warnings: tuple[str, ...]


class TelemetryIngestionResponse(BaseModel):
    """Acknowledgement returned after an accepted telemetry mutation."""

    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    accepted: bool
    node_id: str
    accepted_sequence: int
    hazard_evaluation: HazardEvaluation
    snapshot_version: int
    route_version: int
    affected_route_origins: tuple[str, ...]
    route_changes: tuple[RouteChangeEvent, ...]
    warnings: tuple[str, ...]
