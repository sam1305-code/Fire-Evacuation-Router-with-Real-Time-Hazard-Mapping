# Security review

This is an engineering prototype, not an internet-ready or certified life-safety
service. The safest deployment is an isolated demonstration network with no
untrusted clients.

## Implemented protections

- Strict Pydantic telemetry models reject extra, malformed, non-finite, and
  timezone-naive input before state mutation.
- Facility/node, occupancy, sensor-range, and accepted-sequence validation preserve
  last-known-good state on rejection.
- Declared HTTP bodies above `EVAC_MAXIMUM_REQUEST_BODY_BYTES` are rejected with
  `413`; malformed `Content-Length` receives `400`.
- `EVAC_ENABLE_RESET_ENDPOINT=false` disables the destructive development reset with
  `403`.
- WebSocket queues hold only the newest snapshot per client, preventing unbounded
  per-client memory growth.
- Simulator and firmware transport retries and timeouts are bounded; firmware does
  not retry permanent 4xx rejection indefinitely.
- Docker services run as non-root users and the backend uses exactly one worker.
- Local environment files, firmware credentials, private configuration, build
  outputs, coverage, and caches are ignored. Serial startup logs exclude passwords.
- The application does not enable permissive CORS; the container dashboard uses a
  same-origin reverse proxy.

## Remaining prototype risks

- Telemetry, state, reset, and WebSocket interfaces have no authentication or
  authorization. Node IDs and readings can be spoofed.
- Sequence numbers limit accidental reordering but are not cryptographic anti-replay
  protection and reset after firmware restart.
- WebSocket origin is not enforced. Network-layer access control is required.
- The body ceiling relies on a valid `Content-Length`; a reverse proxy must bound
  chunked bodies and connection/request rates.
- There is no application rate limiting, connection quota, audit store, persistent
  state, multi-process coordination, or tamper-resistant logging.
- HTTP is unencrypted by default. Firmware HTTPS trust configuration is not
  physically validated.
- Firmware credentials are compile-time local values without a secure-element or
  managed provisioning design.
- Backend state is process-local; restarts lose it and multiple workers diverge.

## Production recommendations

Terminate TLS at a hardened ingress, require mutually authenticated devices or
short-lived signed credentials, authorize node IDs, sign packets with boot/session
identity and nonce protection, enforce origin and rate limits, cap all request and
WebSocket connection sizes, move state to a transactional durable store, centralize
redacted audit logs, rotate secrets through managed provisioning, and commission an
independent threat model and fire-safety review. Keep reset disabled outside an
isolated demo.

