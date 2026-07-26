import { useMemo, useState } from "react";

import { FacilityMap } from "./components/FacilityMap";
import { NodeDetails } from "./components/NodeDetails";
import { RoutePanel } from "./components/RoutePanel";
import { StatusHeader } from "./components/StatusHeader";
import { SystemOverview } from "./components/SystemOverview";
import { Timeline } from "./components/Timeline";
import { WarningsAndSimulator } from "./components/WarningsAndSimulator";
import { useDashboardData } from "./hooks/useDashboardData";
import { floors, selectedRoute } from "./selectors";

export default function App() {
  const { facility, snapshot, connection, error, updateCount, reset } =
    useDashboardData();
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [origin, setOrigin] = useState<string | null>(null);
  const [activeFloor, setActiveFloor] = useState<number | null>(null);
  const route = useMemo(
    () => (snapshot ? selectedRoute(snapshot, origin) : null),
    [snapshot, origin],
  );

  if (!facility || !snapshot)
    return (
      <main className="loading">
        <div className="radar" />
        <h1>Loading facility command view</h1>
        <p>{error ?? "Connecting to authoritative backend state…"}</p>
      </main>
    );
  const resolvedFloor = activeFloor ?? floors(facility)[0] ?? 0;
  const resolvedOrigin = origin ?? snapshot.routes[0]?.origin ?? null;
  const selectedNode =
    facility.nodes.find((node) => node.id === selectedNodeId) ??
    facility.nodes[0];
  const selectedState = snapshot.node_states.find(
    (node) => node.node_id === selectedNode.id,
  );

  return (
    <div className="app-shell">
      <StatusHeader snapshot={snapshot} connection={connection} />
      {connection !== "connected" && (
        <div className="disconnect-banner" role="alert">
          Backend disconnected. Retained data may be stale; reconnecting
          automatically.
        </div>
      )}
      {error && (
        <div className="error-banner" role="alert">
          {error}
        </div>
      )}
      <main>
        <SystemOverview snapshot={snapshot} />
        <div className="primary-grid">
          <FacilityMap
            facility={facility}
            snapshot={snapshot}
            route={route}
            activeFloor={resolvedFloor}
            selectedNodeId={selectedNode.id}
            onSelectNode={setSelectedNodeId}
            onFloorChange={setActiveFloor}
          />
          <NodeDetails node={selectedNode} state={selectedState} />
        </div>
        <div className="lower-grid">
          <RoutePanel
            routes={snapshot.routes}
            route={route}
            origin={resolvedOrigin}
            onOriginChange={setOrigin}
          />
          <Timeline
            events={snapshot.route_change_history}
            onSelectNode={setSelectedNodeId}
          />
        </div>
        <WarningsAndSimulator
          snapshot={snapshot}
          connection={connection}
          updateCount={updateCount}
          onReset={reset}
        />
      </main>
      <footer>
        Engineering prototype · Simulated route guidance · Not a certified
        life-safety system
      </footer>
    </div>
  );
}
