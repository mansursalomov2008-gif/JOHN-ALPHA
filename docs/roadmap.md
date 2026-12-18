# JOHN ALPHA — Development Roadmap

## Phase 0 — Foundation
- [x] Create repository and project documentation.
- [x] Define module boundaries and safety principles.
- [ ] Agree on technical stack and supported data providers.
- [ ] Define data schemas and configuration conventions.

## Phase 1 — Reliable data layer
- [ ] EUR/USD historical and streaming data adapter.
- [ ] Economic-calendar and central-bank event adapter.
- [ ] DXY and US10Y data sources.
- [x] Core quote validation, UTC timestamp normalization, freshness checks and provider provenance contracts.\n- [ ] Live provider connectivity, data freshness monitoring and ten-year coverage verification.

## Phase 2 — Research and analytics
- [x] Rule-based Macro Regime Engine API from explicit analyst inputs; no fabricated live data.
- [ ] Macro regime dashboard.
- [ ] D1/H4/H1 context and M15 market-structure calculations.
- [ ] Liquidity/BOS/CHoCH/FVG research components.
- [ ] Event-risk and volatility context.

## Phase 3 — Risk engine
- [x] Position sizing and stop-distance calculations (API + Russian UI calculator).
- [x] Configurable account-level daily, total and trailing drawdown guardrails (API + Russian UI).
- [x] Deterministic gross/net exposure and stop-risk guardrails.\n- [x] User-defined linear portfolio stress scenarios.\n- [x] Sample Pearson correlation matrix from aligned user-supplied returns.\n- [ ] Automated factor exposure and nonlinear risk models.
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

The repository now contains tested position sizing, portfolio exposure, drawdown guardrails, user-defined linear stress testing and sample correlation analysis, with Russian UI panels. Provider readiness is surfaced from the API, but market feeds, automatic account equity and AI model connectivity are not yet live. No order execution capability exists at this stage.
