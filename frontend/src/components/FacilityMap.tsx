import { useMemo, useState } from "react";

import { floors, humanize, nodeStateMap } from "../selectors";
import type {
  Facility,
  FacilityEdge,
  RouteResult,
  SystemSnapshot,
} from "../types";

interface Props {
  facility: Facility;
  snapshot: SystemSnapshot;
  route: RouteResult | null;
  activeFloor: number;
  selectedNodeId: string | null;
  onSelectNode: (id: string) => void;
  onFloorChange: (floor: number) => void;
}

export function FacilityMap({
  facility,
  snapshot,
  route,
  activeFloor,
  selectedNodeId,
  onSelectNode,
  onFloorChange,
}: Props) {
  const [selectedEdge, setSelectedEdge] = useState<string | null>(null);
  const states = useMemo(() => nodeStateMap(snapshot), [snapshot]);
  const visibleNodes = facility.nodes.filter(
    (node) => (node.coordinates.floor ?? 0) === activeFloor,
  );
  const visibleIds = new Set(visibleNodes.map((node) => node.id));
  const visibleEdges = facility.edges.filter(
    (edge) => visibleIds.has(edge.source) && visibleIds.has(edge.target),
  );
  const coordinates = visibleNodes.flatMap((node) => [
    node.coordinates.x,
    node.coordinates.y,
  ]);
  const minX =
    Math.min(...coordinates.filter((_, index) => index % 2 === 0), 0) - 4;
  const maxX =
    Math.max(...coordinates.filter((_, index) => index % 2 === 0), 1) + 4;
  const minY =
    Math.min(...coordinates.filter((_, index) => index % 2 === 1), 0) - 4;
  const maxY =
    Math.max(...coordinates.filter((_, index) => index % 2 === 1), 1) + 4;
  const point = (id: string) =>
    facility.nodes.find((node) => node.id === id)?.coordinates;
  const routeEdges = new Set(route?.traversed_edge_ids ?? []);
  const edgeStates = new Map(
    snapshot.edge_states.map((edge) => [edge.edge_id, edge]),
  );
  const edgeCosts = new Map(
    route?.edge_costs.map((edge) => [edge.edge_id, edge]) ?? [],
  );
  const edge = facility.edges.find(
    (candidate) => candidate.id === selectedEdge,
  );
  const floorOptions = floors(facility);
  const routeCrossesFloors = route?.path.some(
    (id) => (point(id)?.floor ?? 0) !== activeFloor,
  );

  const edgeClass = (candidate: FacilityEdge) => {
    const state = edgeStates.get(candidate.id);
    if (state?.explicitly_closed) return "map-edge map-edge--closed";
    if (state?.hazard_blocked) return "map-edge map-edge--blocked";
    if (routeEdges.has(candidate.id))
      return `map-edge map-edge--route map-edge--${route?.status.toLowerCase()}`;
    return "map-edge";
  };

  return (
    <section className="panel map-panel" aria-labelledby="map-title">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">FACILITY TOPOLOGY</span>
          <h2 id="map-title">Live evacuation map</h2>
        </div>
        <label>
          Floor{" "}
          <select
            aria-label="Active floor"
            value={activeFloor}
            onChange={(event) => onFloorChange(Number(event.target.value))}
          >
            {floorOptions.map((floor) => (
              <option key={floor} value={floor}>
                {floor || "Unspecified"}
              </option>
            ))}
          </select>
        </label>
      </div>
      {routeCrossesFloors && (
        <p className="map-note">
          ↕ Selected route continues across another floor via a stair node.
        </p>
      )}
      <svg
        className="facility-map"
        viewBox={`${minX} ${minY} ${maxX - minX} ${maxY - minY}`}
        role="img"
        aria-label={`Facility map, floor ${activeFloor}`}
      >
        <defs>
          <marker
            id="arrow"
            viewBox="0 0 10 10"
            refX="8"
            refY="5"
            markerWidth="4"
            markerHeight="4"
            orient="auto-start-reverse"
          >
            <path d="M 0 0 L 10 5 L 0 10 z" />
          </marker>
        </defs>
        {visibleEdges.map((candidate) => {
          const source = point(candidate.source)!;
          const target = point(candidate.target)!;
          return (
            <line
              key={candidate.id}
              data-edge-id={candidate.id}
              className={edgeClass(candidate)}
              x1={source.x}
              y1={source.y}
              x2={target.x}
              y2={target.y}
              markerEnd={!candidate.bidirectional ? "url(#arrow)" : undefined}
              onClick={() => setSelectedEdge(candidate.id)}
              aria-label={`Corridor ${candidate.id}`}
            />
          );
        })}
        {visibleNodes.map((node, index) => {
          const state = states.get(node.id);
          const hazard = state?.latest_hazard;
          const level = hazard?.hazard_level ?? "UNKNOWN";
          const stale = hazard?.freshness_state !== "FRESH";
          return (
            <g
              key={node.id}
              data-node-id={node.id}
              className={`map-node hazard--${level.toLowerCase()} ${stale ? "map-node--stale" : ""} ${selectedNodeId === node.id ? "map-node--selected" : ""}`}
              role="button"
              tabIndex={0}
              aria-label={`${node.name}, ${humanize(level)} hazard`}
              onClick={() => onSelectNode(node.id)}
              onKeyDown={(event) => {
                if (event.key === "Enter" || event.key === " ")
                  onSelectNode(node.id);
              }}
            >
              <circle
                cx={node.coordinates.x}
                cy={node.coordinates.y}
                r={node.node_type === "EXIT" ? 1.55 : 1.25}
              />
              <text
                className="node-symbol"
                x={node.coordinates.x}
                y={node.coordinates.y + 0.35}
              >
                {node.node_type === "EXIT"
                  ? "E"
                  : node.node_type === "STAIRWELL"
                    ? "S"
                    : level === "UNKNOWN"
                      ? "?"
                      : "•"}
              </text>
              <text
                className="node-label"
                x={node.coordinates.x}
                y={node.coordinates.y + (index % 2 === 0 ? -2 : 2.9)}
                textLength={Math.min(3.4, Math.max(2, node.name.length * 0.3))}
                lengthAdjust="spacingAndGlyphs"
              >
                {node.name}
              </text>
            </g>
          );
        })}
      </svg>
      <div className="legend" aria-label="Map legend">
        {["SAFE", "CAUTION", "DANGEROUS", "CRITICAL", "UNKNOWN"].map(
          (level) => (
            <span key={level}>
              <i className={`legend-dot hazard--${level.toLowerCase()}`} />
              {humanize(level)}
            </span>
          ),
        )}
        <span>╌ Degraded / stale</span>
        <span>× Blocked</span>
      </div>
      {edge && (
        <div className="edge-detail">
          <b>{edge.id}</b> · {edge.distance_m} m · capacity {edge.capacity} ·{" "}
          {edge.bidirectional ? "two-way" : "one-way"}
          <br />
          {edgeCosts.has(edge.id) ? (
            <>
              Total {edgeCosts.get(edge.id)!.total_cost.toFixed(2)} · distance{" "}
              {edgeCosts.get(edge.id)!.distance_cost.toFixed(2)} · hazard{" "}
              {edgeCosts.get(edge.id)!.hazard_cost.toFixed(2)} · congestion{" "}
              {edgeCosts.get(edge.id)!.congestion_cost.toFixed(2)} · uncertainty{" "}
              {edgeCosts.get(edge.id)!.uncertainty_cost.toFixed(2)}
            </>
          ) : (
            "Detailed costs unavailable outside the selected route."
          )}
        </div>
      )}
    </section>
  );
}
