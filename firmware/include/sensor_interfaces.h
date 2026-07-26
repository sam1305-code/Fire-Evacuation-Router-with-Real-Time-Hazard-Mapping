#pragma once

#include <cstdint>
#include <optional>
#include <string>

#include "telemetry_types.h"

struct SensorSnapshot {
  std::optional<float> temperatureC;
  std::optional<float> smokePpm;
  std::optional<float> flameIntensity;
  uint32_t occupancy = 0;
  bool temperatureEnabled = true;
  bool smokeEnabled = true;
  bool flameEnabled = true;
  bool temperatureValid = false;
  bool smokeValid = false;
  bool flameValid = false;
  bool warmingUp = false;
  bool calibrated = true;
  std::string diagnosticReason;
};

class SensorSource {
 public:
  virtual ~SensorSource() = default;
  virtual void begin() = 0;
  virtual SensorSnapshot read(uint64_t uptimeMs) = 0;
};

enum class MockProfile {
  Safe = 0,
  RisingSmoke = 1,
  RisingTemperature = 2,
  FlameAppearance = 3,
  SensorFailure = 4,
  Recovery = 5,
};

class MockSensors final : public SensorSource {
 public:
  explicit MockSensors(MockProfile profile, uint32_t occupancy = 0)
      : profile_(profile), occupancy_(occupancy) {}
  void begin() override;
  SensorSnapshot read(uint64_t uptimeMs) override;
  void setProfile(MockProfile profile) { profile_ = profile; }

 private:
  MockProfile profile_;
  uint32_t occupancy_;
};

struct SmokeCalibration {
  float baselineAdc;
  float maximumAdc;
  float maximumPrototypePpm;
};

bool isValidCalibration(const SmokeCalibration& calibration);
std::optional<float> normalizeSmoke(uint16_t rawAdc,
                                    const SmokeCalibration& calibration);
SensorHealth classifySensorHealth(const SensorSnapshot& snapshot);

class SensorHealthMonitor {
 public:
  SensorHealth update(const SensorSnapshot& snapshot, uint64_t uptimeMs);
  uint32_t consecutiveReadFailures() const { return consecutiveReadFailures_; }
  std::optional<uint64_t> lastSuccessfulReadingMs() const {
    return lastSuccessfulReadingMs_;
  }

 private:
  uint32_t consecutiveReadFailures_ = 0;
  std::optional<uint64_t> lastSuccessfulReadingMs_;
};

#ifdef ARDUINO
SensorSource& realSensors();
#endif
