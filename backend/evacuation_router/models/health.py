"""Health endpoint response models."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """Structured status returned by the health endpoint."""

    model_config = ConfigDict(frozen=True)

    status: Literal["healthy"]
    application: str
    version: str
    mode: str
