#include <unity.h>

#include "sensor_interfaces.h"
#include "transport_interface.h"

namespace {
SensorSnapshot healthySnapshot() {
  SensorSnapshot snapshot;
  snapshot.temperatureC = 22.0F;
  snapshot.smokePpm = 10.0F;
  snapshot.flameIntensity = 0.0F;
  snapshot.temperatureValid = true;
  snapshot.smokeValid = true;
  snapshot.flameValid = true;
  return snapshot;
}

void testHealthAggregation() {
  auto snapshot = healthySnapshot();
  TEST_ASSERT_EQUAL(SensorHealth::Healthy, classifySensorHealth(snapshot));
  snapshot.smokeValid = false;
  snapshot.smokePpm.reset();
  TEST_ASSERT_EQUAL(SensorHealth::Degraded, classifySensorHealth(snapshot));
  snapshot.temperatureValid = false;
  snapshot.flameValid = false;
  TEST_ASSERT_EQUAL(SensorHealth::Failed, classifySensorHealth(snapshot));
}

void testMissingOrWarmingSensorIsNotHealthy() {
  auto snapshot = healthySnapshot();
  snapshot.warmingUp = true;
  TEST_ASSERT_EQUAL(SensorHealth::Degraded, classifySensorHealth(snapshot));
  snapshot.warmingUp = false;
  snapshot.calibrated = false;
  TEST_ASSERT_EQUAL(SensorHealth::Degraded, classifySensorHealth(snapshot));
  snapshot.temperatureEnabled = false;
  snapshot.smokeEnabled = false;
  snapshot.flameEnabled = false;
  TEST_ASSERT_EQUAL(SensorHealth::Failed, classifySensorHealth(snapshot));
}

void testRetryClassificationIsBounded() {
  TEST_ASSERT_FALSE(shouldRetry(TransportOutcome::ValidationRejected, 0, 2));
  TEST_ASSERT_TRUE(shouldRetry(TransportOutcome::TemporaryFailure, 0, 2));
  TEST_ASSERT_TRUE(shouldRetry(TransportOutcome::TemporaryFailure, 1, 2));
  TEST_ASSERT_FALSE(shouldRetry(TransportOutcome::TemporaryFailure, 2, 2));
  TEST_ASSERT_TRUE(shouldRetry(TransportOutcome::ConnectionFailure, 0, 1));
}

void testCommunicationHealthTransitions() {
  TEST_ASSERT_EQUAL(CommunicationHealth::Online,
                    communicationHealthFor(TransportOutcome::Accepted, true));
  TEST_ASSERT_EQUAL(
      CommunicationHealth::Degraded,
      communicationHealthFor(TransportOutcome::ValidationRejected, true));
  TEST_ASSERT_EQUAL(
      CommunicationHealth::Offline,
      communicationHealthFor(TransportOutcome::ConnectionFailure, true));
  TEST_ASSERT_EQUAL(CommunicationHealth::Degraded,
                    communicationHealthFor(TransportOutcome::Accepted, false));
}

void testIndicatorSelectionPriority() {
  TEST_ASSERT_EQUAL(IndicatorState::Critical,
                    selectIndicatorState(SensorHealth::Healthy,
                                         CommunicationHealth::Online, true));
  TEST_ASSERT_EQUAL(IndicatorState::CommunicationFailure,
                    selectIndicatorState(SensorHealth::Healthy,
                                         CommunicationHealth::Offline, false));
  TEST_ASSERT_EQUAL(IndicatorState::Degraded,
                    selectIndicatorState(SensorHealth::Degraded,
                                         CommunicationHealth::Online, false));
  TEST_ASSERT_EQUAL(IndicatorState::Normal,
                    selectIndicatorState(SensorHealth::Healthy,
                                         CommunicationHealth::Online, false));
}

void testHealthMonitorTracksFailureAndLastSuccess() {
  SensorHealthMonitor monitor;
  auto snapshot = healthySnapshot();
  TEST_ASSERT_EQUAL(SensorHealth::Healthy, monitor.update(snapshot, 1000));
  TEST_ASSERT_EQUAL_UINT32(0, monitor.consecutiveReadFailures());
  TEST_ASSERT_EQUAL_UINT64(1000, *monitor.lastSuccessfulReadingMs());
  snapshot.temperatureValid = false;
  snapshot.smokeValid = false;
  snapshot.flameValid = false;
  TEST_ASSERT_EQUAL(SensorHealth::Failed, monitor.update(snapshot, 2000));
  TEST_ASSERT_EQUAL_UINT32(1, monitor.consecutiveReadFailures());
  TEST_ASSERT_EQUAL_UINT64(1000, *monitor.lastSuccessfulReadingMs());
}
}  // namespace

int main(int, char**) {
  UNITY_BEGIN();
  RUN_TEST(testHealthAggregation);
  RUN_TEST(testMissingOrWarmingSensorIsNotHealthy);
  RUN_TEST(testRetryClassificationIsBounded);
  RUN_TEST(testCommunicationHealthTransitions);
  RUN_TEST(testIndicatorSelectionPriority);
  RUN_TEST(testHealthMonitorTracksFailureAndLastSuccess);
  return UNITY_END();
}
