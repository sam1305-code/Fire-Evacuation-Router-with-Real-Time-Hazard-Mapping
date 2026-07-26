"""JSON loading boundary for routing configuration."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from evacuation_router.models.routing import RoutingConfig


class RoutingConfigurationError(RuntimeError):
    """Raised when routing configuration cannot be loaded or validated."""


def load_routing_config(path: Path) -> RoutingConfig:
    """Load immutable routing parameters from a supplied JSON file."""

    try:
        raw_text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise RoutingConfigurationError(
            f"Unable to read routing configuration '{path}': {error}"
        ) from error
    try:
        raw_data: Any = json.loads(raw_text)
    except json.JSONDecodeError as error:
        raise RoutingConfigurationError(
            f"Malformed routing configuration JSON '{path}' at line "
            f"{error.lineno}, column {error.colno}: {error.msg}"
        ) from error
    try:
        return RoutingConfig.model_validate(raw_data)
    except ValidationError as error:
        raise RoutingConfigurationError(
            f"Routing configuration validation failed for '{path}': {error}"
        ) from error
