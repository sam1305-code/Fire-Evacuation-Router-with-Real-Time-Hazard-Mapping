import { dashboardMetrics, humanize } from "../selectors";
import type { SystemSnapshot } from "../types";

const explanations = {
  NORMAL: "All tracked routes are currently usable.",
  DEGRADED: "Uncertain data or a degraded route needs attention.",
  EMERGENCY: "A critical hazard is active; evacuation routes remain available.",
  NO_SAFE_ROUTE: "No normal safe route exists for at least one tracked origin.",
};

export function SystemOverview({ snapshot }: { snapshot: SystemSnapshot }) {
  const metrics = dashboardMetrics(snapshot);
  return (
    <section
      className={`panel overview mode-surface--${snapshot.system_mode.toLowerCase()}`}
      aria-live="polite"
    >
      <div>
        <span className="eyebrow">SYSTEM MODE</span>
        <h2>{humanize(snapshot.system_mode)}</h2>
        <p>{explanations[snapshot.system_mode]}</p>
      </div>
      <div className="metric-row">
        <Metric label="Critical nodes" value={metrics.criticalNodes} />
        <Metric label="Blocked edges" value={metrics.blockedEdges} />
        <Metric label="Degraded nodes" value={metrics.degradedNodes} />
        <Metric label="Tracked origins" value={metrics.trackedOrigins} />
        <Metric
          label="Without safe path"
          value={metrics.routesWithoutSafePaths}
        />
      </div>
    </section>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <div>
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  );
}
