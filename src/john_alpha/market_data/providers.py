"""Provider contracts and transparent source registry."""
from john_alpha.market_data.models import ProviderState, ProviderStatus


class MarketDataProvider:
    """Minimal provider contract for future quote and history adapters."""

    name = "abstract"

    def status(self) -> ProviderStatus:
        raise NotImplementedError


class FredProvider(MarketDataProvider):
    """FRED source descriptor; credentials alone do not prove connectivity."""

    name = "FRED"

    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key

    def status(self) -> ProviderStatus:
        configured = bool(self._api_key and self._api_key.strip())
        return ProviderStatus(
            provider=self.name,
            state=ProviderState.DEGRADED if configured else ProviderState.UNCONFIGURED,
            instruments=["DGS10", "macro-economic-series"],
            history_years_target=10,
            notes=(
                "API key is present, but connectivity, permissions and series coverage are not yet verified."
                if configured
                else "Free API key not configured. DGS10 is a Treasury yield series, not DXY."
            ),
        )


class UnconfiguredProvider(MarketDataProvider):
    """Placeholder that prevents synthetic or assumed market data."""

    def __init__(self, name: str, instruments: list[str], notes: str) -> None:
        self.name = name
        self._instruments = instruments
        self._notes = notes

    def status(self) -> ProviderStatus:
        return ProviderStatus(
            provider=self.name,
            state=ProviderState.UNCONFIGURED,
            instruments=self._instruments,
            history_years_target=10,
            notes=self._notes,
        )


def provider_registry(*, fred_api_key: str | None = None) -> list[ProviderStatus]:
    """Return readiness status; never imply live data availability."""
    providers: list[MarketDataProvider] = [
        FredProvider(fred_api_key),
        UnconfiguredProvider(
            "EURUSD-FX",
            ["EUR/USD", "M15", "OHLC"],
            "FX vendor not selected/validated. Ten-year M15 coverage is unconfirmed.",
        ),
        UnconfiguredProvider(
            "DXY",
            ["DXY"],
            "Dedicated DXY source and usage rights not verified; no proxy substitution.",
        ),
        UnconfiguredProvider(
            "ECB",
            ["policy-rates", "macro-series"],
            "Official ECB adapter not yet implemented.",
        ),
    ]
    return [provider.status() for provider in providers]
