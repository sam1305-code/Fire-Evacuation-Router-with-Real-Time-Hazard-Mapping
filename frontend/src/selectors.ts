import type { Facility, NodeState, RouteResult, SystemSnapshot } from "./types";

export const humanize = (value: string | null): string =>
  value
    ? value
        .toLowerCase()
        .replaceAll("_", " ")
        .replace(/\b\w/g, (letter) => letter.toUpperCase())
    : "None";

export function nodeStateMap(snapshot: SystemSnapshot): Map<string, NodeState> {
  return new Map(snapshot.node_states.map((state) => [state.node_id, state]));
}

export function floors(facility: Facility): number[] {
  return [
    ...new Set(facility.nodes.map((node) => node.coordinates.floor ?? 0)),
  ].sort((a, b) => a - b);
}

export function selectedRoute(
  snapshot: SystemSnapshot,
  origin: string | null,
): RouteResult | null {
  return (
    snapshot.routes.find((route) => route.origin === origin) ??
    snapshot.routes[0] ??
    null
  );
}

export function dashboardMetrics(snapshot: SystemSnapshot) {
  const criticalNodes = snapshot.node_states.filter(
    (node) => node.latest_hazard?.hazard_level === "CRITICAL",
  ).length;
  const degradedNodes = snapshot.node_states.filter(
    (node) => node.degraded_reasons.length > 0,
  ).length;
  const blockedEdges = snapshot.edge_states.filter(
    (edge) => edge.hazard_blocked || edge.explicitly_closed,
  ).length;
  const routesWithoutSafePaths = snapshot.routes.filter(
    (route) =>
      route.status === "NO_SAFE_ROUTE" || route.status === "FALLBACK_ANALYSIS",
  ).length;
  return {
    criticalNodes,
    degradedNodes,
    blockedEdges,
    trackedOrigins: snapshot.routes.length,
    routesWithoutSafePaths,
  };
}
