"""Lock-protected authoritative runtime state and atomic transition pipeline."""

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.core.snapshot import routes_materially_differ, select_system_mode
from evacuation_router.core.telemetry_state import accept_telemetry
from evacuation_router.models.facility import NodeType
from evacuation_router.models.hazard import (
    HazardConfig,
    HazardEvaluation,
    NodeTelemetryState,
)
from evacuation_router.models.routing import (
    PreviousRoute,
    RouteResult,
    RouteStatus,
    RoutingConfig,
)
from evacuation_router.models.state import (
    EdgeStateSnapshot,
    NodeStateSnapshot,
    RouteChangeEvent,
    RouteChangeReason,
    SystemSnapshot,
    TelemetryIngestionResponse,
)
from evacuation_router.models.telemetry import TelemetryPayload
from evacuation_router.services.hazard_evaluator import evaluate_node_telemetry
from evacuation_router.services.routing_service import route_safest_exit


class StateMutationError(ValueError):
    """A stable rejected-state error suitable for API translation."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


class RealtimeStateManager:
    """Own all mutable runtime state behind one asyncio lock."""

    def __init__(
        self,
        *,
        graph: FacilityGraph,
        hazard_config: HazardConfig,
        routing_config: RoutingConfig,
        auto_track_occupied_nodes: bool = True,
        default_route_origins: tuple[str, ...] = (),
        maximum_route_history_entries: int = 100,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self.graph = graph
        self.hazard_config = hazard_config
        self.routing_config = routing_config
        self._auto_track = auto_track_occupied_nodes
        self._default_origins = default_route_origins
        self._history_limit = maximum_route_history_entries
        self._clock = clock or (lambda: datetime.now(UTC))
        self._lock = asyncio.Lock()
        self._initialize()

    def _initialize(self) -> None:
        """Restore deterministic initial facility conditions."""

        self._nodes = {
            node.id: NodeTelemetryState() for node in self.graph.facility.nodes
        }
        self._hazards: dict[str, HazardEvaluation] = {}
        self._occupancy = {
            node.id: node.initial_occupancy for node in self.graph.facility.nodes
        }
        occupied = {
            node.id
            for node in self.graph.facility.nodes
            if self._auto_track
            and node.initial_occupancy > 0
            and node.node_type is not NodeType.EXIT
        }
        self._tracked_origins = occupied | set(self._default_origins)
        self._edge_blocks = {edge.id: False for edge in self.graph.facility.edges}
        self._routes: dict[str, RouteResult] = {}
        self._history: list[RouteChangeEvent] = []
        self._snapshot_version = 0
        self._route_version = 0
        self._last_updated_at = self._clock()
        self._recompute_routes(None, None, record_history=False)
        self._snapshot_version = 1
        if self._routes:
            self._route_version = 1

    async def snapshot(self) -> SystemSnapshot:
        """Return a completed immutable snapshot under the read lock."""

        async with self._lock:
            return self._build_snapshot()

    async def ingest(self, telemetry: TelemetryPayload) -> TelemetryIngestionResponse:
        """Validate and atomically accept one telemetry payload."""

        now = self._clock()
        async with self._lock:
            state = self._nodes.get(telemetry.node_id)
            if state is None:
                raise StateMutationError(
                    "unknown_node",
                    f"Node '{telemetry.node_id}' is not in the facility.",
                )
            accepted = state.last_accepted_sequence_number
            if accepted is not None and telemetry.sequence_number == accepted:
                raise StateMutationError(
                    "duplicate_sequence", "Sequence was already accepted."
                )
            if accepted is not None and telemetry.sequence_number < accepted:
                raise StateMutationError(
                    "older_sequence", "Sequence is older than accepted state."
                )
            try:
                hazard = evaluate_node_telemetry(
                    telemetry,
                    facility_graph=self.graph,
                    config=self.hazard_config,
                    server_received_at=now,
                    evaluated_at=now,
                )
            except ValueError as error:
                code = getattr(error, "code", "invalid_telemetry")
                raise StateMutationError(code, str(error)) from error
            self._nodes[telemetry.node_id] = accept_telemetry(
                state, telemetry, server_received_at=now, hazard_result=hazard
            )
            self._hazards[telemetry.node_id] = hazard
            self._occupancy[telemetry.node_id] = telemetry.occupancy
            if (
                self._auto_track
                and telemetry.occupancy > 0
                and self.graph.node(telemetry.node_id).node_type is not NodeType.EXIT
            ):
                self._tracked_origins.add(telemetry.node_id)
            changes = self._recompute_routes(
                telemetry.node_id, telemetry.sequence_number, record_history=True
            )
            self._snapshot_version += 1
            self._last_updated_at = now
            snapshot = self._build_snapshot()
            return TelemetryIngestionResponse(
                accepted=True,
                node_id=telemetry.node_id,
                accepted_sequence=telemetry.sequence_number,
                hazard_evaluation=hazard,
                snapshot_version=snapshot.snapshot_version,
                route_version=snapshot.route_version,
                affected_route_origins=tuple(sorted(self._tracked_origins)),
                route_changes=changes,
                warnings=snapshot.active_warnings,
            )

    async def refresh_freshness(self) -> SystemSnapshot | None:
        """Reevaluate accepted readings and return only a meaningfully new snapshot."""

        now = self._clock()
        async with self._lock:
            changed = False
            for node_id, state in self._nodes.items():
                telemetry = state.current_accepted_telemetry
                old = self._hazards.get(node_id)
                if telemetry is None or old is None:
                    continue
                current = evaluate_node_telemetry(
                    telemetry,
                    facility_graph=self.graph,
                    config=self.hazard_config,
                    server_received_at=state.last_accepted_server_receipt_time or now,
                    evaluated_at=now,
                )
                if (current.freshness_state, current.hazard_level) != (
                    old.freshness_state,
                    old.hazard_level,
                ):
                    self._hazards[node_id] = current
                    self._nodes[node_id] = state.model_copy(
                        update={"last_valid_hazard_result": current}
                    )
                    changed = True
            if not changed:
                return None
            self._recompute_routes(None, None, record_history=True)
            self._snapshot_version += 1
            self._last_updated_at = now
            return self._build_snapshot()

    async def route(self, origin: str) -> RouteResult:
        """Return a stored route or reject an invalid/untracked origin."""

        async with self._lock:
            try:
                self.graph.node(origin)
            except KeyError as error:
                raise StateMutationError(
                    "unknown_origin", f"Unknown origin '{origin}'."
                ) from error
            route = self._routes.get(origin)
            if route is None:
                raise StateMutationError(
                    "route_not_computed", "No stored route for origin."
                )
            return route

    async def reset(self) -> SystemSnapshot:
        """Reset runtime state without reloading or mutating configuration."""

        async with self._lock:
            self._initialize()
            return self._build_snapshot()

    def _recompute_routes(
        self,
        trigger_node: str | None,
        trigger_sequence: int | None,
        *,
        record_history: bool,
    ) -> tuple[RouteChangeEvent, ...]:
        """Recompute all tracked origins consistently for the current mutation."""

        old_routes = self._routes.copy()
        old_blocks = self._edge_blocks.copy()
        new_routes: dict[str, RouteResult] = {}
        blocks = old_blocks
        for origin in sorted(self._tracked_origins):
            previous = old_routes.get(origin)
            response = route_safest_exit(
                graph=self.graph,
                origin=origin,
                hazards=self._hazards,
                config=self.routing_config,
                occupancy_overrides=self._occupancy,
                previous_edge_block_states=blocks,
                previous_route=(
                    PreviousRoute(
                        selected_exit=previous.selected_exit,
                        path=previous.path,
                        traversed_edge_ids=previous.traversed_edge_ids,
                        total_cost=previous.total_cost,
                    )
                    if previous is not None and previous.selected_exit is not None
                    else None
                ),
            )
            new_routes[origin] = response.result
            blocks = response.edge_hazard_block_states
        material = [
            origin
            for origin, route in new_routes.items()
            if routes_materially_differ(old_routes.get(origin), route)
        ]
        self._routes = new_routes
        self._edge_blocks = blocks
        if material and record_history:
            self._route_version += 1
        events: list[RouteChangeEvent] = []
        if record_history:
            for origin in material:
                event = self._route_event(
                    old_routes.get(origin),
                    new_routes[origin],
                    trigger_node,
                    trigger_sequence,
                )
                events.append(event)
                self._history.append(event)
            self._history = self._history[-self._history_limit :]
        return tuple(events)

    def _route_event(
        self,
        previous: RouteResult | None,
        current: RouteResult,
        trigger_node: str | None,
        trigger_sequence: int | None,
    ) -> RouteChangeEvent:
        reasons: list[RouteChangeReason] = []
        if previous is None or previous.path != current.path:
            reasons.append(RouteChangeReason.PATH_CHANGED)
        if previous is None or previous.selected_exit != current.selected_exit:
            reasons.append(RouteChangeReason.EXIT_CHANGED)
        if previous is None or previous.status != current.status:
            reasons.append(RouteChangeReason.STATUS_CHANGED)
        if current.status is RouteStatus.NO_SAFE_ROUTE:
            reasons.append(RouteChangeReason.NO_SAFE_ROUTE)
        elif previous is not None and previous.status is RouteStatus.NO_SAFE_ROUTE:
            reasons.append(RouteChangeReason.ROUTE_RECOVERED)
        return RouteChangeEvent(
            timestamp=self._clock(),
            route_version=self._route_version,
            origin=current.origin,
            previous_exit=previous.selected_exit if previous else None,
            new_exit=current.selected_exit,
            previous_path=previous.path if previous else (),
            new_path=current.path,
            previous_status=previous.status if previous else None,
            new_status=current.status,
            reason_codes=tuple(reasons),
            explanation="Stored route changed after authoritative state recomputation.",
            triggering_node_id=trigger_node,
            triggering_telemetry_sequence=trigger_sequence,
        )

    def _build_snapshot(self) -> SystemSnapshot:
        hazards = tuple(self._hazards.values())
        routes = tuple(self._routes[key] for key in sorted(self._routes))
        warnings = tuple(
            sorted(
                f"{node.id}: telemetry unavailable"
                for node in self.graph.facility.nodes
                if node.id not in self._hazards
            )
        )
        return SystemSnapshot(
            snapshot_version=self._snapshot_version,
            route_version=self._route_version,
            generated_at=self._last_updated_at,
            system_mode=select_system_mode(
                routes, tuple(hazard.hazard_level for hazard in hazards)
            ),
            facility_id=self.graph.facility.id,
            facility_version=self.graph.facility.version,
            node_states=tuple(
                NodeStateSnapshot(
                    node_id=node.id,
                    telemetry_state=self._nodes[node.id],
                    latest_hazard=self._hazards.get(node.id),
                    occupancy=self._occupancy[node.id],
                    degraded_reasons=(
                        self._hazards[node.id].degraded_reasons
                        if node.id in self._hazards
                        else ("telemetry_unavailable",)
                    ),
                )
                for node in self.graph.facility.nodes
            ),
            edge_states=tuple(
                EdgeStateSnapshot(
                    edge_id=edge.id,
                    explicitly_closed=edge.explicitly_closed,
                    hazard_blocked=self._edge_blocks[edge.id],
                )
                for edge in self.graph.facility.edges
            ),
            routes=routes,
            route_change_history=tuple(self._history),
            active_warnings=warnings,
        )
