# JOHN ALPHA — Development Roadmap

## Phase 0 — Foundation
- [x] Create repository and project documentation.
- [x] Define module boundaries and safety principles.
- [ ] Agree on technical stack and supported data providers.
- [x] Define initial macro observation schema and provenance conventions.

## Phase 1 — Reliable data layer
- [ ] EUR/USD historical and streaming data adapter.
- [x] ECB Data Portal adapter: euro-area HICP, ECB deposit facility rate and ECB USD-per-EUR reference rate.
- [x] Economic-event schema, UTC normalization, currency/importance filters and configurable event-risk windows (manual/source-attributed input only).\n- [x] Official BLS/BEA/Federal Reserve/ECB source catalog with explicit reference-only status.\n- [ ] Automated official calendar ingestion, change detection and live status verification.
- [ ] Dedicated DXY source; US10Y available through FRED adapter.
- [x] Core quote validation, UTC timestamp normalization, freshness checks and provider provenance contracts.
- [ ] Live provider connectivity, data freshness monitoring and ten-year coverage verification.

## Phase 2 — Research and analytics
- [x] Rule-based Macro Regime Engine API from explicit analyst inputs; no fabricated live data.
- [x] US vs Euro Area policy-rate and inflation differential API + Russian UI, with observation-date caveats.
- [ ] Macro regime dashboard.
- [ ] D1/H4/H1 context and M15 market-structure calculations.
- [ ] Liquidity/BOS/CHoCH/FVG research components.
- [x] Deterministic event-risk time-window context from supplied event schedules.\n- [ ] Event-volatility analytics and verified release surprise history.

## Phase 3 — Risk engine
- [x] Position sizing and stop-distance calculations (API + Russian UI calculator).
- [x] Configurable account-level daily, total and trailing drawdown guardrails (API + Russian UI).
- [x] Deterministic gross/net exposure and stop-risk guardrails.
- [x] User-defined linear portfolio stress scenarios.
- [x] Sample Pearson correlation matrix from aligned user-supplied returns.
- [ ] Automated factor exposure and nonlinear risk models.
- [x] Unit tests and edge-case validation for position sizing, portfolio exposure and drawdown guardrails.

## Phase 4 — Backtesting and reporting
- [ ] Historical simulation with realistic costs.
- [ ] Walk-forward and out-of-sample evaluation.
- [ ] Trade journal and decision audit trail.
- [ ] Performance and drawdown reports.

## Phase 5 — Controlled deployment
- [ ] Paper-trading integration.
- [ ] Monitoring, alerting and failure handling.
- [ ] Security review and operational checklist.
- [ ] Live execution only after separate authorization and validation.

## Current milestone

The repository now contains tested position sizing, portfolio exposure, drawdown guardrails, user-defined linear stress testing and sample correlation analysis, with Russian UI panels. Provider readiness is surfaced from the API. FRED and ECB read-only adapters and a US-versus-euro-area differential endpoint are implemented; on-demand FRED/ALFRED vintage ingestion requires FRED_API_KEY, DATABASE_URL and an applied migration; live connectivity and scheduled ingestion remain unverified; FX execution feeds, dedicated DXY, automatic account equity and AI model connectivity are not yet live. No order execution capability exists at this stage.
\n## Economic calendar milestone\n\nA normalized event contract and risk-window API are implemented. Official BLS, BEA, Federal Reserve and ECB calendar links are catalogued as REFERENCE_ONLY. No calendar scraper, forecast feed or automatic schedule refresh is connected yet. Actual/forecast/previous values remain null unless supplied by a validated provider.\n

## Macro history milestone

- [x] PostgreSQL append-only schema for macro observation vintages.
- [x] Validation contract for monthly, quarterly and daily observation periods, source provenance and UTC timestamps.
- [x] Read API with series/date filters, bounded pagination and parameterized SQL.
- [x] Batch ingestion API with duplicate-vintage protection.
- [ ] Apply migration in a provisioned PostgreSQL environment and verify durable writes.
- [x] On-demand FRED/ALFRED vintage ingestion endpoint using output_type=3, preserving date-level realtime_start vintages.\n- [ ] Scheduled FRED/ECB ingestion jobs, ECB release-time provenance and point-in-time research dataset builder.

## Macro regime validation milestone

- [x] Require UTC timestamps for the qualitative regime snapshot; reject offset-local timestamps mislabeled as UTC.
- [x] Surface contradictory risk sentiment and financial-conditions inputs as `MIXED` instead of forcing a Risk-On/Risk-Off label.
- [x] Add regression tests for conflicting inputs, UTC validation and blank source labels.
- [ ] Replace manual qualitative inputs with a point-in-time quantitative regime pipeline after source registry, units, frequency alignment, vintage timing and data-quality gates are implemented.


## Point-in-Time dataset integrity

- [x] Detect result truncation with a sentinel row; expose `truncated=true` rather than silently treating a partial dataset as complete.
- [x] Add regression test for bounded output and explicit truncation status.
- [ ] Add per-series completeness and frequency/unit compatibility gates before quantitative regime classification.


## Macro dataset quality gates

- [x] Validate required series presence, exact units and declared frequency.
- [x] Apply caller-declared freshness thresholds to the latest observation period.
- [x] Detect conflicting latest-period values across sources.
- [x] Fail closed when the Point-in-Time dataset is truncated.
- [x] Expose the checks through a dedicated API endpoint.
- [ ] Add domain-reviewed series registry with approved units, frequencies, freshness thresholds and transformations.
- [ ] Validate cross-region comparability and release-time provenance before quantitative regime scoring.


## Quantitative macro regime engine v1

- [x] Add an explicit per-series contract for unit, frequency, freshness, direction normalization, threshold and lookback.
- [x] Calculate Growth and Inflation states from point-in-time observations only.
- [x] Require all declared series to pass the existing dataset quality gate before scoring.
- [x] Block truncated datasets, future vintages, insufficient history and source conflicts.
- [x] Keep Growth/Inflation classification separate from Risk-On/Risk-Off and from trade execution.
- [x] Expose the quantitative classifier through `POST /api/macro/regime/quantitative`.
- [ ] Add a domain-reviewed US/euro-area series registry with approved transformations (YoY, QoQ, diffusion indexes), release timestamps and comparability rules.
- [ ] Validate indicator thresholds and lookback windows through walk-forward research before any investment use.

**Important limitation:** v1 compares explicitly configured raw series values. It does not automatically calculate YoY/QoQ transformations, seasonal adjustments, z-scores or cross-country standardized factors. A mathematically valid result is not automatically an economically valid signal.


### Quantitative regime data-integrity hardening

- [x] Reject monthly and quarterly lookback comparisons when calendar periods are missing between observations.
- [x] Add regression tests for missing monthly and quarterly periods.
- [ ] Define trading-calendar-aware continuity for daily series; daily macro indicators must not assume calendar days equal business days.
- [ ] Enforce cross-indicator observation-period alignment or document approved mixed-frequency transformations before interpreting a combined regime.


## Official macro series registry v1

- [x] Add explicit US and euro-area candidate series metadata with provider-native identifiers.
- [x] Preserve native units, frequencies, concept and observation semantics.
- [x] Record official source references and series-specific caveats.
- [x] Keep broad trade-weighted USD distinct from ICE DXY.
- [x] Keep US CPI index levels distinct from the already-calculated euro-area HICP annual rate.
- [x] Expose registry filters by region and provider through `GET /api/macro/series-registry`.
- [ ] Independently verify every provider series key and metadata against current official provider catalogues.
- [ ] Domain-review transformations, release calendars, vintage availability and cross-region comparability.
- [ ] Approve per-series freshness, lookback and directional thresholds before enabling quantitative regime scoring from registry entries.

**Registry status:** candidate/reference catalogue only. Presence in this registry does not mean a series is approved for quantitative scoring or that live ingestion is configured. Registry entries intentionally do not invent release timestamps, thresholds or cross-country equivalence.
