"""ECB Data Portal SDMX CSV client.

The adapter requests a specific series key and parses CSV observations without
assuming that the observation period is always a daily ISO date.
"""
from csv import DictReader
from datetime import date
from decimal import Decimal, InvalidOperation
from io import StringIO
from typing import Any
import httpx

ECB_BASE_URL = "https://data-api.ecb.europa.eu/service"


class ECBAPIError(RuntimeError):
    """Raised when ECB returns an unsuccessful or malformed response."""


class ECBObservation:
    def __init__(self, *, series_key: str, period: str, value: Decimal | None, dimensions: dict[str, str]) -> None:
        self.series_key = series_key
        self.period = period
        self.value = value
        self.dimensions = dimensions

    def as_dict(self) -> dict[str, Any]:
        return {"series_key": self.series_key, "period": self.period, "value": str(self.value) if self.value is not None else None, "dimensions": self.dimensions}


class ECBClient:
    def __init__(self, *, timeout: float = 25.0) -> None:
        self.timeout = timeout

    def get_observations(
        self,
        flow_ref: str,
        series_key: str,
        *,
        start_period: str | None = None,
        end_period: str | None = None,
        include_history: bool = False,
    ) -> list[ECBObservation]:
        if not flow_ref.strip() or not series_key.strip():
            raise ValueError("flow_ref and series_key must not be empty")
        if start_period and end_period and start_period > end_period:
            raise ValueError("start_period must not be after end_period")
        params: dict[str, str] = {"format": "csvdata", "detail": "full"}
        if start_period:
            params["startPeriod"] = start_period
        if end_period:
            params["endPeriod"] = end_period
        if include_history:
            params["includeHistory"] = "true"
        url = f"/data/{flow_ref}/{series_key}"
        try:
            with httpx.Client(base_url=ECB_BASE_URL, timeout=self.timeout, headers={"Accept": "text/csv"}) as client:
                response = client.get(url, params=params)
                response.raise_for_status()
                body = response.text
        except httpx.HTTPError as exc:
            raise ECBAPIError(f"ECB request failed: {exc}") from exc
        try:
            reader = DictReader(StringIO(body))
            if not reader.fieldnames or "TIME_PERIOD" not in reader.fieldnames or "OBS_VALUE" not in reader.fieldnames:
                raise ECBAPIError("ECB CSV is missing TIME_PERIOD or OBS_VALUE columns")
            result: list[ECBObservation] = []
            for row in reader:
                raw = (row.get("OBS_VALUE") or "").strip()
                try:
                    value = Decimal(raw) if raw else None
                except InvalidOperation as exc:
                    raise ECBAPIError(f"Invalid ECB observation value: {raw!r}") from exc
                period = (row.get("TIME_PERIOD") or "").strip()
                if not period:
                    raise ECBAPIError("ECB observation has an empty TIME_PERIOD")
                dimensions = {k: v for k, v in row.items() if k not in {"TIME_PERIOD", "OBS_VALUE"} and v is not None}
                result.append(ECBObservation(series_key=series_key, period=period, value=value, dimensions=dimensions))
            return result
        except (ValueError, TypeError) as exc:
            if isinstance(exc, ECBAPIError):
                raise
            raise ECBAPIError(f"Unable to parse ECB CSV: {exc}") from exc
