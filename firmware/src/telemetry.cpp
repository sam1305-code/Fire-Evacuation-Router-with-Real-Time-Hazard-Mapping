#include "telemetry_types.h"

#include <cmath>
#include <cstdio>
#include <stdexcept>

namespace {
std::string escapeJson(const std::string& value) {
  std::string output;
  output.reserve(value.size());
  for (const char character : value) {
    switch (character) {
      case '\"': output += "\\\""; break;
      case '\\': output += "\\\\"; break;
      case '\b': output += "\\b"; break;
      case '\f': output += "\\f"; break;
      case '\n': output += "\\n"; break;
      case '\r': output += "\\r"; break;
      case '\t': output += "\\t"; break;
      default:
        if (static_cast<unsigned char>(character) < 0x20U) {
          char escaped[7];
          snprintf(escaped, sizeof(escaped), "\\u%04x",
                   static_cast<unsigned char>(character));
          output += escaped;
        } else {
          output += character;
        }
    }
  }
  return output;
}

void appendReading(std::string& output, const std::optional<float>& reading) {
  if (!reading.has_value()) {
    output += "null";
    return;
  }
  if (!std::isfinite(*reading)) {
    throw std::invalid_argument("telemetry readings must be finite");
  }
  char formatted[32];
  const int length = snprintf(formatted, sizeof(formatted), "%.3f", *reading);
  if (length <= 0 || static_cast<size_t>(length) >= sizeof(formatted)) {
    throw std::invalid_argument("telemetry reading cannot be formatted");
  }
  output += formatted;
}
}  // namespace

bool isFiniteReading(const std::optional<float>& value) {
  return !value.has_value() || std::isfinite(*value);
}

float clampReading(float value, float minimum, float maximum) {
  if (!std::isfinite(value) || minimum > maximum) {
    throw std::invalid_argument("invalid reading or clamp bounds");
  }
  return value < minimum ? minimum : (value > maximum ? maximum : value);
}

const char* toString(SensorHealth health) {
  switch (health) {
    case SensorHealth::Healthy: return "HEALTHY";
    case SensorHealth::Degraded: return "DEGRADED";
    case SensorHealth::Failed: return "FAILED";
  }
  return "FAILED";
}

const char* toString(CommunicationHealth health) {
  switch (health) {
    case CommunicationHealth::Online: return "ONLINE";
    case CommunicationHealth::Degraded: return "DEGRADED";
    case CommunicationHealth::Offline: return "OFFLINE";
  }
  return "OFFLINE";
}

std::string serializeTelemetry(const TelemetryPacket& packet) {
  if (packet.nodeId.empty() || packet.observedAt.empty() ||
      !isFiniteReading(packet.temperatureC) ||
      !isFiniteReading(packet.smokePpm) ||
      !isFiniteReading(packet.flameIntensity)) {
    throw std::invalid_argument("invalid telemetry packet");
  }
  char integers[96];
  const int integerLength =
      snprintf(integers, sizeof(integers),
               "\",\"sequence_number\":%llu,\"device_uptime_ms\":%llu,",
               static_cast<unsigned long long>(packet.sequenceNumber),
               static_cast<unsigned long long>(packet.deviceUptimeMs));
  if (integerLength <= 0 ||
      static_cast<size_t>(integerLength) >= sizeof(integers)) {
    throw std::invalid_argument("telemetry counters cannot be formatted");
  }
  std::string output = "{\"node_id\":\"";
  output.reserve(320);
  output += escapeJson(packet.nodeId);
  output += integers;
  output += "\"observed_at\":\"";
  output += escapeJson(packet.observedAt);
  output += "\",\"temperature_c\":";
  appendReading(output, packet.temperatureC);
  output += ",\"smoke_ppm\":";
  appendReading(output, packet.smokePpm);
  output += ",\"flame_intensity\":";
  appendReading(output, packet.flameIntensity);
  char suffix[160];
  const int suffixLength = snprintf(
      suffix, sizeof(suffix),
      ",\"occupancy\":%lu,\"sensor_health\":\"%s\","
      "\"communication_health\":\"%s\"}",
      static_cast<unsigned long>(packet.occupancy),
      toString(packet.sensorHealth), toString(packet.communicationHealth));
  if (suffixLength <= 0 || static_cast<size_t>(suffixLength) >= sizeof(suffix)) {
    throw std::invalid_argument("telemetry suffix cannot be formatted");
  }
  output += suffix;
  return output;
}
