-- JOHN ALPHA macro observation schema. Safe to apply repeatedly.
CREATE TABLE IF NOT EXISTS macro_observations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    series_id TEXT NOT NULL,
    observation_date DATE NOT NULL,
    value NUMERIC,
    realtime_start DATE NOT NULL,
    realtime_end DATE NOT NULL,
    source TEXT NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_macro_observation_vintage UNIQUE
      (series_id, observation_date, realtime_start, source)
);
CREATE INDEX IF NOT EXISTS ix_macro_observations_series_date
  ON macro_observations (series_id, observation_date);

-- ECB observation periods remain TEXT because they may be daily, monthly or quarterly.
CREATE TABLE IF NOT EXISTS ecb_observations (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    series_key TEXT NOT NULL,
    period TEXT NOT NULL,
    value NUMERIC,
    dimensions JSONB NOT NULL DEFAULT '{}'::jsonb,
    source TEXT NOT NULL,
    retrieved_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_ecb_observation UNIQUE (series_key, period, source)
);
CREATE INDEX IF NOT EXISTS ix_ecb_observations_series_period
  ON ecb_observations (series_key, period);
