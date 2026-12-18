-- JOHN ALPHA: immutable macro observation vintages.
-- Apply manually to PostgreSQL before enabling POST /api/macro/history/observations.

CREATE TABLE IF NOT EXISTS macro_observations (
    series_id          VARCHAR(80) NOT NULL,
    observation_period VARCHAR(10) NOT NULL,
    value              NUMERIC(28, 10) NOT NULL,
    unit               VARCHAR(40) NOT NULL,
    source_name        VARCHAR(120) NOT NULL,
    source_url         TEXT NOT NULL,
    vintage_at         TIMESTAMPTZ NOT NULL,
    retrieved_at       TIMESTAMPTZ NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT macro_observations_vintage_pk
        PRIMARY KEY (series_id, observation_period, vintage_at, source_name)
);

CREATE INDEX IF NOT EXISTS macro_observations_series_period_idx
    ON macro_observations (series_id, observation_period);

CREATE INDEX IF NOT EXISTS macro_observations_retrieved_idx
    ON macro_observations (retrieved_at DESC);

COMMENT ON TABLE macro_observations IS
    'Append-only macroeconomic observations; each source vintage is retained.';
COMMENT ON COLUMN macro_observations.vintage_at IS
    'Timestamp when this value/version became publicly available, not ingestion time.';
COMMENT ON COLUMN macro_observations.retrieved_at IS
    'Timestamp when JOHN ALPHA retrieved this version from the source.';
