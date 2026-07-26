import { humanize } from "../selectors";
import type { RouteResult } from "../types";

export function RoutePanel({
  routes,
  route,
  origin,
  onOriginChange,
}: {
  routes: RouteResult[];
  route: RouteResult | null;
  origin: string | null;
  onOriginChange: (origin: string) => void;
}) {
  return (
    <section
      className={`panel route-panel route-panel--${route?.status.toLowerCase() ?? "none"}`}
      aria-labelledby="route-title"
    >
      <div className="panel-heading">
        <div>
          <span className="eyebrow">PROTOTYPE RECOMMENDATION</span>
          <h2 id="route-title">Current route</h2>
        </div>
        <label>
          Origin{" "}
          <select
            aria-label="Route origin"
            value={origin ?? ""}
            onChange={(event) => onOriginChange(event.target.value)}
          >
            {routes.map((item) => (
              <option key={item.origin} value={item.origin}>
                {item.origin}
              </option>
            ))}
          </select>
        </label>
      </div>
      {route ? (
        <>
          <div className="route-status">
            <strong>{humanize(route.status)}</strong>
            <span>
              {route.selected_exit
                ? `Exit: ${route.selected_exit}`
                : "No selected exit"}
            </span>
          </div>
          {route.status === "NO_SAFE_ROUTE" && (
            <div className="no-safe" role="alert">
              NO SAFE ROUTE AVAILABLE
            </div>
          )}
          {route.status === "FALLBACK_ANALYSIS" && (
            <div className="fallback-warning">
              Diagnostic fallback only — not a safe route.
            </div>
          )}
          <ol className="route-path">
            {route.path.map((node) => (
              <li key={node}>{node}</li>
            ))}
          </ol>
          <div className="metric-row compact">
            <Metric label="Cost" value={route.total_cost.toFixed(2)} />
            <Metric
              label="Distance"
              value={`${route.total_distance.toFixed(1)} m`}
            />
            <Metric
              label="Latency"
              value={`${route.routing_latency_ms.toFixed(2)} ms`}
            />
          </div>
          <p className="muted">{route.explanation.join(" ")}</p>
        </>
      ) : (
        <p>No stored route is available.</p>
      )}
    </section>
  );
}
function Metric({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <strong>{value}</strong>
      <span>{label}</span>
    </div>
  );
}
