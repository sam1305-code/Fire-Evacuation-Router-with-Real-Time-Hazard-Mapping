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
        "EVAC_AUTO_TRACK_OCCUPIED_NODES",
        "EVAC_DEFAULT_ROUTE_ORIGINS",
        "EVAC_MAXIMUM_ROUTE_HISTORY_ENTRIES",
        "EVAC_FRESHNESS_REFRESH_INTERVAL_SECONDS",
        "EVAC_ENABLE_BACKGROUND_FRESHNESS_REFRESH",
        "EVAC_ENABLE_RESET_ENDPOINT",
        "EVAC_MAXIMUM_REQUEST_BODY_BYTES",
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
    assert settings.auto_track_occupied_nodes is True
    assert settings.default_route_origins == ""
    assert settings.maximum_route_history_entries == 100
    assert settings.freshness_refresh_interval_seconds == 1.0
    assert settings.enable_background_freshness_refresh is True
    assert settings.enable_reset_endpoint is True
    assert settings.maximum_request_body_bytes == 65_536
