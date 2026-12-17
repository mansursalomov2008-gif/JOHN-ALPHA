# JOHN ALPHA — Multi-Timeframe Data Model

## Canonical timeframe stack

The platform's canonical FX timeframe set is:

- Intraday: M1, M5, M15, M30, H1, H4
- Higher timeframe: D1, W1, MN1

M15 is the primary execution-analysis timeframe for the initial EUR/USD workflow. H1/H4/D1 provide directional context; M1/M5/M30 and W1/MN1 support execution detail and broader structure.

## Source-of-truth policy

Where the selected provider and licence permit it, retain the finest validated raw resolution (target: M1) as immutable source data. Build higher timeframes from that raw series so that all derived bars share provenance and can be regenerated. Never attempt to reconstruct M1 from M15: information lost during aggregation cannot be recovered.

Each stored bar must retain at least instrument, timeframe, UTC open timestamp, OHLC, volume/tick-volume semantics, bid/ask or mid basis, provider, ingestion timestamp, and quality status. Do not combine bid and ask observations into a synthetic price without explicitly labelling the calculation.

## Calendar and session policy

All timestamps are normalized to UTC. The current calendar utility aligns intraday bars to UTC clock boundaries, weeks to Monday UTC, and months to the first UTC calendar day. These are technical bucket boundaries only.

They are NOT yet a certified FX trading calendar. Before certifying D1/W1/MN1 history or counting missing bars, implement and validate the chosen FX session convention, broker/provider daily rollover, daylight-saving transitions, weekends, holidays, and exceptional market closures. Never classify a closed-market interval as a data outage.

## Acceptance gates

A dataset is not production-approved until it passes:
1. Provider terms and commercial/redistribution rights review.
2. Instrument and price-basis verification.
3. Actual coverage report for every requested timeframe.
4. Duplicate, missing-session, invalid-OHLC and stale-data checks.
5. UTC and session-boundary verification.
6. Reproducible import and aggregation tests.

Ten years of history remains a target, not a claim of data already downloaded or validated.


## Implemented candle pipeline

The current implementation includes:

- `Candle`: immutable OHLCV record with timezone normalization and OHLC validation.
- `aggregate_to_timeframe(...)`: UTC-calendar aggregation for M1, M5, M15, M30, H1, H4, D1, W1 and MN1.
- `write_ohlcv_csv(...)`: deterministic UTC CSV export.
- `build_timeframes.py`: CLI that reads a validated M1 CSV and writes nine timeframe files plus an audit manifest.

Example:

```bash
python -m john_alpha.market_data.build_timeframes data/raw/eurusd_m1.csv --output-dir data/derived/eurusd --manifest data/derived/eurusd/manifest.json
```

The pipeline does not fill missing bars, infer absent prices, or certify data coverage. Its D1/W1/MN1 bars currently use UTC calendar boundaries. A broker/provider-specific FX session calendar, DST and holiday rules must be added before production use.
