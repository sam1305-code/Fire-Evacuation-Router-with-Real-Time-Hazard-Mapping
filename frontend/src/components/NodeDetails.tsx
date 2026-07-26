import { humanize } from "../selectors";
import type { FacilityNode, NodeState } from "../types";

const value = (number: number | null | undefined, unit = "") =>
  number == null ? "Unavailable" : `${number.toFixed(2)}${unit}`;

export function NodeDetails({
  node,
  state,
}: {
  node: FacilityNode;
  state: NodeState | undefined;
}) {
  const telemetry = state?.telemetry_state.current_accepted_telemetry;
  const hazard = state?.latest_hazard;
  return (
    <aside className="panel detail-panel" aria-labelledby="node-title">
      <span className="eyebrow">SELECTED NODE</span>
      <h2 id="node-title">{node.name}</h2>
      <p className="muted">
        {node.id} · {humanize(node.node_type)} · floor{" "}
        {node.coordinates.floor ?? "—"}
      </p>
      <div
        className={`hazard-banner hazard--${(hazard?.hazard_level ?? "UNKNOWN").toLowerCase()}`}
      >
        <strong>{humanize(hazard?.hazard_level ?? "UNKNOWN")}</strong>
        <span>
          {hazard
            ? `${Math.round(hazard.effective_hazard * 100)}% effective hazard`
            : "No telemetry — uncertain"}
        </span>
      </div>
      <dl className="data-grid">
        <div>
          <dt>Occupancy</dt>
          <dd>
            {state?.occupancy ?? node.initial_occupancy} /{" "}
            {node.maximum_occupancy}
          </dd>
        </div>
        <div>
          <dt>Position</dt>
          <dd>
            {node.coordinates.x}, {node.coordinates.y} m
          </dd>
        </div>
        <div>
          <dt>Temperature</dt>
          <dd>{value(telemetry?.temperature_c, " °C")}</dd>
        </div>
        <div>
          <dt>Smoke</dt>
          <dd>{value(telemetry?.smoke_ppm, " ppm")}</dd>
        </div>
        <div>
          <dt>Flame</dt>
          <dd>{value(telemetry?.flame_intensity)}</dd>
        </div>
        <div>
          <dt>Confidence</dt>
          <dd>
            {hazard
              ? `${Math.round(hazard.confidence.overall * 100)}%`
              : "Unavailable"}
          </dd>
        </div>
        <div>
          <dt>Freshness</dt>
          <dd>{humanize(hazard?.freshness_state ?? "UNKNOWN")}</dd>
        </div>
        <div>
          <dt>Physical hazard</dt>
          <dd>{value(hazard?.physical_hazard)}</dd>
        </div>
        <div>
          <dt>Sensor</dt>
          <dd>{humanize(telemetry?.sensor_health ?? "UNKNOWN")}</dd>
        </div>
        <div>
          <dt>Communication</dt>
          <dd>{humanize(telemetry?.communication_health ?? "UNKNOWN")}</dd>
        </div>
        <div>
          <dt>Sequence</dt>
          <dd>{telemetry?.sequence_number ?? "—"}</dd>
        </div>
        <div>
          <dt>Uptime</dt>
          <dd>{telemetry ? `${telemetry.device_uptime_ms} ms` : "—"}</dd>
        </div>
      </dl>
      <p className="timestamp">
        Observed:{" "}
        {telemetry
          ? new Date(telemetry.observed_at).toLocaleString()
          : "No accepted reading"}
      </p>
      <div>
        <h3>Degraded reasons</h3>
        {state?.degraded_reasons.length ? (
          <ul>
            {state.degraded_reasons.map((reason) => (
              <li key={reason}>{humanize(reason)}</li>
            ))}
          </ul>
        ) : (
          <p className="muted">None reported.</p>
        )}
      </div>
    </aside>
  );
}
