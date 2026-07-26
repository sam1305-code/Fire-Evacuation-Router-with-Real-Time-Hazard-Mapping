export type NodeType =
  "ROOM" | "CORRIDOR" | "JUNCTION" | "EXIT" | "STAIRWELL" | "ASSEMBLY_POINT";
export type HazardLevel =
  "SAFE" | "CAUTION" | "DANGEROUS" | "CRITICAL" | "UNKNOWN";
export type FreshnessState = "FRESH" | "STALE" | "EXPIRED";
export type RouteStatus =
  "SAFE_ROUTE" | "DEGRADED_ROUTE" | "NO_SAFE_ROUTE" | "FALLBACK_ANALYSIS";
export type SystemMode = "NORMAL" | "DEGRADED" | "EMERGENCY" | "NO_SAFE_ROUTE";
export type ConnectionState = "connecting" | "connected" | "disconnected";

export interface Coordinates {
  x: number;
  y: number;
  floor: number | null;
}
export interface FacilityNode {
  id: string;
  name: string;
  node_type: NodeType;
  coordinates: Coordinates;
  initial_occupancy: number;
  maximum_occupancy: number;
}
export interface FacilityEdge {
  id: string;
  source: string;
  target: string;
  distance_m: number;
  capacity: number;
  bidirectional: boolean;
  explicitly_closed: boolean;
}
export interface Facility {
  id: string;
  name: string;
  version: string | null;
  nodes: FacilityNode[];
  edges: FacilityEdge[];
  exits: string[];
}

export interface Telemetry {
  node_id: string;
  sequence_number: number;
  device_uptime_ms: number;
  observed_at: string;
  temperature_c: number | null;
  smoke_ppm: number | null;
  flame_intensity: number | null;
  occupancy: number;
  sensor_health: "HEALTHY" | "DEGRADED" | "FAILED";
  communication_health: "ONLINE" | "DEGRADED" | "OFFLINE";
}
export interface HazardEvaluation {
  node_id: string;
  physical_hazard: number;
  effective_hazard: number;
  hazard_level: HazardLevel;
  freshness_state: FreshnessState;
  reading_age_ms: number;
  confidence: { overall: number; explanation: string };
  degraded_reasons: string[];
  explanation: string[];
}
export interface TelemetryState {
  current_accepted_telemetry: Telemetry | null;
  last_known_good_telemetry: Telemetry | null;
  last_accepted_sequence_number: number | null;
  last_accepted_server_receipt_time: string | null;
  last_known_good_receipt_time: string | null;
  last_valid_hazard_result: HazardEvaluation | null;
}
export interface NodeState {
  node_id: string;
  telemetry_state: TelemetryState;
  latest_hazard: HazardEvaluation | null;
  occupancy: number;
  degraded_reasons: string[];
}
export interface EdgeState {
  edge_id: string;
  explicitly_closed: boolean;
  hazard_blocked: boolean;
}
export interface EdgeCost {
  edge_id: string;
  source: string;
  target: string;
  distance_m: number;
  distance_cost: number;
  hazard_cost: number;
  congestion_cost: number;
  uncertainty_cost: number;
  total_cost: number;
  blocked: boolean;
  blocked_reasons: string[];
}
export interface RouteResult {
  origin: string;
  selected_exit: string | null;
  path: string[];
  traversed_edge_ids: string[];
  edge_costs: EdgeCost[];
  total_cost: number;
  total_distance: number;
  status: RouteStatus;
  routing_latency_ms: number;
  explanation: string[];
}
export interface RouteChangeEvent {
  timestamp: string;
  route_version: number;
  origin: string;
  previous_exit: string | null;
  new_exit: string | null;
  previous_path: string[];
  new_path: string[];
  previous_status: string | null;
  new_status: string;
  reason_codes: string[];
  explanation: string;
  triggering_node_id: string | null;
  triggering_telemetry_sequence: number | null;
}
export interface SystemSnapshot {
  snapshot_version: number;
  route_version: number;
  generated_at: string;
  system_mode: SystemMode;
  facility_id: string;
  facility_version: string | null;
  node_states: NodeState[];
  edge_states: EdgeState[];
  routes: RouteResult[];
  route_change_history: RouteChangeEvent[];
  active_warnings: string[];
}
export interface HealthResponse {
  status: string;
  application: string;
  version: string;
  mode: string;
}
