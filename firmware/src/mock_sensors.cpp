#include "sensor_interfaces.h"

#include <algorithm>

void MockSensors::begin() {}

SensorSnapshot MockSensors::read(uint64_t uptimeMs) {
  const float seconds = static_cast<float>(uptimeMs) / 1000.0F;
  SensorSnapshot snapshot;
  snapshot.occupancy = occupancy_;
  snapshot.temperatureC = 22.0F;
  snapshot.smokePpm = 10.0F;
  snapshot.flameIntensity = 0.0F;
  snapshot.temperatureValid = true;
  snapshot.smokeValid = true;
  snapshot.flameValid = true;

  switch (profile_) {
    case MockProfile::Safe: break;
    case MockProfile::RisingSmoke:
      snapshot.smokePpm = std::min(900.0F, 10.0F + seconds * 4.0F);
      break;
    case MockProfile::RisingTemperature:
      snapshot.temperatureC = std::min(120.0F, 22.0F + seconds * 0.5F);
      break;
    case MockProfile::FlameAppearance:
      snapshot.smokePpm = std::min(900.0F, 10.0F + seconds * 5.0F);
      snapshot.temperatureC = std::min(120.0F, 22.0F + seconds * 0.7F);
      snapshot.flameIntensity = seconds >= 15.0F ? 0.8F : 0.0F;
      break;
    case MockProfile::SensorFailure:
      if (seconds >= 10.0F) {
        snapshot.temperatureC.reset();
        snapshot.smokePpm.reset();
        snapshot.flameIntensity.reset();
        snapshot.temperatureValid = false;
        snapshot.smokeValid = false;
        snapshot.flameValid = false;
        snapshot.diagnosticReason = "mock sensor failure";
      }
      break;
    case MockProfile::Recovery:
      if (seconds >= 10.0F && seconds < 20.0F) {
        snapshot.temperatureC.reset();
        snapshot.smokePpm.reset();
        snapshot.flameIntensity.reset();
        snapshot.temperatureValid = false;
        snapshot.smokeValid = false;
        snapshot.flameValid = false;
        snapshot.diagnosticReason = "mock recovery window";
      }
      break;
  }
  return snapshot;
}

