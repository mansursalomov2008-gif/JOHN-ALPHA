# JOHN ALPHA — Market Data Policy

## Source architecture

- **EUR/USD:** provider selection remains pending validation. Validate bid/ask, timestamps, symbol mapping, M15 availability, historical depth and usage rights before activation.
- **US10Y:** FRED series **DGS10** is the initial macro-series candidate. A free FRED API key is required for API access. DGS10 is a Treasury yield series, not DXY.
- **Fed / US macro:** use official Federal Reserve releases and FRED series, preserving observation dates separately from release timestamps.
- **ECB / Europe:** use official ECB statistical and policy-rate publications; adapter pending.
- **DXY:** require a dedicated authorized DXY source. Do not substitute a broad trade-weighted dollar index without explicit labelling and approval.
- **Storage:** PostgreSQL is the target. The current implementation does not yet persist observations.

## FRED connector

`john_alpha.market_data.fred.FredClient` reads `FRED_API_KEY` from the environment and retrieves the FRED observations endpoint with ascending order and pagination. It preserves the observation date and FRED real-time start/end dates. Missing FRED values (`.`) are represented as `None`, never as zero. API credentials are not stored in source control. FRED real-time metadata is not an exact intraday release timestamp; the platform must not invent one.

## Quality controls

Normalized quote timestamps must be timezone-aware and converted to UTC. Prices must be positive, ask must be greater than or equal to bid, symbol/source must be non-empty, and quote timestamps cannot be in the future relative to retrieval. Freshness uses an explicit caller-defined threshold. Source, retrieval time and observation time remain traceable.

## Ten-year history requirement

Ten years is a target, not a claim of available coverage. Assess each source for start date, gaps, granularity (especially M15), corrections, timezone/session conventions and permitted use. Daily macro history must not be represented as intraday FX history.

## Activation policy

A source stays unconfigured until credentials, connectivity, schema, coverage and quality checks are verified. A configured key alone does not certify connectivity or data quality. No trading signal may be produced from missing or stale inputs.

## Implementation boundary

FRED retrieval is implemented as a connector library, but live requests, pagination against the real service, data persistence, release-calendar ingestion and source-quality certification still require execution and verification. PostgreSQL, live EUR/USD, DXY and ECB adapters remain future steps.
