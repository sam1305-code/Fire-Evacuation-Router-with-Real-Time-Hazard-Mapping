import type { ConnectionState, SystemSnapshot } from "../types";

export function WarningsAndSimulator({
  snapshot,
  connection,
  updateCount,
  onReset,
}: {
  snapshot: SystemSnapshot;
  connection: ConnectionState;
  updateCount: number;
  onReset: () => Promise<void>;
}) {
  return (
    <div className="secondary-grid">
      <section className="panel warnings-panel" aria-live="assertive">
        <span className="eyebrow">ACTIVE WARNINGS</span>
        <h2>{snapshot.active_warnings.length} conditions</h2>
        {snapshot.active_warnings.length ? (
          <ul>
            {snapshot.active_warnings.map((warning) => (
              <li key={warning}>⚠ {warning}</li>
            ))}
          </ul>
        ) : (
          <p className="muted">No active warnings.</p>
        )}
      </section>
      <section className="panel simulator-panel">
        <span className="eyebrow">SIMULATOR ACTIVITY</span>
        <h2>
          {connection === "connected"
            ? "Listening for telemetry"
            : "Retaining last-known snapshot"}
        </h2>
        <p>
          <strong>{updateCount}</strong> live snapshot updates this session.
        </p>
        <pre>
          python -m simulator.cli list
          <br />
          python -m simulator.cli run smouldering
          <br />
          python -m simulator.cli run corridor-fire
          <br />
          python -m simulator.cli reset
        </pre>
        <button onClick={() => void onReset()}>Reset backend state</button>
      </section>
    </div>
  );
}
