"""Provider contracts and transparent source registry."""
from john_alpha.market_data.models import ProviderState, ProviderStatus

class MarketDataProvider:
    name = "abstract"
    def status(self) -> ProviderStatus:
        raise NotImplementedError

class FredProvider(MarketDataProvider):
    name = "FRED"
    def __init__(self, api_key: str | None = None) -> None:
        self._api_key = api_key
    def status(self) -> ProviderStatus:
        configured = bool(self._api_key and self._api_key.strip())
        return ProviderStatus(provider=self.name, state=ProviderState.ACTIVE if configured else ProviderState.UNCONFIGURED, instruments=["DGS10", "macro-economic-series"], history_years_target=10, notes=("API key configured; connectivity and coverage still require validation." if configured else "Free API key not configured. DGS10 is a Treasury yield series, not DXY."))

class UnconfiguredProvider(MarketDataProvider):
    def __init__(self, name: str, instruments: list[str], notes: str) -> None:
        self.name, self._instruments, self._notes = name, instruments, notes
    def status(self) -> ProviderStatus:
        return ProviderStatus(provider=self.name, state=ProviderState.UNCONFIGURED, instruments=self._instruments, history_years_target=10, notes=self._notes)

def provider_registry(*, fred_api_key: str | None = None) -> list[ProviderStatus]:
    providers: list[MarketDataProvider] = [FredProvider(fred_api_key), UnconfiguredProvider("EURUSD-FX", ["EUR/USD", "M15", "OHLC"], "FX vendor not selected/validated. Ten-year M15 coverage is unconfirmed."), UnconfiguredProvider("DXY", ["DXY"], "Dedicated DXY source and usage rights not verified; no proxy substitution."), UnconfiguredProvider("ECB", ["policy-rates", "macro-series"], "Official ECB adapter not yet implemented.")]
    return [provider.status() for provider in providers]
