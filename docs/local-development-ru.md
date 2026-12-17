# Локальный запуск JOHN ALPHA

## Требования

- Python 3.11 или новее.
- Docker Compose (для локальной PostgreSQL).
- Бесплатный API-ключ FRED для загрузки макроэкономических данных.

## Установка

1. Создайте виртуальное окружение: `python -m venv .venv`.
2. Активируйте его и установите проект: `pip install -e ".[dev]"`.
3. Скопируйте `.env.example` в `.env` и задайте `FRED_API_KEY` и локальный `DATABASE_URL`.
4. Задайте `POSTGRES_PASSWORD` в локальном окружении терминала. Не добавляйте реальные секреты в Git.
5. Запустите базу: `docker compose up -d postgres`.
6. Запустите API: `uvicorn john_alpha.main:app --app-dir src --reload`.
7. Проверьте `/health`, `/market-data/status` и `/market-data/storage/status`.
8. Примените схему через `PostgresMacroRepository().initialize()` из Python перед первой загрузкой.

## Тесты

Запустите `pytest`. GitHub Actions также выполняет тесты при push в основную ветку и при pull request.

## Безопасность

Не публикуйте `.env`, пароли PostgreSQL или ключи API. Порт PostgreSQL привязан к localhost. Не используйте демонстрационные реквизиты в публичной или производственной среде.
