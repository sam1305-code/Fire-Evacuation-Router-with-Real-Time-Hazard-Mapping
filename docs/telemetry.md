# Telemetry contract

## Payload fields

| Field | Type | Unit/rule |
|---|---|---|
| `node_id` | string | Must reference an active facility node |
| `sequence_number` | integer | Non-negative; future state accepts only strictly increasing values |
| `device_uptime_ms` | integer | Non-negative milliseconds reported by the device |
| `observed_at` | ISO-8601 timestamp | Must include a timezone offset |
| `temperature_c` | number or `null` | Degrees Celsius; finite and inside configured valid range |
| `smoke_ppm` | number or `null` | Parts per million; finite, non-negative, and inside configured valid range |
| `flame_intensity` | number or `null` | Configured intensity scale, default `0.0`–`1.0` |
| `occupancy` | integer | Non-negative and no greater than the node maximum |
| `sensor_health` | enum | `HEALTHY`, `DEGRADED`, or `FAILED` |
| `communication_health` | enum | `ONLINE`, `DEGRADED`, or `OFFLINE` |

Unknown fields and unsafe coercions are rejected. `NaN`, positive infinity, and negative infinity are invalid. At least one sensor field is not structurally required, because complete sensor loss must be representable; an all-missing reading is conservatively classified `UNKNOWN` rather than `SAFE`.

## Timestamp handling

`observed_at` is device-reported and is never the only freshness source. Evaluation also receives a server receipt time. Core freshness uses the older age implied by those two sources. Small configurable future clock skew is tolerated; larger future timestamps are rejected.

The isolated hazard API uses server receipt and evaluation time at request handling.
The real-time ingestion API retains accepted server receipt time and last-known-good
state in the process-local state manager described in `realtime-state.md`.

## Sequence and last-known-good behavior

The isolated API does not persist sequences. The reusable state component follows these rules for future integration:

- **Received telemetry** is a packet presented to the validation pipeline. Receipt alone does not change accepted state. This component does not store `last_seen_sequence`; transport-level diagnostics may add it later without using it for ordering.
- **Accepted telemetry** has passed structural, facility/node, sensor-value, and sequence validation and has a valid hazard result. Only acceptance updates `current_accepted_telemetry`, `last_accepted_sequence_number`, and `last_accepted_server_receipt_time`.
- **Last-known-good telemetry** is the most recent accepted telemetry retained with its receipt time and valid hazard result for bounded fail-safe reuse.
- the first valid non-negative sequence is accepted;
- each later accepted sequence must be strictly greater than `last_accepted_sequence_number`;
- a duplicate of an already accepted sequence is rejected deterministically;
- a sequence older than the last accepted sequence is rejected;
- invalid telemetry does not change current accepted telemetry, accepted sequence, receipt time, last-known-good telemetry, or last valid hazard result;
- because a rejected sequence is not accepted, a corrected retransmission using that same sequence number remains eligible for acceptance;
- last-known-good data may be reused only within `last_known_good_grace_period_ms`;
- after the grace period, the node must be treated as unknown/degraded.

Structurally malformed packets never become `TelemetryPayload` domain objects. Structurally valid packets that later fail facility or sensor validation are explicitly rejected with the same no-mutation policy.

## Example request

```json
{
  "node_id": "room-a",
  "sequence_number": 42,
  "device_uptime_ms": 125000,
  "observed_at": "2026-07-26T12:00:00+05:30",
  "temperature_c": 70.0,
  "smoke_ppm": 300.0,
  "flame_intensity": 0.1,
  "occupancy": 10,
  "sensor_health": "HEALTHY",
  "communication_health": "ONLINE"
}
```

Send it to:

```text
POST /api/hazard/evaluate
Content-Type: application/json
```

## Example response shape

```json
{
  "node_id": "room-a",
  "normalized_values": {
    "temperature": 0.5384615385,
    "smoke": 0.2372881356,
    "flame": 0.1
  },
  "components": {
    "temperature": 0.1047331640,
    "smoke": 0.0300301039,
    "flame": 0.0018928720,
    "base_physical_risk": 0.1366561399,
    "combined_signal": 0.0684485007,
    "reinforcement": 0.0102672751
  },
  "physical_hazard": 0.1469234150,
  "confidence": {
    "overall": 1.0,
    "factors": {
      "sensor_health": 1.0,
      "communication_health": 1.0,
      "freshness": 1.0,
      "field_completeness": 1.0,
      "field_validity": 1.0
    },
    "explanation": "Confidence is the product of sensor health, communication health, freshness, field completeness, and field validity factors."
  },
  "uncertainty_penalty": 0.0,
  "effective_hazard": 0.1469234150,
  "hazard_level": "SAFE",
  "freshness_state": "FRESH",
  "reading_age_ms": 0.0,
  "degraded_reasons": [],
  "explanation": [
    "Sensor values are normalized to [0, 1] using configurable baselines."
  ]
}
```

Actual `reading_age_ms` depends on request timing. The response explanation array contains the complete scoring, confidence, uncertainty, and freshness descriptions.

## Validation errors

Malformed request bodies receive FastAPI's structured HTTP 422 field details. Facility-aware and configured-range failures also return HTTP 422 with:

```json
{
  "detail": {
    "code": "unknown_node",
    "message": "Telemetry node_id 'unknown' is not in the active facility."
  }
}
```

The calculation endpoint is stateless: it does not mutate facility configuration, persist readings, broadcast WebSockets, or recalculate routes.
