"""Macro history coverage and quality diagnostics."""
from datetime import date, datetime
from typing import Literal
import re

from pydantic import BaseModel, ConfigDict, Field

Frequency = Literal["monthly", "quarterly", "daily"]


class MacroCoverageRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_ids: list[str] = Field(min_length=1, max_length=50)
    start_period: str = Field(min_length=7, max_length=10)
    end_period: str = Field(min_length=7, max_length=10)
    frequency: Frequency = "monthly"


class MacroSeriesCoverage(BaseModel):
    series_id: str
    expected_periods: int
    observed_periods: int
    missing_periods: list[str]
    coverage_percent: float
    first_observed_period: str | None
    last_observed_period: str | None
    multiple_source_periods: list[str]
    vintage_rows: int
    oldest_vintage_at: datetime | None
    latest_vintage_at: datetime | None
    status: Literal["complete", "incomplete", "no_data"]


class MacroCoverageReport(BaseModel):
    start_period: str
    end_period: str
    frequency: Frequency
    series: list[MacroSeriesCoverage]
    overall_status: Literal["complete", "incomplete"]
    backtest_ready: bool
    caveat: str = (
        "Покрытие означает наличие хотя бы одной сохранённой версии периода. "
        "Оно не подтверждает точность релизного времени, лицензию источника "
        "или пригодность данных для конкретной стратегии."
    )


def _period_date(value: str, frequency: Frequency) -> date:
    if frequency == "monthly":
        if not re.fullmatch(r"\d{4}-\d{2}", value):
            raise ValueError("Для monthly используйте YYYY-MM")
        try:
            return date.fromisoformat(value + "-01")
        except ValueError as exc:
            raise ValueError("Недопустимый месячный период") from exc
    if frequency == "quarterly":
        match = re.fullmatch(r"(\d{4})-Q([1-4])", value)
        if not match:
            raise ValueError("Для quarterly используйте YYYY-Qn")
        return date(int(match.group(1)), (int(match.group(2)) - 1) * 3 + 1, 1)
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        raise ValueError("Для daily используйте YYYY-MM-DD")
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise ValueError("Недопустимый дневной период") from exc


def _period_label(value: date, frequency: Frequency) -> str:
    if frequency == "monthly":
        return value.strftime("%Y-%m")
    if frequency == "quarterly":
        return f"{value.year}-Q{(value.month - 1) // 3 + 1}"
    return value.isoformat()


def _next_period(value: date, frequency: Frequency) -> date:
    if frequency == "monthly":
        return date(value.year + (value.month == 12), value.month % 12 + 1, 1)
    if frequency == "quarterly":
        month = value.month + 3
        return date(value.year + (month > 12), (month - 1) % 12 + 1, 1)
    from datetime import timedelta
    return value + timedelta(days=1)


def expected_periods(start_period: str, end_period: str, frequency: Frequency) -> list[str]:
    start = _period_date(start_period, frequency)
    end = _period_date(end_period, frequency)
    if start > end:
        raise ValueError("start_period не может быть позже end_period")
    result: list[str] = []
    current = start
    while current <= end:
        result.append(_period_label(current, frequency))
        if len(result) > 5000:
            raise ValueError("Диапазон превышает 5000 периодов")
        current = _next_period(current, frequency)
    return result


def assess_macro_coverage(
    database_url: str,
    *,
    request: MacroCoverageRequest,
) -> MacroCoverageReport:
    """Compare expected calendar periods with stored vintages at the latest saved vintage."""
    if not database_url.strip():
        raise ValueError("DATABASE_URL не настроен")
    expected = expected_periods(request.start_period, request.end_period, request.frequency)
    normalized: list[str] = []
    for raw in request.series_ids:
        item = raw.strip().upper()
        if not item or not re.fullmatch(r"[A-Z0-9_.-]+", item):
            raise ValueError("Некорректный идентификатор макросерии")
        if item not in normalized:
            normalized.append(item)

    try:
        import psycopg
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError("Установите зависимости проекта, включая psycopg") from exc

    query = """
        SELECT series_id, observation_period,
               COUNT(DISTINCT source_name) AS source_count,
               COUNT(*) AS vintage_rows,
               MIN(vintage_at) AS oldest_vintage_at,
               MAX(vintage_at) AS latest_vintage_at
        FROM macro_observations
        WHERE series_id = ANY(%s)
          AND observation_period >= %s
          AND observation_period <= %s
        GROUP BY series_id, observation_period
        ORDER BY series_id, observation_period
    """
    with psycopg.connect(database_url) as connection:
        with connection.cursor() as cursor:
            cursor.execute(query, (normalized, request.start_period, request.end_period))
            rows = cursor.fetchall()

    by_series: dict[str, dict[str, tuple[int, int, datetime, datetime]]] = {
        key: {} for key in normalized
    }
    for series_id, period, source_count, vintage_rows, oldest_vintage, latest_vintage in rows:
        by_series.setdefault(series_id, {})[period] = (
            source_count, vintage_rows, oldest_vintage, latest_vintage
        )

    reports: list[MacroSeriesCoverage] = []
    for series_id in normalized:
        stored = by_series.get(series_id, {})
        observed = sorted(set(expected).intersection(stored))
        missing = [period for period in expected if period not in stored]
        multiple_sources = [
            period for period in observed if stored[period][0] > 1
        ]
        vintage_rows = sum(stored[period][1] for period in observed)
        vintage_dates = [
            stamp
            for period in observed
            for stamp in (stored[period][2], stored[period][3])
            if stamp is not None
        ]
        oldest_vintage = min(vintage_dates) if vintage_dates else None
        latest_vintage = max(vintage_dates) if vintage_dates else None
        count = len(observed)
        percent = round(count / len(expected) * 100, 2) if expected else 0.0
        status = "no_data" if count == 0 else ("complete" if not missing else "incomplete")
        reports.append(MacroSeriesCoverage(
            series_id=series_id,
            expected_periods=len(expected),
            observed_periods=count,
            missing_periods=missing,
            coverage_percent=percent,
            first_observed_period=observed[0] if observed else None,
            last_observed_period=observed[-1] if observed else None,
            multiple_source_periods=multiple_sources,
            vintage_rows=vintage_rows,
            oldest_vintage_at=oldest_vintage,
            latest_vintage_at=latest_vintage,
            status=status,
        ))

    ready = bool(reports) and all(item.status == "complete" for item in reports)
    return MacroCoverageReport(
        start_period=request.start_period,
        end_period=request.end_period,
        frequency=request.frequency,
        series=reports,
        overall_status="complete" if ready else "incomplete",
        backtest_ready=ready,
    )
