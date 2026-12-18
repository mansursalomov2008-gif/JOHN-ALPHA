"""Fail-closed quality gates for point-in-time macro regime inputs."""
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from john_alpha.macro_dataset import PointInTimeMacroDataset


Frequency = Literal["monthly", "quarterly", "daily"]


class MacroSeriesRequirement(BaseModel):
    model_config = ConfigDict(extra="forbid")
    series_id: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=40)
    frequency: Frequency
    max_age_days: int = Field(ge=0, le=3650)


class MacroDatasetQualityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    requirements: list[MacroSeriesRequirement] = Field(min_length=1, max_length=50)


class MacroSeriesQuality(BaseModel):
    series_id: str
    status: Literal["ready", "missing", "unit_mismatch", "frequency_mismatch", "stale", "source_conflict"]
    observed_unit: str | None = None
    observed_frequency: str | None = None
    latest_observation_period: str | None = None
    age_days: int | None = None
    sources: list[str] = Field(default_factory=list)
    issues: list[str] = Field(default_factory=list)


class MacroDatasetQualityReport(BaseModel):
    as_of: datetime
    ready: bool
    series: list[MacroSeriesQuality]
    caveat: str = (
        "Проверка подтверждает только формальные требования к указанным сериям. "
        "Она не подтверждает экономическую сопоставимость, корректность методологии "
        "или пригодность данных для торгового решения."
    )


def _period_end(value: str, frequency: Frequency) -> date:
    if frequency == "monthly":
        parsed = date.fromisoformat(value + "-01")
        if len(value) != 7:
            raise ValueError("Для monthly ожидается YYYY-MM")
        if parsed.month == 12:
            return date(parsed.year, 12, 31)
        return date(parsed.year, parsed.month + 1, 1).fromordinal(
            date(parsed.year, parsed.month + 1, 1).toordinal() - 1
        )
    if frequency == "quarterly":
        if len(value) != 7 or value[4:6] != "-Q" or value[-1] not in "1234":
            raise ValueError("Для quarterly ожидается YYYY-Qn")
        year, quarter = int(value[:4]), int(value[-1])
        month = quarter * 3
        if month == 12:
            return date(year, 12, 31)
        return date(year, month + 1, 1).fromordinal(date(year, month + 1, 1).toordinal() - 1)
    if len(value) != 10:
        raise ValueError("Для daily ожидается YYYY-MM-DD")
    return date.fromisoformat(value)


def assess_macro_dataset_quality(
    dataset: PointInTimeMacroDataset,
    request: MacroDatasetQualityRequest,
) -> MacroDatasetQualityReport:
    """Validate required series without guessing units, frequency or freshness limits."""
    reports: list[MacroSeriesQuality] = []
    as_of_date = dataset.as_of.date()

    for requirement in request.requirements:
        series_id = requirement.series_id.strip().upper()
        rows = [item for item in dataset.observations if item.series_id == series_id]
        issues: list[str] = []
        if not rows:
            reports.append(MacroSeriesQuality(
                series_id=series_id, status="missing",
                issues=["Нет наблюдений этой серии в Point-in-Time dataset."],
            ))
            continue

        units = sorted({item.unit for item in rows})
        if units != [requirement.unit]:
            issues.append(
                f"Ожидалась единица '{requirement.unit}', получены: {', '.join(units)}."
            )

        def detect_frequency(period: str) -> str:
            if "-Q" in period:
                return "quarterly"
            if len(period) == 7:
                return "monthly"
            if len(period) == 10:
                return "daily"
            return "unknown"

        frequencies = sorted({detect_frequency(item.observation_period) for item in rows})
        if frequencies != [requirement.frequency]:
            issues.append(
                f"Ожидалась частота '{requirement.frequency}', получены: {', '.join(frequencies)}."
            )

        latest_period = max(item.observation_period for item in rows)
        latest_rows = [item for item in rows if item.observation_period == latest_period]
        latest_values = {(item.value, item.unit) for item in latest_rows}
        if len(latest_values) > 1:
            issues.append("Источники расходятся по значению последнего периода.")
        if len(latest_values) > 1:
            status = "source_conflict"
        elif units != [requirement.unit]:
            status = "unit_mismatch"
        elif frequencies != [requirement.frequency]:
            status = "frequency_mismatch"
        else:
            period_date = _period_end(latest_period, requirement.frequency)
            age_days = (as_of_date - period_date).days
            if age_days < 0:
                issues.append("Период наблюдения позже даты среза.")
                status = "stale"
            elif age_days > requirement.max_age_days:
                issues.append(
                    f"Данные устарели: {age_days} дней при допустимом максимуме "
                    f"{requirement.max_age_days}."
                )
                status = "stale"
            else:
                status = "ready"

        if "age_days" not in locals():
            age_days = None
        reports.append(MacroSeriesQuality(
            series_id=series_id,
            status=status,
            observed_unit=", ".join(units),
            observed_frequency=", ".join(frequencies),
            latest_observation_period=latest_period,
            age_days=age_days,
            sources=sorted({item.source_name for item in rows}),
            issues=issues,
        ))
        age_days = None

    return MacroDatasetQualityReport(
        as_of=dataset.as_of,
        ready=bool(reports) and all(item.status == "ready" for item in reports),
        series=reports,
    )
