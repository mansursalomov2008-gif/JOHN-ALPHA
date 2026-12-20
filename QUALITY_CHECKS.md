# Проверка качества JOHN ALPHA

Перед слиянием изменений в `main` должны успешно завершиться все проверки:

```bash
python -m compileall -q src tests
ruff check src tests
pytest
```

GitHub Actions запускает эти проверки при push в ветку `maintenance/ruff-cleanup`, при pull request в `main` и вручную через вкладку Actions.

Пока все три шага не завершились успешно, изменения не следует переносить в основную ветку.
