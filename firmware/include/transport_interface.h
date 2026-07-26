#pragma once

#include <cstdint>
#include <string>

#include "telemetry_types.h"

enum class TransportOutcome {
  Accepted,
  ValidationRejected,
  TemporaryFailure,
  ConnectionFailure,
};

struct TransportResult {
  TransportOutcome outcome;
  int statusCode;
  std::string diagnostic;
};

class TelemetryTransport {
 public:
  virtual ~TelemetryTransport() = default;
  virtual void maintain(uint64_t uptimeMs) = 0;
  virtual bool isClockSynchronized() const = 0;
  virtual std::string utcTimestamp() const = 0;
  virtual TransportResult send(const std::string& payload) = 0;
};

bool shouldRetry(TransportOutcome outcome, uint8_t attempt,
                 uint8_t retryLimit);
CommunicationHealth communicationHealthFor(TransportOutcome outcome,
                                            bool clockSynchronized);

enum class IndicatorState { Normal, Degraded, CommunicationFailure, Critical };
IndicatorState selectIndicatorState(SensorHealth sensorHealth,
                                    CommunicationHealth communicationHealth,
                                    bool criticalReading);

#ifdef ARDUINO
TelemetryTransport& wifiTransport();
void beginWifiTransport();
void beginStatusIndicator();
void updateStatusIndicator(IndicatorState state, uint64_t uptimeMs);
#endif
