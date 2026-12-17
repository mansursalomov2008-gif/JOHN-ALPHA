# JOHN ALPHA — Market Data Policy

## Source architecture

- **EUR/USD:** provider selection remains pending validation. Validate bid/ask, timestamps, symbol mapping, M15 availability, historical depth and usage rights before activation.
- **US10Y:** FRED series **DGS10** is the initial macro-series candidate. A free FRED API key is required for API access. DGS10 is a Treasury yield series, not DXY.
- **Fed / US macro:** use official Federal Reserve releases and FRED series, preserving observation dates separately from release timestamps.
- **ECB / Europe:** the ECB Data Portal SDMX 2.1 adapter is implemented for explicit flow/series-key CSV retrieval. A real series request and coverage audit are still required before activation.
- **DXY:** require a dedicated authorized DXY source. Do not substitute a broad trade-weighted dollar index without explicit labelling and approval.
- **Storage:** PostgreSQL stores macro observations with source, retrieval time and FRED vintage metadata. ECB persistence mapping is a separate pending task.

## FRED connector

`FredClient` reads `FRED_API_KEY`, retrieves ascending observations with pagination, and preserves observation date plus FRED real-time start/end dates. Missing values (`.`) are represented as `None`, never zero. FRED real-time metadata is not an exact intraday release timestamp; do not invent one.

## ECB connector

`ECBClient` uses the official ECB Data Portal SDMX 2.1 REST endpoint and requests CSV for an explicit dataflow and series key. It preserves the time-period string and series dimensions, and represents missing observations as `None`. Frequency-specific periods (daily, monthly, quarterly) are not coerced into dates without an explicit frequency-aware mapping. The client is not yet a live-certified provider. <https://data.ecb.europa.eu/help/api/data>

## PostgreSQL persistence

`PostgresMacroRepository` uses `DATABASE_URL`, creates `macro_observations` idempotently, and upserts by series, observation date, vintage start and source. This currently maps FRED date-based observations; ECB frequency-aware storage mapping remains to be implemented. `retrieved_at` records ingestion time.

## Quality controls

Normalized quote timestamps must be timezone-aware and converted to UTC. Prices must be positive, ask must be greater than or equal to bid, symbol/source must be non-empty, and quote timestamps cannot be in the future relative to retrieval. Freshness uses an explicit caller-defined threshold. Source, retrieval time and observation time remain traceable.

## Ten-year history requirement

Ten years is a target, not a claim of available coverage. Assess each source for start date, gaps, granularity (especially M15), corrections, timezone/session conventions and permitted use. Daily macro history must not be represented as intraday FX history.

## Activation policy

A configured key alone does not certify connectivity or data quality. Providers remain unverified until connectivity, schema, coverage and quality checks pass. No trading signal may be produced from missing or stale inputs.

## Remaining work

ECB real request validation and persistence mapping, live EUR/USD historical provider, dedicated DXY source, release calendar, coverage audits, monitoring and end-to-end tests remain future steps. No live market feed is currently certified.
