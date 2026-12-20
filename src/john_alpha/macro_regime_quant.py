"""Quantitative macro regime classification from quality-gated point-in-time observations."""
from datetime import UTC, datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from john_alpha.macro_dataset import PointInTimeMacroDataset
from john_alpha.macro_dataset_quality import (
    MacroDatasetQualityReport,
    MacroDatasetQualityRequest,
    MacroSeriesRequirement,
    assess_macro_dataset_quality,
)

Frequency = Literal["monthly", "quarterly", "daily"]
FactorDirection = Literal["higher_is_stronger", "lower_is_stronger"]


class MacroIndicatorSpec(BaseModel):
    """Explicit transformation contract for one raw macro series."""

    model_config = ConfigDict(extra="forbid")
    series_id: str = Field(min_length=1, max_length=80)
    unit: str = Field(min_length=1, max_length=40)
    frequency: Frequency
    max_age_days: int = Field(ge=0, le=3650)
    direction: FactorDirection
    min_abs_change: Decimal = Field(default=Decimal("0"), ge=0)
    lookback_periods: int = Field(default=1, ge=1, le=24)


class MacroQuantRegimeRequest(BaseModel):
    """A fully explicit, reproducible macro regime specification."""

    model_config = ConfigDict(extra="forbid")
    as_of: datetime
    growth_indicators: list[MacroIndicatorSpec] = Field(min_length=1, max_length=20)
    inflation_indicators: list[MacroIndicatorSpec] = Field(min_length=1, max_length=20)

    @model_validator(mode="after")
    def validate_request(self) -> "MacroQuantRegimeRequest":
        if self.as_of.tzinfo is None or self.as_of.utcoffset() is None:
            raise ValueError("as_of должен содержать часовой пояс")
        self.as_of = self.as_of.astimezone(UTC)
        ids = [item.series_id.strip().upper() for item in self.growth_indicators + self.inflation_indicators]
        if len(ids) != len(set(ids)):
            raise ValueError("Одна серия не может повторяться в нескольких индикаторах")
        return self


class MacroIndicatorResult(BaseModel):
    series_id: str
    state: Literal["positive", "stable", "negative", "mixed", "insufficient_data"]
    latest_period: str | None = None
    comparison_period: str | None = None
    latest_value: Decimal | None = None
    comparison_value: Decimal | None = None
    absolute_change: Decimal | None = None
    source_names: list[str] = Field(default_factory=list)
    explanation_ru: str


class MacroQuantRegimeResult(BaseModel):
    as_of: datetime
    status: Literal["ready", "insufficient_data"]
    regime: Literal[
        "GOLDILOCKS", "REFLATION", "STAGFLATION_RISK",
        "GROWTH_SLOWDOWN", "MIXED", "INSUFFICIENT_DATA",
    ]
    growth_state: Literal["accelerating", "stable", "slowing"] | None = None
    inflation_state: Literal["rising", "stable", "falling"] | None = None
    growth_indicators: list[MacroIndicatorResult]
    inflation_indicators: list[MacroIndicatorResult]
    quality: MacroDatasetQualityReport
    caveats: list[str]


def _period_ordinal(period: str, frequency: Frequency) -> int:
    """Return a sortable calendar ordinal for strict lookback continuity checks."""
    if frequency == "monthly":
        year, month = (int(part) for part in period.split("-"))
        return year * 12 + month
    if frequency == "quarterly":
        year, quarter = period.split("-Q")
        return int(year) * 4 + int(quarter)
    return datetime.fromisoformat(period).date().toordinal()


def _calculate_indicator(
    dataset: PointInTimeMacroDataset,
    spec: MacroIndicatorSpec,
) -> MacroIndicatorResult:
    series_id = spec.series_id.strip().upper()
    rows = [row for row in dataset.observations if row.series_id == series_id]
    if any(row.vintage_at > dataset.as_of for row in rows):
        return MacroIndicatorResult(
            series_id=series_id,
            state="insufficient_data",
            explanation_ru="Обнаружена версия данных позже даты Point-in-Time среза.",
        )

    by_period: dict[str, set[Decimal]] = {}
    sources: set[str] = set()
    for row in rows:
        by_period.setdefault(row.observation_period, set()).add(row.value)
        sources.add(row.source_name)
    if any(len(values) != 1 for values in by_period.values()):
        return MacroIndicatorResult(
            series_id=series_id,
            state="insufficient_data",
            source_names=sorted(sources),
            explanation_ru="Источники расходятся по одному или нескольким историческим периодам; серия исключена из расчёта.",
        )

    periods = sorted(by_period)
    required_index = spec.lookback_periods
    if len(periods) <= required_index:
        return MacroIndicatorResult(
            series_id=series_id,
            state="insufficient_data",
            source_names=sorted(sources),
            explanation_ru=(
                f"Недостаточно истории: требуется минимум {required_index + 1} "
                "различных периодов."
            ),
        )

    latest_period = periods[-1]
    comparison_period = periods[-1 - required_index]
    if spec.frequency != "daily":
        latest_ordinal = _period_ordinal(latest_period, spec.frequency)
        comparison_ordinal = _period_ordinal(comparison_period, spec.frequency)
        if latest_ordinal - comparison_ordinal != required_index:
            return MacroIndicatorResult(
                series_id=series_id,
                state="insufficient_data",
                latest_period=latest_period,
                comparison_period=comparison_period,
                source_names=sorted(sources),
                explanation_ru=(
                    "В истории есть пропущенные календарные периоды между "
                    "последним и сравнительным наблюдениями; lookback не является "
                    "непрерывным, поэтому изменение не рассчитывается."
                ),
            )
    latest_value = next(iter(by_period[latest_period]))
    comparison_value = next(iter(by_period[comparison_period]))
    change = latest_value - comparison_value
    if spec.direction == "lower_is_stronger":
        change = -change

    if change > spec.min_abs_change:
        state = "positive"
    elif change < -spec.min_abs_change:
        state = "negative"
    else:
        state = "stable"

    return MacroIndicatorResult(
        series_id=series_id,
        state=state,
        latest_period=latest_period,
        comparison_period=comparison_period,
        latest_value=latest_value,
        comparison_value=comparison_value,
        absolute_change=latest_value - comparison_value,
        source_names=sorted(sources),
        explanation_ru=(
            f"Изменение от {comparison_period} до {latest_period}: "
            f"{latest_value - comparison_value} {spec.unit}; "
            f"направление нормализовано по явно заданному правилу."
        ),
    )


def _aggregate_state(
    results: list[MacroIndicatorResult],
    positive: str,
    negative: str,
) -> str:
    states = {item.state for item in results}
    if "insufficient_data" in states or "mixed" in states:
        return "insufficient_data" if "insufficient_data" in states else "mixed"
    if states == {"positive"}:
        return positive
    if states == {"negative"}:
        return negative
    if states == {"stable"}:
        return "stable"
    return "mixed"


def classify_quantitative_macro_regime(
    dataset: PointInTimeMacroDataset,
    request: MacroQuantRegimeRequest,
) -> MacroQuantRegimeResult:
    """Fail closed unless all series pass quality and point-in-time integrity checks."""
    if dataset.as_of.astimezone(UTC) != request.as_of:
        raise ValueError("Дата dataset.as_of должна совпадать с request.as_of")

    specs = request.growth_indicators + request.inflation_indicators
    quality_request = MacroDatasetQualityRequest(
        requirements=[
            MacroSeriesRequirement(
                series_id=spec.series_id,
                unit=spec.unit,
                frequency=spec.frequency,
                max_age_days=spec.max_age_days,
            )
            for spec in specs
        ]
    )
    quality = assess_macro_dataset_quality(dataset, quality_request)
    future_vintages = [
        row.series_id for row in dataset.observations if row.vintage_at > dataset.as_of
    ]
    if future_vintages:
        quality.ready = False
        quality.caveat += " Обнаружены vintages позже даты среза; расчёт заблокирован."
    if dataset.truncated:
        quality.ready = False
        quality.caveat += " Dataset обрезан лимитом; расчёт заблокирован."

    if not quality.ready:
        return MacroQuantRegimeResult(
            as_of=request.as_of,
            status="insufficient_data",
            regime="INSUFFICIENT_DATA",
            growth_indicators=[],
            inflation_indicators=[],
            quality=quality,
            caveats=[
                "Количественная классификация заблокирована: обязательные проверки данных не пройдены.",
                "Результат не является торговым сигналом.",
            ],
        )

    growth_results = [
        _calculate_indicator(dataset, spec) for spec in request.growth_indicators
    ]
    inflation_results = [
        _calculate_indicator(dataset, spec) for spec in request.inflation_indicators
    ]
    growth_state = _aggregate_state(growth_results, "accelerating", "slowing")
    inflation_state = _aggregate_state(inflation_results, "rising", "falling")

    if "insufficient_data" in (growth_state, inflation_state):
        status = "insufficient_data"
        regime = "INSUFFICIENT_DATA"
        growth_output = growth_state if growth_state in {"accelerating", "stable", "slowing"} else None
        inflation_output = inflation_state if inflation_state in {"rising", "stable", "falling"} else None
    elif "mixed" in (growth_state, inflation_state):
        status = "ready"
        regime = "MIXED"
        growth_output = None if growth_state == "mixed" else growth_state
        inflation_output = None if inflation_state == "mixed" else inflation_state
    else:
        status = "ready"
        growth_output = growth_state
        inflation_output = inflation_state
        mapping = {
            ("accelerating", "falling"): "GOLDILOCKS",
            ("accelerating", "rising"): "REFLATION",
            ("slowing", "rising"): "STAGFLATION_RISK",
            ("slowing", "falling"): "GROWTH_SLOWDOWN",
        }
        regime = mapping.get((growth_state, inflation_state), "MIXED")

    return MacroQuantRegimeResult(
        as_of=request.as_of,
        status=status,
        regime=regime,
        growth_state=growth_output,
        inflation_state=inflation_output,
        growth_indicators=growth_results,
        inflation_indicators=inflation_results,
        quality=quality,
        caveats=[
            "Используются только явно заданные серии, единицы, частоты, пороги и lookback.",
            "Сравниваются значения рядов; экономические преобразования (YoY, сезонная корректировка и т. п.) должны быть заранее подготовлены и документированы.",
            "Одинаковая единица измерения не гарантирует экономическую сопоставимость разных серий.",
            "Классификация не прогнозирует EUR/USD и не генерирует BUY/SELL.",
        ],
    )
