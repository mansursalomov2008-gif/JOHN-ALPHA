"""Market-data status API routes."""
import os
from fastapi import APIRouter
from john_alpha.market_data.models import ProviderStatus
from john_alpha.market_data.providers import provider_registry
router = APIRouter(prefix="/market-data", tags=["market-data"])

@router.get("/status", response_model=list[ProviderStatus])
async def market_data_status() -> list[ProviderStatus]:
    """Expose provider readiness without inventing quotes or coverage."""
    return provider_registry(fred_api_key=os.getenv("FRED_API_KEY"))
