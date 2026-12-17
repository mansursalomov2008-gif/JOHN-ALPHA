"""FastAPI application entry point for JOHN ALPHA."""

from datetime import UTC, datetime
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel, Field

app = FastAPI(
    title="JOHN ALPHA API",
    description=(
        "Research and risk-management API for a global macro trading platform. "
        "This initial service exposes system status only; it does not generate "
        "trading signals or execute orders."
    ),
    version="0.1.0",
)


class HealthResponse(BaseModel):
    """Basic service health response."""

    status: Literal["ok"] = "ok"
    service: str = "john-alpha-api"
    version: str = "0.1.0"
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))


@app.get("/health", response_model=HealthResponse, tags=["system"])
async def health_check() -> HealthResponse:
    """Report whether the API process is responding."""
    return HealthResponse()


@app.get("/", tags=["system"])
async def root() -> dict[str, str]:
    """Return API identity and documentation location."""
    return {
        "name": "JOHN ALPHA API",
        "status": "initial-foundation",
        "docs": "/docs",
    }
