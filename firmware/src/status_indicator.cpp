#include "transport_interface.h"

IndicatorState selectIndicatorState(SensorHealth sensorHealth,
                                    CommunicationHealth communicationHealth,
                                    bool criticalReading) {
  if (criticalReading) {
    return IndicatorState::Critical;
  }
  if (communicationHealth == CommunicationHealth::Offline) {
    return IndicatorState::CommunicationFailure;
  }
  if (sensorHealth != SensorHealth::Healthy ||
      communicationHealth != CommunicationHealth::Online) {
    return IndicatorState::Degraded;
  }
  return IndicatorState::Normal;
}

#ifdef ARDUINO
#include <Arduino.h>

#include "config.h"

void beginStatusIndicator() {
  pinMode(FIRMWARE_STATUS_LED_PIN, OUTPUT);
  if (FIRMWARE_ENABLE_BUZZER) {
    pinMode(FIRMWARE_BUZZER_PIN, OUTPUT);
  }
}

void updateStatusIndicator(IndicatorState state, uint64_t uptimeMs) {
  uint32_t periodMs = 2000;
  uint32_t onMs = 100;
  if (state == IndicatorState::Degraded) {
    periodMs = 1000;
    onMs = 250;
  } else if (state == IndicatorState::CommunicationFailure) {
    periodMs = 600;
    onMs = 120;
  } else if (state == IndicatorState::Critical) {
    periodMs = 250;
    onMs = 125;
  }
  const bool active = uptimeMs % periodMs < onMs;
  digitalWrite(FIRMWARE_STATUS_LED_PIN, active ? HIGH : LOW);
  if (FIRMWARE_ENABLE_BUZZER) {
    digitalWrite(FIRMWARE_BUZZER_PIN,
                 state == IndicatorState::Critical && active ? HIGH : LOW);
  }
}
#endif

