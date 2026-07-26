"""Unit tests for application settings."""

from pathlib import Path

import pytest
from evacuation_router.settings import Settings


def test_settings_defaults(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """Settings provide a complete configuration without a .env file."""

    for variable_name in (
        "EVAC_APPLICATION_NAME",
        "EVAC_APPLICATION_VERSION",
        "EVAC_OPERATING_MODE",
        "EVAC_API_PREFIX",
        "EVAC_FACILITY_CONFIG_PATH",
        "EVAC_HAZARD_CONFIG_PATH",
        "EVAC_ROUTING_CONFIG_PATH",
    ):
        monkeypatch.delenv(variable_name, raising=False)
    monkeypatch.chdir(tmp_path)

    settings = Settings()

    assert settings.application_name == "Dynamic Fire Evacuation Router"
    assert settings.application_version == "0.1.0"
    assert settings.operating_mode == "simulation"
    assert settings.api_prefix == ""
    assert settings.facility_config_path == Path("configs/sample_facility.json")
    assert settings.hazard_config_path == Path("configs/hazard_defaults.json")
    assert settings.routing_config_path == Path("configs/routing_defaults.json")
