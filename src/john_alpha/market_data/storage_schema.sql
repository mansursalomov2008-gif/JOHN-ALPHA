-- JOHN ALPHA macro observation store. Safe to apply repeatedly.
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
