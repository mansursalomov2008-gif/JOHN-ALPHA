"""Explicit, provenance-rich catalogue of candidate official macro series.

Entries are reference metadata, not an approval to combine or trade on the series.
"""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


Region = Literal["US", "EURO_AREA"]
Provider = Literal["FRED", "ECB_DATA_PORTAL"]
Frequency = Literal["daily", "monthly", "quarterly"]
ApprovalStatus = Literal["reference_only", "methodology_review_required"]


class MacroSeriesDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    registry_id: str = Field(min_length=3, max_length=80)
    region: Region
    provider: Provider
    native_series_id: str = Field(min_length=1, max_length=120)
    label_ru: str
    frequency: Frequency
    native_unit: str
    concept: str
    observation_semantics: str
    comparability_group: str | None = None
    approval_status: ApprovalStatus = "methodology_review_required"
    source_url: str
    caveats: tuple[str, ...] = ()


_REGISTRY: tuple[MacroSeriesDefinition, ...] = (
    MacroSeriesDefinition(
        registry_id="US_REAL_GDP",
        region="US",
        provider="FRED",
        native_series_id="GDPC1",
        label_ru="Реальный ВВП США",
        frequency="quarterly",
        native_unit="Billions of chained 2017 dollars",
        concept="real_gdp_level",
        observation_semantics="Уровень реального ВВП; изменение уровня не равно темпу роста без корректного преобразования.",
        comparability_group="REAL_GDP_LEVEL",
        source_url="https://fred.stlouisfed.org/series/GDPC1",
        caveats=("Сезонно скорректированный годовой темп (SAAR); сохраняйте исходную методологию.",),
    ),
    MacroSeriesDefinition(
        registry_id="US_CPI_ALL",
        region="US",
        provider="FRED",
        native_series_id="CPIAUCSL",
        label_ru="ИПЦ США, все позиции",
        frequency="monthly",
        native_unit="Index 1982-84=100",
        concept="consumer_price_index_level",
        observation_semantics="Индекс уровня цен; для инфляции рассчитывайте YoY/MoM из сопоставимых индексов.",
        comparability_group="CONSUMER_PRICE_INFLATION",
        source_url="https://fred.stlouisfed.org/series/CPIAUCSL",
        caveats=("Сезонно скорректированный индекс; не смешивать с несезонно скорректированными рядами.",),
    ),
    MacroSeriesDefinition(
        registry_id="US_CORE_CPI",
        region="US",
        provider="FRED",
        native_series_id="CPILFESL",
        label_ru="Базовый ИПЦ США без продовольствия и энергии",
        frequency="monthly",
        native_unit="Index 1982-84=100",
        concept="core_consumer_price_index_level",
        observation_semantics="Индекс уровня цен; не готовый темп инфляции.",
        comparability_group="CORE_CONSUMER_PRICE_INFLATION",
        source_url="https://fred.stlouisfed.org/series/CPILFESL",
        caveats=("Сезонно скорректированный индекс.",),
    ),
    MacroSeriesDefinition(
        registry_id="US_PCE_PRICE_INDEX",
        region="US",
        provider="FRED",
        native_series_id="PCEPI",
        label_ru="Дефлятор PCE США",
        frequency="monthly",
        native_unit="Index 2017=100",
        concept="pce_price_index_level",
        observation_semantics="Индекс цен PCE; отличается от CPI по охвату и методологии.",
        comparability_group="PCE_INFLATION",
        source_url="https://fred.stlouisfed.org/series/PCEPI",
    ),
    MacroSeriesDefinition(
        registry_id="US_UNEMPLOYMENT_RATE",
        region="US",
        provider="FRED",
        native_series_id="UNRATE",
        label_ru="Уровень безработицы США",
        frequency="monthly",
        native_unit="Percent",
        concept="unemployment_rate",
        observation_semantics="Уровень безработицы; снижение обычно интерпретируется как улучшение рынка труда, но не всегда.",
        comparability_group="UNEMPLOYMENT_RATE",
        source_url="https://fred.stlouisfed.org/series/UNRATE",
        caveats=("Сезонно скорректированная серия.",),
    ),
    MacroSeriesDefinition(
        registry_id="US_PAYEMS",
        region="US",
        provider="FRED",
        native_series_id="PAYEMS",
        label_ru="Число занятых вне сельского хозяйства США",
        frequency="monthly",
        native_unit="Thousands of persons",
        concept="nonfarm_payroll_employment_level",
        observation_semantics="Уровень занятости; изменение уровня не равно процентному темпу роста.",
        comparability_group="EMPLOYMENT_LEVEL",
        source_url="https://fred.stlouisfed.org/series/PAYEMS",
        caveats=("Сезонно скорректированная серия; данные пересматриваются.",),
    ),
    MacroSeriesDefinition(
        registry_id="US_FED_FUNDS_EFFECTIVE",
        region="US",
        provider="FRED",
        native_series_id="FEDFUNDS",
        label_ru="Эффективная ставка федеральных фондов",
        frequency="monthly",
        native_unit="Percent",
        concept="effective_federal_funds_rate",
        observation_semantics="Среднемесячная эффективная ставка, не целевой диапазон FOMC.",
        comparability_group="POLICY_RATE",
        source_url="https://fred.stlouisfed.org/series/FEDFUNDS",
    ),
    MacroSeriesDefinition(
        registry_id="US_TREASURY_10Y",
        region="US",
        provider="FRED",
        native_series_id="DGS10",
        label_ru="Доходность 10-летних казначейских облигаций США",
        frequency="daily",
        native_unit="Percent",
        concept="nominal_treasury_10y_yield",
        observation_semantics="Номинальная рыночная доходность; не реальная доходность и не чистое ожидание ставки ФРС.",
        comparability_group="LONG_TERM_NOMINAL_YIELD",
        source_url="https://fred.stlouisfed.org/series/DGS10",
        caveats=("Дневные наблюдения могут отсутствовать в выходные и праздники.",),
    ),
    MacroSeriesDefinition(
        registry_id="US_BROAD_TRADE_WEIGHTED_USD",
        region="US",
        provider="FRED",
        native_series_id="DTWEXBGS",
        label_ru="Широкий торгово-взвешенный индекс доллара США",
        frequency="daily",
        native_unit="Index",
        concept="broad_trade_weighted_usd_index",
        observation_semantics="Широкий индекс доллара, не ICE DXY.",
        source_url="https://fred.stlouisfed.org/series/DTWEXBGS",
        caveats=("Не переименовывать и не использовать как замену DXY.",),
    ),
    MacroSeriesDefinition(
        registry_id="EA_HICP_YOY",
        region="EURO_AREA",
        provider="ECB_DATA_PORTAL",
        native_series_id="HICP:M.U2.N.000000.4D0.ANR",
        label_ru="HICP еврозоны, годовой темп",
        frequency="monthly",
        native_unit="Percent change year over year",
        concept="hicp_annual_rate",
        observation_semantics="Годовой темп инфляции, уже опубликованный как годовое изменение; не пересчитывать как индекс.",
        comparability_group="CONSUMER_PRICE_INFLATION",
        source_url="https://data.ecb.europa.eu/",
        caveats=("HICP и US CPI имеют различный охват и методологию.",),
    ),
    MacroSeriesDefinition(
        registry_id="EA_ECB_DEPOSIT_RATE",
        region="EURO_AREA",
        provider="ECB_DATA_PORTAL",
        native_series_id="FM:D.U2.EUR.4F.KR.DFR.LEV",
        label_ru="Ставка депозитного механизма ЕЦБ",
        frequency="daily",
        native_unit="Percent per annum",
        concept="ecb_deposit_facility_rate",
        observation_semantics="Официальная ставка депозитного механизма, не рыночная overnight ставка.",
        comparability_group="POLICY_RATE",
        source_url="https://data.ecb.europa.eu/",
        caveats=("Не полностью эквивалентна эффективной ставке federal funds.",),
    ),
)


def list_macro_series_registry(
    *,
    region: Region | None = None,
    provider: Provider | None = None,
    include_reference_only: bool = True,
) -> list[MacroSeriesDefinition]:
    """Return immutable registry entries with optional transparent filters."""
    return [
        item for item in _REGISTRY
        if (region is None or item.region == region)
        and (provider is None or item.provider == provider)
        and (include_reference_only or item.approval_status != "reference_only")
    ]


def get_macro_series_definition(registry_id: str) -> MacroSeriesDefinition | None:
    normalized = registry_id.strip().upper()
    return next((item for item in _REGISTRY if item.registry_id == normalized), None)
