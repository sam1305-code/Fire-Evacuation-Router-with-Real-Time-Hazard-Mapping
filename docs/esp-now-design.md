# Future ESP-NOW gateway design

ESP-NOW is deliberately not included in Milestone 8 because HTTP over Wi-Fi is the
required, testable default path. A future gateway could receive a versioned,
fixed-size packet containing node ID, sequence, device uptime, sensor-presence
flags, bounded readings, occupancy, and health enums. It would validate the
protocol version, size, finite values, node identity, and checksum before
translating the packet into the existing HTTP telemetry contract.

The gateway should acknowledge only validated packets. Nodes should retry with a
bounded attempt count and retain their original sequence number for retransmission;
the gateway and backend should treat an already accepted sequence deterministically.
Gateway restarts require explicit duplicate-cache and clock policies.

ESP-NOW and infrastructure Wi-Fi must share a compatible radio channel on ESP32.
Channel changes, peer limits, encryption keys, interference, delivery callbacks,
queue bounds, and gateway single-point-of-failure behavior all require measurement
on the selected hardware. No incomplete ESP-NOW source is included, and this design
does not claim radio reliability or hardware validation.

