import type { Facility, SystemSnapshot } from "../types";

export const facility: Facility = {
  id: "test-facility",
  name: "Test Facility",
  version: "1",
  exits: ["exit-a"],
  nodes: [
    {
      id: "room-a",
      name: "Room Alpha",
      node_type: "ROOM",
      coordinates: { x: 0, y: 0, floor: 1 },
      initial_occupancy: 5,
      maximum_occupancy: 10,
    },
    {
      id: "hall-a",
      name: "Main Hall",
      node_type: "CORRIDOR",
      coordinates: { x: 5, y: 0, floor: 1 },
      initial_occupancy: 0,
      maximum_occupancy: 12,
    },
    {
      id: "exit-a",
      name: "North Exit",
      node_type: "EXIT",
      coordinates: { x: 10, y: 0, floor: 1 },
      initial_occupancy: 0,
      maximum_occupancy: 20,
    },
    {
      id: "stair-b",
      name: "Upper Stair",
      node_type: "STAIRWELL",
      coordinates: { x: 5, y: 5, floor: 2 },
      initial_occupancy: 0,
      maximum_occupancy: 8,
    },
  ],
  edges: [
    {
      id: "e1",
      source: "room-a",
      target: "hall-a",
      distance_m: 5,
      capacity: 10,
      bidirectional: true,
      explicitly_closed: false,
    },
    {
      id: "e2",
      source: "hall-a",
      target: "exit-a",
      distance_m: 5,
      capacity: 10,
      bidirectional: false,
      explicitly_closed: false,
    },
  ],
};

const telemetry = {
  node_id: "room-a",
  sequence_number: 2,
  device_uptime_ms: 2000,
  observed_at: "2026-07-26T10:00:00Z",
  temperature_c: 42,
  smoke_ppm: 180,
  flame_intensity: 0,
  occupancy: 5,
  sensor_health: "DEGRADED" as const,
  communication_health: "ONLINE" as const,
};
const hazard = {
  node_id: "room-a",
  physical_hazard: 0.35,
  effective_hazard: 0.5,
  hazard_level: "UNKNOWN" as const,
  freshness_state: "STALE" as const,
  reading_age_ms: 6000,
  confidence: { overall: 0.55, explanation: "Reduced confidence" },
  degraded_reasons: ["stale_data"],
  explanation: ["Reading is stale"],
};
const emptyTelemetryState = {
  current_accepted_telemetry: null,
  last_known_good_telemetry: null,
  last_accepted_sequence_number: null,
  last_accepted_server_receipt_time: null,
  last_known_good_receipt_time: null,
  last_valid_hazard_result: null,
};

export function makeSnapshot(
  overrides: Partial<SystemSnapshot> = {},
): SystemSnapshot {
  return {
    snapshot_version: 1,
    route_version: 1,
    generated_at: "2026-07-26T10:00:01Z",
    system_mode: "DEGRADED",
    facility_id: facility.id,
    facility_version: "1",
    node_states: [
      {
        node_id: "room-a",
        telemetry_state: {
          ...emptyTelemetryState,
          current_accepted_telemetry: telemetry,
          last_known_good_telemetry: telemetry,
          last_accepted_sequence_number: 2,
          last_valid_hazard_result: hazard,
        },
        latest_hazard: hazard,
        occupancy: 5,
        degraded_reasons: ["stale_data"],
      },
      ...facility.nodes.slice(1).map((node) => ({
        node_id: node.id,
        telemetry_state: emptyTelemetryState,
        latest_hazard: null,
        occupancy: node.initial_occupancy,
        degraded_reasons: ["telemetry_unavailable"],
      })),
    ],
    edge_states: [
      { edge_id: "e1", explicitly_closed: false, hazard_blocked: true },
      { edge_id: "e2", explicitly_closed: false, hazard_blocked: false },
    ],
    routes: [
      {
        origin: "room-a",
        selected_exit: "exit-a",
        path: ["room-a", "hall-a", "exit-a"],
        traversed_edge_ids: ["e1", "e2"],
        edge_costs: [
          {
            edge_id: "e1",
            source: "room-a",
            target: "hall-a",
            distance_m: 5,
            distance_cost: 5,
            hazard_cost: 3,
            congestion_cost: 1,
            uncertainty_cost: 2,
            total_cost: 11,
            blocked: false,
            blocked_reasons: [],
          },
        ],
        total_cost: 16,
        total_distance: 10,
        status: "DEGRADED_ROUTE",
        routing_latency_ms: 0.2,
        explanation: ["Selected with uncertain data."],
      },
    ],
    route_change_history: [
      {
        timestamp: "2026-07-26T10:00:01Z",
        route_version: 1,
        origin: "room-a",
        previous_exit: null,
        new_exit: "exit-a",
        previous_path: [],
        new_path: ["room-a", "hall-a", "exit-a"],
        previous_status: null,
        new_status: "DEGRADED_ROUTE",
        reason_codes: ["PATH_CHANGED"],
        explanation: "Route changed.",
        triggering_node_id: "room-a",
        triggering_telemetry_sequence: 2,
      },
    ],
    active_warnings: ["room-a: stale telemetry"],
    ...overrides,
  };
}
