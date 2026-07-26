"""Shared fixtures for facility configuration tests."""

import json
from collections.abc import Callable
from copy import deepcopy
from pathlib import Path
from typing import Any

import pytest

FacilityData = dict[str, Any]
FacilityWriter = Callable[[FacilityData], Path]

REPOSITORY_ROOT = Path(__file__).resolve().parents[1]
SAMPLE_FACILITY_PATH = REPOSITORY_ROOT / "configs" / "sample_facility.json"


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
