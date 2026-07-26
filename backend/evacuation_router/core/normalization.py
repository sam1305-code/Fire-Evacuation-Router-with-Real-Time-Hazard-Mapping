"""Reusable finite-value normalization for sensor signals."""

from math import isfinite


class NormalizationError(ValueError):
    """Raised when a value or normalization range is unsafe."""


def clamp(value: float, lower: float = 0.0, upper: float = 1.0) -> float:
    """Clamp a finite value to an inclusive range."""

    if not all(isfinite(item) for item in (value, lower, upper)):
        raise NormalizationError("clamp values and bounds must be finite")
    if lower > upper:
        raise NormalizationError("clamp lower bound must not exceed upper bound")
    return min(max(value, lower), upper)


def normalize_to_unit_interval(value: float, baseline: float, critical: float) -> float:
    """Linearly normalize a finite signal and clamp it to [0, 1]."""

    if not all(isfinite(item) for item in (value, baseline, critical)):
        raise NormalizationError("normalization values and bounds must be finite")
    if baseline >= critical:
        raise NormalizationError("normalization baseline must be below critical")
    return clamp((value - baseline) / (critical - baseline))
