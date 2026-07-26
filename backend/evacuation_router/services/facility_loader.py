"""JSON loading boundary for facility configurations."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from evacuation_router.core.facility_graph import FacilityGraph
from evacuation_router.core.facility_validation import (
    FacilitySemanticValidationError,
    validate_facility_semantics,
)
from evacuation_router.models.facility import Facility


class FacilityConfigurationError(RuntimeError):
    """Base class for failures while loading a facility configuration."""


class FacilityFileNotFoundError(FacilityConfigurationError):
    """Raised when the supplied facility path does not identify a file."""


class FacilityJSONError(FacilityConfigurationError):
    """Raised when the facility file does not contain valid JSON."""


class FacilityModelValidationError(FacilityConfigurationError):
    """Raised when JSON values do not satisfy the typed facility schema."""


class FacilityGraphValidationError(FacilityConfigurationError):
    """Raised when parsed values do not form a valid facility graph."""


def load_facility(path: Path) -> FacilityGraph:
    """Load, parse, semantically validate, and index a facility JSON file."""

    try:
        raw_text = path.read_text(encoding="utf-8")
    except FileNotFoundError as error:
        raise FacilityFileNotFoundError(
            f"Facility configuration file does not exist: {path}"
        ) from error
    except OSError as error:
        raise FacilityConfigurationError(
            f"Unable to read facility configuration '{path}': {error}"
        ) from error

    try:
        raw_data: Any = json.loads(raw_text)
    except json.JSONDecodeError as error:
        raise FacilityJSONError(
            f"Malformed JSON in facility configuration '{path}' "
            f"at line {error.lineno}, column {error.colno}: {error.msg}"
        ) from error

    try:
        facility = Facility.model_validate(raw_data)
    except ValidationError as error:
        raise FacilityModelValidationError(
            f"Facility model validation failed for '{path}': {error}"
        ) from error

    try:
        validate_facility_semantics(facility)
    except FacilitySemanticValidationError as error:
        raise FacilityGraphValidationError(
            f"Facility graph validation failed for '{path}': " + "; ".join(error.errors)
        ) from error

    return FacilityGraph(facility)
