#include "sensor_interfaces.h"
#include "transport_interface.h"

SensorHealth classifySensorHealth(const SensorSnapshot& snapshot) {
  const int enabled = static_cast<int>(snapshot.temperatureEnabled) +
                      static_cast<int>(snapshot.smokeEnabled) +
                      static_cast<int>(snapshot.flameEnabled);
  const int valid =
      static_cast<int>(snapshot.temperatureEnabled && snapshot.temperatureValid) +
      static_cast<int>(snapshot.smokeEnabled && snapshot.smokeValid) +
      static_cast<int>(snapshot.flameEnabled && snapshot.flameValid);
  if (enabled == 0 || valid == 0) {
    return SensorHealth::Failed;
  }
  if (valid < enabled || snapshot.warmingUp || !snapshot.calibrated) {
    return SensorHealth::Degraded;
  }
  return SensorHealth::Healthy;
}

SensorHealth SensorHealthMonitor::update(const SensorSnapshot& snapshot,
                                         uint64_t uptimeMs) {
  const SensorHealth health = classifySensorHealth(snapshot);
  if (health == SensorHealth::Failed) {
    ++consecutiveReadFailures_;
  } else {
    consecutiveReadFailures_ = 0;
    lastSuccessfulReadingMs_ = uptimeMs;
  }
  return health;
}

bool shouldRetry(TransportOutcome outcome, uint8_t attempt,
                 uint8_t retryLimit) {
  const bool temporary = outcome == TransportOutcome::TemporaryFailure ||
                         outcome == TransportOutcome::ConnectionFailure;
  return temporary && attempt < retryLimit;
}

CommunicationHealth communicationHealthFor(TransportOutcome outcome,
                                            bool clockSynchronized) {
  if (!clockSynchronized) {
    return CommunicationHealth::Degraded;
  }
  switch (outcome) {
    case TransportOutcome::Accepted: return CommunicationHealth::Online;
    case TransportOutcome::ValidationRejected:
    case TransportOutcome::TemporaryFailure:
      return CommunicationHealth::Degraded;
    case TransportOutcome::ConnectionFailure:
      return CommunicationHealth::Offline;
  }
  return CommunicationHealth::Offline;
}
