# JOHN ALPHA — Политика рыночных данных

## Архитектура источников

- **EUR/USD:** поставщик ещё не выбран и не сертифицирован. До активации проверяются bid/ask, временные метки, M15, глубина истории, пропуски и права использования.
- **US10Y:** FRED DGS10 — ежедневная доходность 10-летних казначейских бумаг США. Это не DXY.
- **Макроэкономика США:** FRED и официальные публикации Федеральной резервной системы.
- **Еврозона:** ECB Data Portal SDMX 2.1.
- **DXY:** нужен отдельный разрешённый источник. Широкий торгово-взвешенный индекс доллара нельзя выдавать за DXY.
- **Хранилище:** PostgreSQL; наблюдения сохраняют источник, время загрузки и версионность.

## FRED

`FredClient` читает `FRED_API_KEY`, получает наблюдения по возрастанию дат с пагинацией и сохраняет дату наблюдения вместе с real-time start/end. Пропуск `.` преобразуется в `None`, а не в ноль. Real-time метаданные FRED не являются точным временем публикации внутри дня.

## ECB

`ECBClient` обращается к официальному ECB Data Portal SDMX 2.1 и получает CSV по явно заданным dataflow и series key. Сохраняются исходный период и измерения ряда; пропуски сохраняются как `None`. Частота ряда не теряется при приведении к дате: дневные, месячные и квартальные периоды хранятся в текстовом поле period.

## PostgreSQL и загрузка

- `PostgresMacroRepository.initialize()` создаёт таблицы `macro_observations` и `ecb_observations`.
- `upsert_many()` сохраняет FRED-версии по series/date/vintage/source.
- `upsert_ecb_many()` сохраняет ECB-периоды и dimensions JSONB.
- `ingest_fred_series(...)` загружает FRED в PostgreSQL.
- `ingest_ecb_series(...)` загружает ECB в PostgreSQL.
- `GET /market-data/storage/status` проверяет соединение без раскрытия реквизитов.

Секреты задаются через переменные окружения `FRED_API_KEY` и `DATABASE_URL`. Нельзя коммитить реальные ключи и пароли.

## Требование 10-летней истории

10 лет — целевое требование, а не подтверждённое покрытие. Для каждого ряда нужно проверить фактическую дату начала, пропуски, частоту, пересмотры, часовой пояс, торговые сессии и лицензионные ограничения. Дневная макростатистика не является внутридневной историей EUR/USD M15.

## Условия активации

Наличие ключа не подтверждает соединение или качество данных. Источник остаётся непроверенным, пока не пройдены проверки связи, схемы, покрытия и качества. Никакие торговые сигналы не должны строиться на отсутствующих или устаревших данных.

## Что остаётся

Реальные подключения FRED/ECB и PostgreSQL ещё требуют запуска в окружении с секретами и базой данных. Также остаются: аудит покрытия EUR/USD M15 за 10 лет, выбор лицензированного FX-поставщика, источник DXY, календарь релизов, мониторинг и end-to-end тесты.


## EUR/USD historical engine

`historical.py` provides a provider-neutral CSV import contract for OHLCV candles. Input columns are `timestamp,open,high,low,close,volume`; timestamps must carry an explicit timezone and are normalized to UTC. Prices must be positive, OHLC ranges internally consistent, and volume non-negative.

`audit_history()` reports duplicate timestamps and missing expected intervals without filling gaps. `aggregate_candles()` can aggregate lower-timeframe bars into UTC-aligned M15 candles using first open, maximum high, minimum low, last close and summed volume.

### Provider selection and licensing

Dukascopy / dukascopy-node is a candidate for research ingestion, not an approved production source. Before importing or redistributing data, confirm current terms, permitted use, redistribution rights, and whether the intended use is personal research or commercial platform operation. No provider-specific downloader or production entitlement is enabled yet.

### Ten-year coverage acceptance

A ten-year claim is accepted only after a reproducible audit records: first/last timestamp, expected trading-session calendar, missing bars, duplicates, invalid OHLC rows, timezone convention, symbol/instrument definition, bid/ask versus mid-price basis, and licensing status. Weekends, market holidays and documented session breaks must not be counted as missing bars. The current audit utility is a raw interval checker and still needs a forex trading-calendar layer before certifying coverage.
