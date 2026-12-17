# EUR/USD Historical Feed — Dukascopy adapter

## Назначение
Для исследовательского импорта исторических свечей EUR/USD добавлен адаптер
к CLI `dukascopy-node`. Поддерживаются M15, bid/ask и CSV.

Документация:
- https://www.dukascopy-node.app/quick-start
- https://www.dukascopy-node.app/config/node
- https://www.dukascopy-node.app/instrument/eurusd

## Требования
Python 3.11+, Node.js/npm (npx), сеть и зависимости JOHN ALPHA.

## Пример запуска
```bash
python -c "from john_alpha.market_data.dukascopy import download_eurusd_history; print(download_eurusd_history(start_date='2016-01-01', end_date='2026-01-01', timeframe='m15', price_type='bid'))"
```
Дата окончания исключается из диапазона. Для моделирования спреда скачивайте
bid и ask отдельно: bid-свечи сами по себе не содержат ask.

## Проверка и ограничения
После скачивания CSV прогоняется через исторический импортёр и Forex Calendar.
Выходные и праздники нельзя ошибочно считать пропущенными торговыми свечами.

Это исследовательский адаптер к сторонней open-source библиотеке, не официальный
продукт Dukascopy Bank SA. Бесплатное получение не подтверждает права на
коммерческое хранение, использование или перераспространение. До юридической
проверки источник не считается production-approved. Адаптер не создаёт live
quotes и не доказывает 10-летнее покрытие, пока файл не загружен и не проверен.


## Оркестратор загрузки M1 и построения таймфреймов

Добавлен единый командный сценарий: он запрашивает у адаптера EUR/USD M1 Bid, проверяет наличие непустого файла и строит производные M5, M15, M30, H1, H4, D1, W1 и MN1.

Пример:

```bash
python -m john_alpha.market_data.ingest_dukascopy --from 2016-01-01 --to 2026-01-01 --output-dir data/eurusd --manifest data/eurusd/ingestion-report.json
```

Команда требует установленного Node.js/npm (npx), сетевого доступа и подтверждённого формата CSV. Она не запускает автоматическую загрузку при старте API и не объявляет данные production-approved. Сначала рекомендуется проверить небольшой диапазон дат и изучить CSV/отчёт. Не загружайте bid как будто это mid или ask; для спреда нужны согласованные Bid/Ask источники и синхронизация.

Пока календарь торговых сессий не валидирован, статус производных свечей остаётся `needs_fx_calendar_review`.
