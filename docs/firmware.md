# ESP32 prototype firmware

## Scope and architecture

Milestone 8 provides an Arduino/PlatformIO sensor-node prototype. Hardware adapters
produce a `SensorSnapshot`; portable logic validates calibration, normalizes the
prototype smoke signal, aggregates health, creates one typed `TelemetryPacket`, and
serializes deterministic compact JSON. `WifiHttpTransport` is the only backend
adapter and uses the public telemetry endpoint. The non-blocking top-level scheduler
coordinates sensor reads, Wi-Fi/NTP maintenance, telemetry intervals, and indicators.

```mermaid
flowchart LR
  S["Mock or real sensors"] --> V["Snapshot validation and health"]
  V --> T["Typed telemetry packet"]
  T --> H["Wi-Fi HTTP transport"]
  H --> A["POST /api/telemetry"]
  V --> I["LED and optional buzzer"]
```

Portable telemetry, calibration, mock-scenario, health, retry, and indicator policy
code is exercised with PlatformIO's native environment. ESP32-specific Wi-Fi, NTP,
GPIO, DHT22, ADC, and HTTP calls remain behind narrow boundaries.

## Board, wiring, and pins

The default target is `esp32dev`. Change `board` in `firmware/platformio.ini` for
another board and verify its flash layout, voltage levels, ADC behavior, built-in
LED polarity, and pin restrictions.

```text
ESP32 3.3 V / appropriate module supply ---- sensor VCC (per module datasheet)
ESP32 GND ---------------------------------- all sensor grounds
GPIO 4  ----------------------------------- DHT22 data (with required pull-up)
GPIO 34 ----------------------------------- MQ-2 module analogue output
GPIO 27 ----------------------------------- flame module digital output
GPIO 2  ----------------------------------- status LED
GPIO 26 ----------------------------------- optional buzzer driver input
```

Never feed an ADC pin above the ESP32's permitted voltage. Many MQ modules are
powered at 5 V and may need output scaling. Review the exact module, board, and
sensor datasheets before connection.

## Configuration and setup

Mock mode builds without secrets or physical sensors:

```bash
python -m pip install platformio
platformio run --project-dir firmware
platformio test --project-dir firmware -e native
```

For real mode, copy `firmware/include/config.example.h` to the Git-ignored
`firmware/include/config.local.h`. Configure node ID, Wi-Fi, backend host/port,
HTTP/HTTPS selection, endpoint, feature flags, pins, intervals, timeout, retries,
occupancy, offsets, calibration, indicator pins, and debug logging. Set
`FIRMWARE_MOCK_MODE 0`. Compilation fails with a clear message if real mode is
selected without a local configuration marker. Passwords are never logged.

Upload and serial monitoring commands are:

```bash
platformio run --project-dir firmware -t upload
platformio device monitor --project-dir firmware
```

They require a connected, correctly selected device and are not part of simulated
validation.

## Sensors and calibration

Temperature uses a DHT22 adapter and a configurable Celsius offset. Smoke uses the
ADC, a clean-air baseline, an upper prototype ADC value, and a configured maximum:

`normalized = clamp((raw - baseline) / (maximum - baseline), 0, 1)`

`smoke_ppm = normalized * maximum_prototype_ppm`

This `smoke_ppm` is only an approximate field for software demonstrations. It is
not laboratory ppm. MQ sensors need warm-up, environmental compensation, and
device-specific calibration. Invalid or zero-width calibration is rejected. Flame
is a configurable active-low or active-high digital input mapped to 0 or 1.
Unavailable fields are JSON `null`; NaN and infinity are rejected. Temperature is
clamped to `[-40, 125]` for this adapter, normalized smoke to its configured range,
and flame to `[0, 1]`.

Enabled sensors can be disabled independently. Occupancy is a configurable static
prototype value until a real occupancy adapter is supplied.

## Mock mode

`FIRMWARE_MOCK_PROFILE` selects deterministic behavior based only on monotonic
uptime: `0` safe, `1` rising smoke, `2` rising temperature, `3` flame appearance,
`4` failure, or `5` recovery. Reboots restart the profile and sequence counter.

## Telemetry, time, and sequence policy

Packets exactly contain `node_id`, `sequence_number`, `device_uptime_ms`,
`observed_at`, optional `temperature_c`, `smoke_ppm`, `flame_intensity`,
`occupancy`, `sensor_health`, and `communication_health`. A documented example is:

```json
{"node_id":"room-a","sequence_number":10,"device_uptime_ms":1234,"observed_at":"2026-07-26T12:00:00Z","temperature_c":22.500,"smoke_ppm":15.000,"flame_intensity":0.000,"occupancy":3,"sensor_health":"HEALTHY","communication_health":"ONLINE"}
```

Sequence numbers increment once when a new packet is constructed. Backend rejection
does not roll them back. Retries resend the same payload and sequence. Sequence state
is volatile and restarts at zero after reset; deployments need a boot/session policy
coordinated with backend state.

After Wi-Fi connects, the transport requests UTC from NTP. It never waits forever;
maintenance retries periodically. No packet is generated until a plausible UTC time
exists because the backend requires a timezone-aware timestamp. While unsynchronized,
communication health is degraded and a diagnostic is logged. The timestamp uses
whole-second UTC with `Z`; this firmware has no battery-backed RTC, so a restart
requires synchronization again. It cannot independently guarantee server clock
agreement, and backend future-time validation remains authoritative.

## Health policy

- `HEALTHY`: every enabled hazard sensor returns valid, calibrated, warmed-up data.
- `DEGRADED`: some useful enabled data remains, but a reading, warm-up, or calibration
  condition is incomplete.
- `FAILED`: no enabled physical hazard sensor supplies useful data, including the
  configuration where none are enabled.

The snapshot carries validity and diagnostic reason fields. Real sensor availability
is evaluated each read. `SensorHealthMonitor` records consecutive completely failed
reads and the monotonic time of the last useful snapshot; mock profiles provide
deterministic failure and recovery.

Communication maps accepted HTTP responses to `ONLINE`, validation rejection or
server failure to `DEGRADED`, connection loss to `OFFLINE`, and any unsynchronized
clock to `DEGRADED`.

## HTTP and diagnostics

The transport posts compact JSON to the configured endpoint with a bounded timeout.
Successful 2xx responses must contain the backend acceptance marker. HTTP 4xx is a
permanent packet rejection and is not retried. Connection errors and 5xx responses
are retried only up to `FIRMWARE_HTTP_RETRY_COUNT`; the next scheduled packet then
continues with a new sequence. Wi-Fi reconnect and NTP retry intervals are bounded.

Debug logs are single-line JSON objects for startup (excluding secrets), skipped
unsynchronized sends, retry attempts, sequence, HTTP result, and communication
health. Disable them at compile time with `FIRMWARE_DEBUG_LOGS 0`.

The main loop contains no `delay()` and indicator patterns are calculated from
`millis()`. HTTP calls can block only up to the configured per-request timeout; keep
the timeout and retry count low enough for the selected telemetry cadence.

## Local indicators

The LED uses a slow heartbeat for normal state, a distinct degraded blink, repeated
short communication-failure pulses, and a rapid critical-reading pattern. The
buzzer is disabled by default and sounds only during the local critical pattern
when explicitly enabled. It does not provide directional guidance. The authoritative
prototype route remains on the backend/dashboard.

## Backend integration and troubleshooting

Use a facility node ID present in the active facility, keep occupancy within that
node's configured maximum, and configure a backend address reachable from the ESP32
network. A desktop `127.0.0.1` address refers to the ESP32 itself, so real mode must
use the development machine's LAN address. Check Serial diagnostics for Wi-Fi,
clock, validation, and timeout failures. A 422 response is not transient; inspect
the backend detail rather than increasing retries. HTTPS requires a deliberate TLS
trust configuration before deployment and is not claimed validated here.

## Firmware size audit

The 2026-07-26 `esp32dev` release build initially occupied 1,145,417 of 1,310,720
application bytes (87.4%). Linker-symbol inspection showed that the telemetry
serializer's C++ formatted streams pulled in otherwise unused locale, wide-character,
iostream, and formatting routines. Replacing only that serializer formatting with
bounded `snprintf` calls preserved its byte-for-byte tested JSON output and reduced
the build to 934,253 bytes (71.3%), a reduction of 211,164 bytes. RAM also decreased
from 51,900 to 47,508 bytes.

The resulting ELF sections and largest remaining contributor groups are:

| Contributor | Measured evidence | Why retained |
|---|---:|---|
| Flash executable code | `.flash.text`: 668,983 bytes | ESP32 Arduino runtime, Wi-Fi, TCP/IP, HTTP, TLS, sensor adapters, and application logic. |
| Flash constants | `.flash.rodata`: 152,008 bytes | Protocol tables, radio/runtime constants, diagnostics, and application constants. |
| IRAM executable code | `.iram0.text`: 86,183 bytes | Timing-sensitive ESP32, Wi-Fi, interrupt, and runtime routines. |
| Wi-Fi and lwIP | Large linked symbols include TCP receive/input, WPA/EAPOL, station beacon parsing, and station state management | Required for the default public HTTP telemetry path. |
| TLS and cryptography | Large linked symbols include mbedTLS handshakes, X.509 parsing, SHA-1/SHA-256/SHA-512, and cipher-suite tables | Retained because HTTP/HTTPS selection is configurable; removing it would remove requested behavior. |
| C/C++ formatted output | Remaining `printf`/`dtoa` routines are among the largest individual symbols | Required by Arduino diagnostics and bounded deterministic float formatting; further replacement would broaden risk for limited benefit. |

The `.elf` file is much larger than device flash usage because it contains debug and
linker metadata. PlatformIO's reported application usage and generated `.bin` are
the relevant deployment measurements. No additional libraries were removed because
Wi-Fi, HTTP, configurable HTTPS, DHT22 support, and diagnostics are intentional
Milestone 8 behavior.

## Repository path audit

Tracked and unignored source, configuration, documentation, tests, reports, links,
and screenshot string metadata are checked for user-specific macOS, Linux, and file
URI home-directory prefixes. The Milestone 8 final audit found none. Local virtual
environments, PlatformIO caches, firmware build maps,
and frontend build outputs are ignored generated artifacts; toolchains may record
machine-local paths inside those disposable files, and they are not committed.

## Safety limitations

The DHT22, MQ-2, and flame modules are low-cost demonstration components. This
prototype is not a certified smoke detector, fire alarm, evacuation controller, or
life-safety system. No real fire-detection accuracy, physical fire test, ESP32 upload,
sensor wiring, Wi-Fi radio, NTP, LED, or buzzer validation is claimed. Professional
engineering, certified equipment, independent validation, and regulatory approval
are required before any real-world safety use.
