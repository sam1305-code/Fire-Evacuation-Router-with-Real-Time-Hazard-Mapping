"""JSON loading boundary for hazard-model configuration."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from evacuation_router.models.hazard import HazardConfig


class HazardConfigurationError(RuntimeError):
    """Raised when hazard configuration cannot be loaded or validated."""


def load_hazard_config(path: Path) -> HazardConfig:
    """Load and validate hazard-model parameters from a supplied JSON path."""

    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise HazardConfigurationError(
            f"Unable to read hazard configuration '{path}': {error}"
        ) from error
    try:
        raw_data: Any = json.loads(raw_text)
    except json.JSONDecodeError as error:
        raise HazardConfigurationError(
            f"Malformed hazard configuration JSON '{path}' at "
            f"line {error.lineno}, column {error.colno}: {error.msg}"
        ) from error
    try:
        return HazardConfig.model_validate(raw_data)
    except ValidationError as error:
        raise HazardConfigurationError(
            f"Hazard configuration validation failed for '{path}': {error}"
        ) from error
