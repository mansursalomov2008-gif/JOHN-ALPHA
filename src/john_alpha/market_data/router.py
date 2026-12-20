"""Market-data and persistence status API routes."""
import os

from fastapi import APIRouter

from john_alpha.market_data.models import ProviderStatus
from john_alpha.market_data.providers import provider_registry
from john_alpha.market_data.storage import PostgresMacroRepository

router = APIRouter(prefix="/market-data", tags=["market-data"])

@router.get("/status", response_model=list[ProviderStatus])
async def market_data_status() -> list[ProviderStatus]:
    """Expose provider readiness without inventing quotes or coverage."""
    return provider_registry(fred_api_key=os.getenv("FRED_API_KEY"))

@router.get("/storage/status", tags=["storage"])
async def storage_status() -> dict[str, str]:
    """Report PostgreSQL connectivity without exposing credentials."""
    return PostgresMacroRepository().health()
