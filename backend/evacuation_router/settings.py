"""Typed application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configuration for the API process.

    Values can be overridden by variables prefixed with ``EVAC_`` or by a local
    ``.env`` file. The committed defaults run in software simulation mode.
    """

    application_name: str = "Dynamic Fire Evacuation Router"
    application_version: str = "0.1.0"
    operating_mode: str = "simulation"
    api_prefix: str = ""
    facility_config_path: Path = Path("configs/sample_facility.json")
    hazard_config_path: Path = Path("configs/hazard_defaults.json")
    routing_config_path: Path = Path("configs/routing_defaults.json")
    auto_track_occupied_nodes: bool = True
    default_route_origins: str = ""
    maximum_route_history_entries: Annotated[int, Field(gt=0)] = 100
    freshness_refresh_interval_seconds: Annotated[float, Field(gt=0.0)] = 1.0
    enable_background_freshness_refresh: bool = True
    enable_reset_endpoint: bool = True
    maximum_request_body_bytes: Annotated[int, Field(gt=0)] = 65_536

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        env_prefix="EVAC_",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide validated settings instance."""

    return Settings()
