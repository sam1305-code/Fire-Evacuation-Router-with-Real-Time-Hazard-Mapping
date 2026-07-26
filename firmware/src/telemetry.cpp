#include "telemetry_types.h"

#include <cmath>
#include <iomanip>
#include <sstream>
#include <stdexcept>

namespace {
std::string escapeJson(const std::string& value) {
  std::ostringstream output;
  for (const char character : value) {
    switch (character) {
      case '\"': output << "\\\""; break;
      case '\\': output << "\\\\"; break;
      case '\b': output << "\\b"; break;
      case '\f': output << "\\f"; break;
      case '\n': output << "\\n"; break;
      case '\r': output << "\\r"; break;
      case '\t': output << "\\t"; break;
      default:
        if (static_cast<unsigned char>(character) < 0x20U) {
          output << "\\u" << std::hex << std::setw(4) << std::setfill('0')
                 << static_cast<int>(static_cast<unsigned char>(character));
        } else {
          output << character;
        }
    }
  }
  return output.str();
}

void appendReading(std::ostringstream& output,
                   const std::optional<float>& reading) {
  if (!reading.has_value()) {
    output << "null";
    return;
  }
  if (!std::isfinite(*reading)) {
    throw std::invalid_argument("telemetry readings must be finite");
  }
  output << std::fixed << std::setprecision(3) << *reading;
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
  std::ostringstream output;
  output << "{\"node_id\":\"" << escapeJson(packet.nodeId)
         << "\",\"sequence_number\":" << packet.sequenceNumber
         << ",\"device_uptime_ms\":" << packet.deviceUptimeMs
         << ",\"observed_at\":\"" << escapeJson(packet.observedAt)
         << "\",\"temperature_c\":";
  appendReading(output, packet.temperatureC);
  output << ",\"smoke_ppm\":";
  appendReading(output, packet.smokePpm);
  output << ",\"flame_intensity\":";
  appendReading(output, packet.flameIntensity);
  output << ",\"occupancy\":" << packet.occupancy
         << ",\"sensor_health\":\"" << toString(packet.sensorHealth)
         << "\",\"communication_health\":\""
         << toString(packet.communicationHealth) << "\"}";
  return output.str();
}

