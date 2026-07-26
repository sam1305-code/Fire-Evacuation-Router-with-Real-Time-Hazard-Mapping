import { humanize } from "../selectors";
import type { RouteChangeEvent } from "../types";

export function Timeline({
  events,
  onSelectNode,
}: {
  events: RouteChangeEvent[];
  onSelectNode: (id: string) => void;
}) {
  return (
    <section className="panel timeline-panel">
      <span className="eyebrow">ROUTE CHANGE HISTORY</span>
      <h2>Decision timeline</h2>
      {events.length === 0 ? (
        <p className="muted">No material route changes recorded.</p>
      ) : (
        <ol className="timeline">
          {[...events].reverse().map((event, index) => (
            <li key={`${event.route_version}-${event.origin}-${index}`}>
              <time>{new Date(event.timestamp).toLocaleTimeString()}</time>
              <div>
                <strong>
                  {event.origin}: {humanize(event.previous_status)} →{" "}
                  {humanize(event.new_status)}
                </strong>
                <p>
                  {event.previous_exit ?? "No exit"} →{" "}
                  {event.new_exit ?? "No exit"}
                </p>
                <p>{event.reason_codes.map(humanize).join(" · ")}</p>
                {event.triggering_node_id && (
                  <button
                    className="text-button"
                    onClick={() => onSelectNode(event.triggering_node_id!)}
                  >
                    Trigger: {event.triggering_node_id} · sequence{" "}
                    {event.triggering_telemetry_sequence ?? "—"}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
