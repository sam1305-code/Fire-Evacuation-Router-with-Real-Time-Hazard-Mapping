import type { ConnectionState, SystemSnapshot } from "../types";
import { humanize } from "../selectors";

export function StatusHeader({
  snapshot,
  connection,
}: {
  snapshot: SystemSnapshot;
  connection: ConnectionState;
}) {
  return (
    <header className="status-header">
      <div>
        <span className="eyebrow">REAL-TIME HAZARD MAPPING</span>
        <h1>Dynamic Evacuation Router</h1>
      </div>
      <div className="header-stats">
        <span className={`connection connection--${connection}`}>
          ● {humanize(connection)}
        </span>
        <strong className={`mode mode--${snapshot.system_mode.toLowerCase()}`}>
          {humanize(snapshot.system_mode)}
        </strong>
        <span>
          Snapshot <b>{snapshot.snapshot_version}</b>
        </span>
        <span>
          Route <b>{snapshot.route_version}</b>
        </span>
        <span>
          <small>Updated</small>
          <br />
          {new Date(snapshot.generated_at).toLocaleTimeString()}
        </span>
      </div>
    </header>
  );
}
