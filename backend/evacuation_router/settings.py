"""Typed application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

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
