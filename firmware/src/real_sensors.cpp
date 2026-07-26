#include "sensor_interfaces.h"

#ifdef ARDUINO
#include <Arduino.h>
#include <DHT.h>

#include "config.h"

namespace {
class Esp32Sensors final : public SensorSource {
 public:
  Esp32Sensors() : dht_(FIRMWARE_TEMPERATURE_PIN, DHT22) {}

  void begin() override {
    if (FIRMWARE_ENABLE_TEMPERATURE) {
      dht_.begin();
    }
    if (FIRMWARE_ENABLE_FLAME) {
      pinMode(FIRMWARE_FLAME_PIN, INPUT);
    }
  }

  SensorSnapshot read(uint64_t uptimeMs) override {
    SensorSnapshot snapshot;
    snapshot.occupancy = FIRMWARE_OCCUPANCY_DEFAULT;
    snapshot.temperatureEnabled = FIRMWARE_ENABLE_TEMPERATURE;
    snapshot.smokeEnabled = FIRMWARE_ENABLE_SMOKE;
    snapshot.flameEnabled = FIRMWARE_ENABLE_FLAME;
    snapshot.warmingUp = FIRMWARE_ENABLE_SMOKE && uptimeMs < 60000UL;
    snapshot.calibrated =
        !FIRMWARE_ENABLE_SMOKE || isValidCalibration(calibration_);

    if (FIRMWARE_ENABLE_TEMPERATURE) {
      const float value = dht_.readTemperature() + FIRMWARE_TEMPERATURE_OFFSET_C;
      if (isfinite(value)) {
        snapshot.temperatureC = clampReading(value, -40.0F, 125.0F);
        snapshot.temperatureValid = true;
      }
    }
    if (FIRMWARE_ENABLE_SMOKE) {
      snapshot.smokePpm = normalizeSmoke(analogRead(FIRMWARE_SMOKE_PIN),
                                         calibration_);
      snapshot.smokeValid = snapshot.smokePpm.has_value() && !snapshot.warmingUp;
    }
    if (FIRMWARE_ENABLE_FLAME) {
      const bool active = digitalRead(FIRMWARE_FLAME_PIN) ==
                          (FIRMWARE_FLAME_ACTIVE_LOW ? LOW : HIGH);
      snapshot.flameIntensity = active ? 1.0F : 0.0F;
      snapshot.flameValid = true;
    }
    if (classifySensorHealth(snapshot) != SensorHealth::Healthy) {
      snapshot.diagnosticReason = snapshot.warmingUp
                                      ? "smoke sensor warming up"
                                      : "one or more sensor readings invalid";
    }
    return snapshot;
  }

 private:
  DHT dht_;
  const SmokeCalibration calibration_{FIRMWARE_SMOKE_BASELINE_ADC,
                                      FIRMWARE_SMOKE_MAX_ADC,
                                      FIRMWARE_SMOKE_MAX_PROTOTYPE_PPM};
};
}  // namespace

SensorSource& realSensors() {
  static Esp32Sensors sensors;
  return sensors;
}
#endif

