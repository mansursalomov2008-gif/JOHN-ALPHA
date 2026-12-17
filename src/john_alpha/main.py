"""FastAPI application entry point for JOHN ALPHA."""
from datetime import UTC, datetime
from typing import Literal
from fastapi import FastAPI
from pydantic import BaseModel, Field
from john_alpha.market_data.router import router as market_data_router

app = FastAPI(title="JOHN ALPHA API", description="Global macro research and risk-management API. No trading signals or order execution are provided by this initial service.", version="0.1.0")
app.include_router(market_data_router)

class HealthResponse(BaseModel):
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
    return {"name": "JOHN ALPHA API", "status": "initial-foundation", "docs": "/docs"}
