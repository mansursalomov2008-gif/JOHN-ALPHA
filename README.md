# JOHN ALPHA

**Global Macro Research & Trading Platform**

JOHN ALPHA is a research and risk-management platform designed to support disciplined, evidence-based macro trading. The initial development focus is EUR/USD, with multi-timeframe market structure and explicit risk controls.

## Core principles

- Preserve capital before pursuing returns.
- Separate observed data, derived metrics, and hypotheses.
- Never fabricate prices, news, economic releases, or trade signals.
- Require explicit confirmation before a trade setup is considered actionable.
- Support both BUY and SELL scenarios; allow **NO TRADE** as a valid outcome.
- Keep credentials and API keys out of source control.

## Initial modules

1. **Market Data** — validated market and macro data with timestamps and source metadata.
2. **Macro Analysis** — central banks, inflation, labor data, yields, DXY and event risk.
3. **Market Structure** — D1/H4/H1 context and M15 execution framework.
4. **Signal Research** — liquidity, BOS/CHoCH, displacement and FVG research.
5. **Risk Management** — position sizing, stop distance, exposure and risk limits.
6. **Backtesting** — reproducible tests with costs and out-of-sample evaluation.
7. **Reporting** — scenario plans, decision logs and performance analytics.

## Repository status

This repository currently contains the project foundation and architecture plan. No live trading, broker execution, or validated predictive model is implemented yet.

## Getting started

See [docs/architecture.md](docs/architecture.md) and [docs/roadmap.md](docs/roadmap.md).

## Safety

Use synthetic or historical data during development. Never commit API keys, passwords, account identifiers, broker tokens, or private trading credentials.
