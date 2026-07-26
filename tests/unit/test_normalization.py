"""Unit tests for finite sensor normalization."""

from math import inf, nan

import pytest
from evacuation_router.core.normalization import (
    NormalizationError,
    normalize_to_unit_interval,
)


@pytest.mark.parametrize(
    ("value", "expected"),
    [(20.0, 0.0), (35.0, 0.0), (67.5, 0.5), (100.0, 1.0), (150.0, 1.0)],
)
def test_normalization_clamps_expected_boundaries(
    value: float, expected: float
) -> None:
    """Values below baseline and above critical clamp safely."""

    assert normalize_to_unit_interval(value, 35.0, 100.0) == expected


@pytest.mark.parametrize("value", [nan, inf, -inf])
def test_normalization_rejects_non_finite_values(value: float) -> None:
    """Non-finite input cannot enter a hazard calculation."""

    with pytest.raises(NormalizationError, match="finite"):
        normalize_to_unit_interval(value, 35.0, 100.0)


@pytest.mark.parametrize(("baseline", "critical"), [(10.0, 10.0), (20.0, 10.0)])
def test_normalization_rejects_invalid_ranges(baseline: float, critical: float) -> None:
    """A range must have a strictly positive denominator."""

    with pytest.raises(NormalizationError, match="below critical"):
        normalize_to_unit_interval(15.0, baseline, critical)
