"""FRED API client for reproducible macroeconomic observations.

The client preserves observation dates and FRED real-time metadata separately.
It does not infer exact publication timestamps from observation dates.
"""
import os
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Any

import httpx
from pydantic import BaseModel, ConfigDict

FRED_BASE_URL = "https://api.stlouisfed.org/fred"


class FredObservation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_id: str
    observation_date: date
    value: Decimal | None
    realtime_start: date
    realtime_end: date


class FredAPIError(RuntimeError):
    """Raised when FRED rejects a request or returns an invalid payload."""


class FredClient:
    def __init__(self, api_key: str | None = None, *, timeout: float = 20.0) -> None:
        self.api_key = api_key or os.getenv("FRED_API_KEY")
        self.timeout = timeout

    def get_observations(
        self,
        series_id: str,
        *,
        observation_start: date | None = None,
        observation_end: date | None = None,
        limit: int = 100_000,
    ) -> list[FredObservation]:
        if not self.api_key:
            raise FredAPIError("FRED_API_KEY is not configured")
        if not series_id or not series_id.strip():
            raise ValueError("series_id must not be empty")
        if not 1 <= limit <= 100_000:
            raise ValueError("limit must be between 1 and 100000")
        if observation_start and observation_end and observation_start > observation_end:
            raise ValueError("observation_start must not be after observation_end")

        params: dict[str, Any] = {
            "series_id": series_id.strip().upper(),
            "api_key": self.api_key,
            "file_type": "json",
            "limit": limit,
            "offset": 0,
            "sort_order": "asc",
        }
        if observation_start:
            params["observation_start"] = observation_start.isoformat()
        if observation_end:
            params["observation_end"] = observation_end.isoformat()

        observations: list[FredObservation] = []
        with httpx.Client(base_url=FRED_BASE_URL, timeout=self.timeout) as client:
            while True:
                try:
                    response = client.get("/series/observations", params=params)
                    response.raise_for_status()
                    payload = response.json()
                except (httpx.HTTPError, ValueError) as exc:
                    raise FredAPIError(f"FRED request failed: {exc}") from exc
                if not isinstance(payload, dict) or not isinstance(payload.get("observations"), list):
                    raise FredAPIError("FRED response does not contain an observations list")
                for row in payload["observations"]:
                    try:
                        raw_value = row.get("value")
                        value = None if raw_value in (None, ".", "") else Decimal(str(raw_value))
                        observations.append(FredObservation(
                            series_id=params["series_id"],
                            observation_date=row["date"],
                            value=value,
                            realtime_start=row["realtime_start"],
                            realtime_end=row["realtime_end"],
                        ))
                    except (KeyError, InvalidOperation, ValueError) as exc:
                        raise FredAPIError(f"Invalid observation row: {row!r}") from exc
                count = int(payload.get("count", len(observations)))
                params["offset"] += len(payload["observations"])
                if not payload["observations"] or params["offset"] >= count:
                    break
        return observations
