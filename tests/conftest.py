"""Shared fixtures for facility configuration tests."""

import json
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest
from evacuation_router.models.hazard import HazardConfig
from evacuation_router.models.routing import RoutingConfig
from evacuation_router.services.hazard_config_loader import load_hazard_config
from evacuation_router.services.routing_config_loader import load_routing_config

FacilityData = dict[str, Any]
FacilityWriter = Callable[[FacilityData], Path]

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_FACILITY_PATH = REPOSITORY_ROOT / "configs" / "sample_facility.json"
HAZARD_CONFIG_PATH = REPOSITORY_ROOT / "configs" / "hazard_defaults.json"
ROUTING_CONFIG_PATH = REPOSITORY_ROOT / "configs" / "routing_defaults.json"


@pytest.fixture
def facility_data() -> FacilityData:
    """Return a mutable copy of the committed sample facility data."""

    loaded: FacilityData = json.loads(SAMPLE_FACILITY_PATH.read_text(encoding="utf-8"))
    return deepcopy(loaded)


@pytest.fixture
def write_facility(tmp_path: Path) -> FacilityWriter:
    """Return a helper that writes a test facility into a temporary directory."""

    def write(data: FacilityData) -> Path:
        path = tmp_path / "facility.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        return path

    return write


@pytest.fixture
def hazard_config() -> HazardConfig:
    """Return the validated committed hazard-model configuration."""

    return load_hazard_config(HAZARD_CONFIG_PATH)


@pytest.fixture
def routing_config() -> RoutingConfig:
    """Return the validated committed routing configuration."""

    return load_routing_config(ROUTING_CONFIG_PATH)
