# JOHN ALPHA — Market Data Policy

## Initial source architecture

- **EUR/USD:** provider selection remains pending validation. Validate bid/ask, timestamps, symbol mapping, M15 availability, historical depth and usage rights before activation.
- **US10Y:** FRED series **DGS10** is the initial macro-series candidate. A free FRED API key is required for API access. DGS10 is a Treasury yield series, not DXY.
- **Fed / US macro:** use official Federal Reserve releases and FRED series, preserving observation dates separately from release timestamps.
- **ECB / Europe:** use official ECB statistical and policy-rate publications; adapter pending.
- **DXY:** require a dedicated authorized DXY source. Do not substitute a broad trade-weighted dollar index without explicit labelling and approval.
- **Storage:** PostgreSQL is the target. This initial implementation does not yet persist market data.

## Quality controls

Normalized quote timestamps must be timezone-aware and converted to UTC. Prices must be positive, ask must be greater than or equal to bid, symbol/source must be non-empty, and quote timestamps cannot be in the future relative to retrieval. Freshness uses an explicit caller-defined threshold. Source, retrieval time and observation time remain traceable.

## Ten-year history requirement

Ten years is a target, not a claim of available coverage. Assess each source for start date, gaps, granularity (especially M15), corrections, timezone/session conventions and permitted use. Daily macro history must not be represented as intraday FX history.

## Activation policy

A source stays unconfigured until credentials, connectivity, schema, coverage and quality checks are verified. The status endpoint reports configuration readiness only; it does not certify institutional quality or live market availability. No trading signal may be produced from missing or stale inputs.

## Implementation boundary

This initial API exposes provider status and quote validation primitives. Live ingestion, historical backfill, PostgreSQL persistence, release-calendar ingestion and DXY usage-rights review remain separate steps.
