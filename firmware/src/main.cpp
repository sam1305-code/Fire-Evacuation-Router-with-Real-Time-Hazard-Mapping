#include <Arduino.h>

#include "config.h"
#include "sensor_interfaces.h"
#include "telemetry_types.h"
#include "transport_interface.h"

namespace {
SequenceGenerator sequence;
SensorHealthMonitor healthMonitor;
MockSensors mockSensors(static_cast<MockProfile>(FIRMWARE_MOCK_PROFILE),
                        FIRMWARE_OCCUPANCY_DEFAULT);
SensorSource* sensors = nullptr;
TelemetryTransport* transport = nullptr;
SensorSnapshot latestSnapshot;
SensorHealth latestSensorHealth = SensorHealth::Failed;
CommunicationHealth latestCommunicationHealth = CommunicationHealth::Degraded;
uint64_t lastSensorReadMs = 0;
uint64_t lastTelemetryMs = 0;
uint64_t nextTransportAttemptMs = 0;
uint8_t transportAttempt = 0;
std::string pendingPayload;

void logEvent(const char* event, const String& details) {
#if FIRMWARE_DEBUG_LOGS
  Serial.printf("{\"event\":\"%s\",%s}\n", event, details.c_str());
#else
  (void)event;
  (void)details;
#endif
}

bool isCritical(const SensorSnapshot& snapshot) {
  return (snapshot.temperatureC && *snapshot.temperatureC >= 60.0F) ||
         (snapshot.smokePpm && *snapshot.smokePpm >= 500.0F) ||
         (snapshot.flameIntensity && *snapshot.flameIntensity >= 0.5F);
}

void queueTelemetry(uint64_t nowMs) {
  if (!transport->isClockSynchronized()) {
    latestCommunicationHealth = CommunicationHealth::Degraded;
    logEvent("telemetry_skipped", "\"reason\":\"clock_unsynchronized\"");
    return;
  }
  const TelemetryPacket packet{
      FIRMWARE_NODE_ID,
      sequence.next(),
      nowMs,
      transport->utcTimestamp(),
      latestSnapshot.temperatureValid ? latestSnapshot.temperatureC : std::nullopt,
      latestSnapshot.smokeValid ? latestSnapshot.smokePpm : std::nullopt,
      latestSnapshot.flameValid ? latestSnapshot.flameIntensity : std::nullopt,
      latestSnapshot.occupancy,
      latestSensorHealth,
      latestCommunicationHealth,
  };
  pendingPayload = serializeTelemetry(packet);
  transportAttempt = 0;
  nextTransportAttemptMs = nowMs;
  logEvent("telemetry_queued", "\"sequence\":" + String(packet.sequenceNumber));
}

void serviceTransport(uint64_t nowMs) {
  if (pendingPayload.empty() || nowMs < nextTransportAttemptMs) {
    return;
  }
  const TransportResult result = transport->send(pendingPayload);
  latestCommunicationHealth = communicationHealthFor(
      result.outcome, transport->isClockSynchronized());
  logEvent("telemetry_result",
           "\"attempt\":" + String(transportAttempt) +
               ",\"http_status\":" + String(result.statusCode) +
               ",\"communication_health\":\"" +
               toString(latestCommunicationHealth) + "\"");
  if (shouldRetry(result.outcome, transportAttempt,
                  FIRMWARE_HTTP_RETRY_COUNT)) {
    ++transportAttempt;
    const uint32_t backoffMs = 250U * transportAttempt;
    nextTransportAttemptMs = nowMs + backoffMs;
    logEvent("telemetry_retry",
             "\"attempt\":" + String(transportAttempt) +
                 ",\"backoff_ms\":" + String(backoffMs));
    return;
  }
  pendingPayload.clear();
}
}  // namespace

void setup() {
  Serial.begin(115200);
  sensors = FIRMWARE_MOCK_MODE ? static_cast<SensorSource*>(&mockSensors)
                               : &realSensors();
  transport = &wifiTransport();
  sensors->begin();
  beginWifiTransport();
  beginStatusIndicator();
  logEvent("sensor_initialization", "\"status\":\"complete\"");
  logEvent("startup", "\"node_id\":\"" FIRMWARE_NODE_ID
                      "\",\"mock_mode\":" + String(FIRMWARE_MOCK_MODE));
}

void loop() {
  const uint64_t nowMs = millis();
  transport->maintain(nowMs);
  serviceTransport(nowMs);
  if (nowMs - lastSensorReadMs >= FIRMWARE_SENSOR_INTERVAL_MS) {
    latestSnapshot = sensors->read(nowMs);
    latestSensorHealth = healthMonitor.update(latestSnapshot, nowMs);
    lastSensorReadMs = nowMs;
  }
  if (pendingPayload.empty() &&
      nowMs - lastTelemetryMs >= FIRMWARE_TELEMETRY_INTERVAL_MS) {
    queueTelemetry(nowMs);
    lastTelemetryMs = nowMs;
  }
  updateStatusIndicator(selectIndicatorState(
                            latestSensorHealth, latestCommunicationHealth,
                            isCritical(latestSnapshot)),
                        nowMs);
}
