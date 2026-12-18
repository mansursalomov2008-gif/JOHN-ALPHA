# US vs Euro Area Macro Differentials

## Purpose
The comparison endpoint combines the FRED and ECB snapshots into two explicit cross-region spreads:
1. Effective Federal Funds Rate minus ECB deposit facility rate.
2. US CPI year-over-year change, calculated from the CPI index, minus Euro Area HICP annual inflation rate.

## CPI YoY calculation
For the latest CPI observation, the adapter searches for the exact same calendar month in the previous year and computes:

`(latest CPI index / prior-year same-month CPI index - 1) × 100`

The value remains null if the exact comparison period is unavailable. No monthly change is relabeled as annual inflation.

## Interpretation controls
- Policy spread compares two different operational rates, not identical instruments.
- CPI and HICP have different methodology and publication schedules.
- Each side's observation date is returned alongside its value.
- The differential is US minus euro area.
- No direct EUR/USD BUY/SELL signal is produced.
- Real rates, OIS expectations, forward curves, term premia, risk premia and positioning are not yet included.

## API
`GET /api/macro/transatlantic/overview`

The endpoint requires a configured server-side FRED API key and a successful response from both providers. ECB Data Portal access does not require an API key.
