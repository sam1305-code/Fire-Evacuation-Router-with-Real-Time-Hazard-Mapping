#include <cmath>
#include <stdexcept>
#include <string>

#include <unity.h>

#include "config.h"
#include "telemetry_types.h"

namespace {
TelemetryPacket packet() {
  return {"room-a", 10, 1234, "2026-01-02T03:04:05Z", 22.5F, 15.0F,
          0.0F, 3, SensorHealth::Healthy, CommunicationHealth::Online};
}

void testTelemetryJsonMatchesBackendContract() {
  TEST_ASSERT_EQUAL_STRING(
      "{\"node_id\":\"room-a\",\"sequence_number\":10,"
      "\"device_uptime_ms\":1234,"
      "\"observed_at\":\"2026-01-02T03:04:05Z\","
      "\"temperature_c\":22.500,\"smoke_ppm\":15.000,"
      "\"flame_intensity\":0.000,\"occupancy\":3,"
      "\"sensor_health\":\"HEALTHY\","
      "\"communication_health\":\"ONLINE\"}",
      serializeTelemetry(packet()).c_str());
}

void testMissingReadingsSerializeAsNull() {
  auto value = packet();
  value.smokePpm.reset();
  TEST_ASSERT_NOT_EQUAL(std::string::npos,
                        serializeTelemetry(value).find("\"smoke_ppm\":null"));
}

void testNonFiniteReadingsAreRejected() {
  auto value = packet();
  value.temperatureC = NAN;
  bool threw = false;
  try {
    serializeTelemetry(value);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  TEST_ASSERT_TRUE(threw);
  value.temperatureC = INFINITY;
  threw = false;
  try {
    serializeTelemetry(value);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  TEST_ASSERT_TRUE(threw);
}

void testClampingAndInvalidBounds() {
  TEST_ASSERT_FLOAT_WITHIN(0.001F, 0.0F, clampReading(-2.0F, 0.0F, 1.0F));
  TEST_ASSERT_FLOAT_WITHIN(0.001F, 1.0F, clampReading(2.0F, 0.0F, 1.0F));
  bool threw = false;
  try {
    clampReading(1.0F, 2.0F, 1.0F);
  } catch (const std::invalid_argument&) {
    threw = true;
  }
  TEST_ASSERT_TRUE(threw);
}

void testSequenceIncrementsAndDoesNotRollBack() {
  SequenceGenerator generator(7);
  TEST_ASSERT_EQUAL_UINT64(7, generator.next());
  TEST_ASSERT_EQUAL_UINT64(8, generator.next());
  TEST_ASSERT_EQUAL_UINT64(9, generator.next());
}

void testCheckedInConfigurationContainsNoCredentials() {
  TEST_ASSERT_EQUAL_STRING("", FIRMWARE_WIFI_SSID);
  TEST_ASSERT_EQUAL_STRING("", FIRMWARE_WIFI_PASSWORD);
  TEST_ASSERT_EQUAL_STRING("127.0.0.1", FIRMWARE_BACKEND_HOST);
}
}  // namespace

int main(int, char**) {
  UNITY_BEGIN();
  RUN_TEST(testTelemetryJsonMatchesBackendContract);
  RUN_TEST(testMissingReadingsSerializeAsNull);
  RUN_TEST(testNonFiniteReadingsAreRejected);
  RUN_TEST(testClampingAndInvalidBounds);
  RUN_TEST(testSequenceIncrementsAndDoesNotRollBack);
  RUN_TEST(testCheckedInConfigurationContainsNoCredentials);
  return UNITY_END();
}
