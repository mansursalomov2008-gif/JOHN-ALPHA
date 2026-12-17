# Initial Technical Stack

## Selected foundation

- Python 3.11+ — research, analytics, and risk calculations.
- FastAPI — typed HTTP API and OpenAPI documentation.
- Pydantic — validation and configuration.
- pytest — automated tests.
- Ruff — linting and formatting.

## Planned, not yet integrated

- PostgreSQL — persistence for normalized market data, events, analysis runs, and audit records.
- SQLAlchemy and Alembic — database access and migrations.
- Redis — optional caching/background coordination if justified by workload.
- Market-data adapters — providers to be selected after reviewing licensing, coverage, latency, and cost.

## Engineering rules

1. Keep provider-specific code behind adapters.
2. Store timestamps in UTC and retain source/retrieval metadata.
3. Validate data before calculations.
4. Keep financial calculations independently testable.
5. Do not add broker execution until research, risk controls, and safeguards are validated.
6. Never store secrets in Git.
