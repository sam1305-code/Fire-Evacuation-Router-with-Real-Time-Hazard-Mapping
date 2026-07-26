#include "sensor_interfaces.h"

#include <algorithm>
#include <cmath>

bool isValidCalibration(const SmokeCalibration& calibration) {
  return std::isfinite(calibration.baselineAdc) &&
         std::isfinite(calibration.maximumAdc) &&
         std::isfinite(calibration.maximumPrototypePpm) &&
         calibration.baselineAdc >= 0.0F &&
         calibration.maximumAdc > calibration.baselineAdc &&
         calibration.maximumPrototypePpm > 0.0F;
}

std::optional<float> normalizeSmoke(
    uint16_t rawAdc, const SmokeCalibration& calibration) {
  if (!isValidCalibration(calibration)) {
    return std::nullopt;
  }
  const float normalized = std::clamp(
      (static_cast<float>(rawAdc) - calibration.baselineAdc) /
          (calibration.maximumAdc - calibration.baselineAdc),
      0.0F, 1.0F);
  return normalized * calibration.maximumPrototypePpm;
}

