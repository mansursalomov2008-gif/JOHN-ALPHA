# JOHN ALPHA — Architecture

## 1. Product objective

Build a modular research and decision-support platform for global macro markets. The first instrument scope is EUR/USD. The platform must explain the evidence behind each assessment and must be able to return NO TRADE when evidence is incomplete or conflicting.

## 2. High-level data flow

1. **Ingestion:** collect market prices, economic-calendar events, central-bank releases and macro series from explicitly configured providers.
2. **Validation:** check timestamps, missing values, duplicates, units, timezone and source provenance.
3. **Feature generation:** calculate returns, volatility, yield differentials, trend context and technical structure.
4. **Analysis:** combine macro regime, USD conditions and multi-timeframe market structure.
5. **Scenario engine:** formulate conditional BUY and SELL plans, including invalidation.
6. **Risk engine:** calculate position size from account equity, risk budget, stop distance and instrument specifications.
7. **Audit/reporting:** store inputs, assumptions, outputs and decision timestamps for reproducibility.

## 3. Initial module boundaries

- `market_data`: provider interfaces, normalized schemas and validation.
- `macro`: Fed/ECB policy, inflation, labor, rates, DXY and US Treasury yields.
- `market_structure`: D1/H4/H1 context and M15 execution observations.
- `signals`: liquidity sweeps, BOS, CHoCH, displacement and FVG research.
- `risk`: sizing, exposure limits, event-risk controls and trade invalidation.
- `backtesting`: historical simulation, transaction costs and out-of-sample tests.
- `reporting`: scenario reports, trade journal and performance metrics.

## 4. Decision contract

Every proposed setup should include:

- Data timestamp and source status.
- Fundamental and macro context.
- D1/H4/H1 directional context and M15 trigger evidence.
- BUY and SELL conditions, or a clear explanation of why one side is not viable.
- Entry condition, stop-loss logic, take-profit logic and risk/reward.
- Position size inputs and calculated risk.
- Upcoming event risk.
- Invalidation conditions.
- Final state: BUY SETUP, SELL SETUP, or NO TRADE.

A setup is not an instruction to execute. Broker execution remains out of scope until separately specified, tested and explicitly authorized.

## 5. Non-functional requirements

- Reproducible calculations and deterministic tests.
- UTC timestamps internally; explicit display timezone in reports.
- No silent substitution for missing or stale data.
- Structured logs and auditable decision records.
- Secrets supplied through environment variables or a secret manager, never committed.
- Provider adapters must identify source, retrieval time and licensing constraints.

## 6. Validation before live use

Backtests must account for spread, commissions, slippage, look-ahead bias and survivorship/data-selection bias where applicable. Evaluate out-of-sample performance and stress periods. No strategy should be described as profitable or production-ready without evidence.
