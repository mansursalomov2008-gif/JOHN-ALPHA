# Market Data Engine

This package contains normalized market models, provider status, FRED retrieval, quality checks and PostgreSQL persistence primitives.

- `fred.py`: FRED observations client with pagination and vintage metadata.
- `storage.py`: PostgreSQL repository with idempotent vintage-aware upserts.
- `ingestion.py`: orchestration from FRED into PostgreSQL.
- `validation.py`: quote freshness and timestamp checks.

Configure `FRED_API_KEY` and `DATABASE_URL` in the runtime environment. Never commit secrets. The application does not claim a provider or database is active until connectivity has been verified.
