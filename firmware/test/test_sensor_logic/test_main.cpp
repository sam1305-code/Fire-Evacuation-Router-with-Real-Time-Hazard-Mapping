#include <unity.h>

#include "sensor_interfaces.h"

namespace {
void testCalibrationValidationPreventsInvalidDivision() {
  TEST_ASSERT_TRUE(isValidCalibration({300.0F, 3000.0F, 1000.0F}));
  TEST_ASSERT_FALSE(isValidCalibration({300.0F, 300.0F, 1000.0F}));
  TEST_ASSERT_FALSE(normalizeSmoke(500, {300.0F, 300.0F, 1000.0F}).has_value());
}

void testSmokeNormalizationIsBounded() {
  const SmokeCalibration calibration{300.0F, 1300.0F, 1000.0F};
  TEST_ASSERT_FLOAT_WITHIN(0.001F, 0.0F, *normalizeSmoke(0, calibration));
  TEST_ASSERT_FLOAT_WITHIN(0.001F, 500.0F, *normalizeSmoke(800, calibration));
  TEST_ASSERT_FLOAT_WITHIN(0.001F, 1000.0F,
                           *normalizeSmoke(4095, calibration));
}

void testMockScenarioIsDeterministicAndProgresses() {
  MockSensors first(MockProfile::RisingSmoke, 4);
  MockSensors second(MockProfile::RisingSmoke, 4);
  const auto firstAtFive = first.read(5000);
  const auto secondAtFive = second.read(5000);
  TEST_ASSERT_FLOAT_WITHIN(0.001F, *firstAtFive.smokePpm,
                           *secondAtFive.smokePpm);
  TEST_ASSERT_GREATER_THAN(*first.read(0).smokePpm, *firstAtFive.smokePpm);
  TEST_ASSERT_EQUAL_UINT32(4, firstAtFive.occupancy);
}

void testMockFailureAndRecovery() {
  MockSensors failure(MockProfile::SensorFailure);
  TEST_ASSERT_EQUAL(SensorHealth::Healthy,
                    classifySensorHealth(failure.read(9000)));
  TEST_ASSERT_EQUAL(SensorHealth::Failed,
                    classifySensorHealth(failure.read(10000)));
  MockSensors recovery(MockProfile::Recovery);
  TEST_ASSERT_EQUAL(SensorHealth::Failed,
                    classifySensorHealth(recovery.read(15000)));
  TEST_ASSERT_EQUAL(SensorHealth::Healthy,
                    classifySensorHealth(recovery.read(20000)));
}
}  // namespace

int main(int, char**) {
  UNITY_BEGIN();
  RUN_TEST(testCalibrationValidationPreventsInvalidDivision);
  RUN_TEST(testSmokeNormalizationIsBounded);
  RUN_TEST(testMockScenarioIsDeterministicAndProgresses);
  RUN_TEST(testMockFailureAndRecovery);
  return UNITY_END();
}
