#pragma once

#include <cstdint>
#include <optional>
#include <string>

enum class SensorHealth { Healthy, Degraded, Failed };
enum class CommunicationHealth { Online, Degraded, Offline };

struct TelemetryPacket {
  std::string nodeId;
  uint64_t sequenceNumber;
  uint64_t deviceUptimeMs;
  std::string observedAt;
  std::optional<float> temperatureC;
  std::optional<float> smokePpm;
  std::optional<float> flameIntensity;
  uint32_t occupancy;
  SensorHealth sensorHealth;
  CommunicationHealth communicationHealth;
};

bool isFiniteReading(const std::optional<float>& value);
float clampReading(float value, float minimum, float maximum);
std::string serializeTelemetry(const TelemetryPacket& packet);
const char* toString(SensorHealth health);
const char* toString(CommunicationHealth health);

class SequenceGenerator {
 public:
  explicit SequenceGenerator(uint64_t initial = 0) : next_(initial) {}
  uint64_t next() { return next_++; }
  void reset(uint64_t initial = 0) { next_ = initial; }

 private:
  uint64_t next_;
};

