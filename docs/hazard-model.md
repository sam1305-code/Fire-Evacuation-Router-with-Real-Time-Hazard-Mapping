# Hazard model

## Scope and safety status

Milestone 3 evaluates one node reading at a time. It does not predict fire spread, store telemetry globally, ingest WebSockets, or calculate evacuation routes.

All thresholds, weights, ranges, penalties, and severity boundaries in `configs/hazard_defaults.json` are engineering-demo defaults. They are not certified fire-safety values and have not been physically validated. Real deployment would require appropriate sensors, calibration, fire-safety engineering, independent verification, regulatory review, and certification.

## Telemetry inputs

Each evaluation receives temperature in degrees Celsius, smoke concentration in parts per million, normalized flame intensity, occupancy, health states, counters, and a timezone-aware timestamp. Physical sensor fields may be `null` to represent an unavailable reading. Missing evidence reduces confidence and adds uncertainty; it never implies safety.

Node existence and maximum occupancy come from the active facility configuration. Sensor validity ranges come from the active hazard configuration. Non-finite values are rejected before calculation.

## Normalization

For an available value `v`, baseline `b`, and critical value `c`:

```text
normalized(v, b, c) = clamp((v - b) / (c - b), 0, 1)
```

Temperature uses `baseline_temperature_c` and `critical_temperature_c`. Smoke uses `baseline_smoke_ppm` and `critical_smoke_ppm`. Flame uses `minimum_flame_intensity` and `maximum_flame_intensity`.

Values at or below baseline normalize to zero. Values at or above critical normalize to one. Configuration validation requires each baseline to be strictly below its critical value, preventing division by zero.

## Nonlinear physical hazard

With normalized temperature `T`, smoke `S`, and flame `F`:

```text
temperature_component = temperature_weight × T ^ temperature_exponent
smoke_component       = smoke_weight × S ^ smoke_exponent
flame_component       = flame_weight × F ^ flame_exponent

base_physical_risk = temperature_component
                   + smoke_component
                   + flame_component

combined_signal = (T×S + S×F + T×F) / 3
reinforcement   = combined_signal_reinforcement_weight × combined_signal

physical_hazard = clamp(base_physical_risk + reinforcement, 0, 1)
```

Missing signals contribute zero to physical evidence, but separately reduce confidence and add a missing-value penalty. The primary weights must sum to exactly `1.0` within floating-point tolerance. Nonlinear exponents make increasing sensor values escalate continuously without relying on binary-only decisions.

## Freshness

Freshness uses both device observation time and server receipt time:

```text
age_ms = max(
    evaluated_at - server_received_at,
    evaluated_at - observed_at,
    0
)
```

This conservative maximum means a new device timestamp cannot disguise data held too long by the server, and a newly received but old observation is still stale. Device timestamps beyond `allowed_future_clock_skew_ms` are rejected.

Default policy:

| State | Age | Confidence/penalty behavior |
|---|---:|---|
| `FRESH` | ≤ 5,000 ms | Confidence 1.0; no freshness penalty |
| `STALE` | > 5,000 and ≤ 15,000 ms | Reading retained; stale penalty applied |
| `EXPIRED` | > 15,000 ms | Expired penalty applied; normal classification prohibited |

Evaluation time and receipt time are injected into core calculations so tests are deterministic.

## Confidence

Overall confidence is multiplicative:

```text
confidence = sensor_health_factor
           × communication_health_factor
           × freshness_factor
           × field_completeness_factor
           × field_validity_factor
```

Field completeness is the number of available physical sensor fields divided by three. Field validity is `1.0` for an accepted payload because invalid fields are rejected before scoring. Health and communication factors are selected from configured enum multipliers. Multiplication ensures any zero-trust factor makes overall confidence zero.

## Uncertainty

The model calculates two kinds of conservative penalty evidence:

1. Confidence gap: `unknown_data_weight × (1 - confidence)`.
2. Applicable state penalties for stale/expired data, degraded/failed sensors, degraded/offline communication, and missing values.

To avoid excessively counting one failure through several correlated indicators:

```text
uncertainty_penalty = max(confidence_gap, applicable_state_penalties)
effective_hazard    = clamp(physical_hazard + uncertainty_penalty, 0, 1)
```

A failed sensor or missing value therefore cannot make a dangerous situation appear safer by removing physical evidence.

## Severity and UNKNOWN policy

Trusted effective scores use these default inclusive upper bounds:

| Effective score | Level |
|---:|---|
| ≤ 0.20 | `SAFE` |
| ≤ 0.45 | `CAUTION` |
| ≤ 0.70 | `DANGEROUS` |
| > 0.70 | `CRITICAL` |

The result is `UNKNOWN` regardless of its numeric score when:

- all three physical sensor values are missing;
- freshness is `EXPIRED`; or
- overall confidence is below `unknown_below_confidence` (default `0.20`).

`UNKNOWN` means insufficient trustworthy information. It must not be interpreted as `SAFE` by later routing work. The numeric effective hazard remains conservatively elevated and available for future fail-safe policy.

## Worked example

Using default settings with a fresh, healthy, online reading of 70 °C, 300 ppm smoke, and flame intensity 0.10:

```text
T = 0.53846
S = 0.23729
F = 0.10000

temperature component = 0.10473
smoke component       = 0.03003
flame component       = 0.00189
base physical risk    = 0.13666
combined signal       = 0.06845
reinforcement         = 0.01027
physical hazard       = 0.14692
confidence            = 1.00000
uncertainty penalty   = 0.00000
effective hazard      = 0.14692 → SAFE
```

This classification demonstrates the configured prototype formula only; it is not a real-world safety determination.

## Configurable parameters

`configs/hazard_defaults.json` contains:

- normalization and physical-validity ranges;
- primary weights and reinforcement weight;
- nonlinear exponents;
- stale, expired, clock-skew, and last-known-good timings;
- sensor, communication, and freshness confidence behavior;
- uncertainty and missing-value penalties;
- severity boundaries; and
- the minimum confidence for normal classification.

Set `EVAC_HAZARD_CONFIG_PATH` to load another JSON file. Cross-field validation requires ordered ranges and bounds, positive time thresholds and exponents, unit-interval penalties and multipliers, and primary weights summing to one.

## Limitations

- Inputs are evaluated independently and are not persisted by the API.
- No calibration curves or sensor-specific error distributions are modeled.
- No spatial propagation, prediction, or route cost exists yet.
- Confidence factors are engineering assumptions rather than experimentally derived reliability probabilities.
- Last-known-good transitions exist as an isolated domain component but are not connected to global application state.
