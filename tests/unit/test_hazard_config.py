"""Unit tests for hazard configuration consistency."""

import pytest
from evacuation_router.models.hazard import HazardConfig
from pydantic import ValidationError


@pytest.mark.parametrize(
    ("updates", "message"),
    [
        (
            {"baseline_temperature_c": 100.0},
            "baseline_temperature_c must be below",
        ),
        ({"stale_after_ms": 20000}, "stale_after_ms must be below"),
        ({"temperature_weight": 0.2}, "weights must sum to 1.0"),
        ({"safe_upper_bound": 0.5}, "hazard bounds must increase"),
    ],
)
def test_inconsistent_hazard_configuration_is_rejected(
    hazard_config: HazardConfig, updates: dict[str, object], message: str
) -> None:
    """Cross-field configuration invariants fail with meaningful errors."""

    values = hazard_config.model_dump()
    values.update(updates)

    with pytest.raises(ValidationError, match=message):
        HazardConfig.model_validate(values)
