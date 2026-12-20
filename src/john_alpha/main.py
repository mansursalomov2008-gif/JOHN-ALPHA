"""Точка входа API платформы JOHN ALPHA."""
import asyncio
import os
from datetime import UTC, date, datetime
from typing import Annotated, Literal

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field, StringConstraints

from john_alpha.correlation import CorrelationRequest, CorrelationResult, calculate_correlation
from john_alpha.drawdown_guard import (
    DrawdownGuardRequest,
    DrawdownGuardResult,
    assess_drawdown_limits,
)
from john_alpha.ecb_macro import EcbMacroOverview, fetch_ecb_macro_overview
from john_alpha.event_calendar import (
    EventRiskRequest,
    EventRiskResult,
    assess_event_risk,
    calendar_source_catalog,
)
from john_alpha.event_intelligence import (
    EventIntelligenceRequest,
    EventIntelligenceResult,
    analyze_event_surprise,
)
from john_alpha.event_study import EventStudyRequest, EventStudyResult, run_event_study
from john_alpha.fred_macro import FredMacroOverview, fetch_fred_macro_overview
from john_alpha.fred_vintage_ingest import FredVintageError, ingest_fred_vintage_history
from john_alpha.macro_comparison import (
    TransatlanticMacroOverview,
    build_transatlantic_macro_overview,
)
from john_alpha.macro_coverage import (
    MacroCoverageReport,
    MacroCoverageRequest,
    assess_macro_coverage,
)
from john_alpha.macro_dataset import PointInTimeMacroDataset, read_point_in_time_macro_dataset
from john_alpha.macro_dataset_quality import (
    MacroDatasetQualityReport,
    MacroDatasetQualityRequest,
    assess_macro_dataset_quality,
)
from john_alpha.macro_history import (
    MacroObservation,
    MacroObservationBatch,
    MacroObservationIngestResult,
    persist_macro_observations,
    read_macro_observations,
)
from john_alpha.macro_regime import MacroRegimeRequest, MacroRegimeResult, classify_macro_regime
from john_alpha.macro_regime_quant import (
    MacroQuantRegimeRequest,
    MacroQuantRegimeResult,
    classify_quantitative_macro_regime,
)
from john_alpha.macro_research import (
    MacroResearchReport,
    MacroResearchRequest,
    build_macro_research_report,
)
from john_alpha.macro_series_registry import MacroSeriesDefinition, list_macro_series_registry
from john_alpha.market_data.router import router as market_data_router
from john_alpha.market_reaction import (
    MarketReactionRequest,
    MarketReactionResult,
    measure_market_reaction,
)
from john_alpha.portfolio_risk import (
    PortfolioRiskRequest,
    PortfolioRiskResult,
    assess_portfolio_risk,
)
from john_alpha.portfolio_stress import (
    PortfolioStressRequest,
    PortfolioStressResult,
    run_portfolio_stress_test,
)
from john_alpha.risk import PositionRiskRequest, PositionRiskResult, calculate_position_risk

app = FastAPI(
    title="JOHN ALPHA — API макроаналитической платформы",
    description=(
        "API исследовательской и риск-аналитической платформы. "
        "Торговые сигналы и исполнение ордеров не предоставляются."
    ),
    version="0.1.0",
)
app.include_router(market_data_router)


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    service: str = "john-alpha-api"
    version: str = "0.1.0"
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(UTC))


class JarvisStatusResponse(BaseModel):
    assistant: str = "JARVIS"
    status: Literal["not_configured"] = "not_configured"
    model_connected: bool = False
    message: str = (
        "Интерфейс Jarvis подготовлен. Модель искусственного интеллекта "
        "ещё не подключена; аналитические ответы пока недоступны."
    )


class JarvisChatRequest(BaseModel):
    message: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]


@app.post("/api/risk/drawdown-guard", response_model=DrawdownGuardResult, tags=["Управление риском"])
async def drawdown_guard(request: DrawdownGuardRequest) -> DrawdownGuardResult:
    """Check configured daily, total and trailing drawdown limits."""
    return assess_drawdown_limits(request)


@app.get("/api/calendar/sources", tags=["Экономический календарь"])
async def economic_calendar_sources() -> list[dict[str, str]]:
    """Return official calendar references; no source is represented as connected."""
    return calendar_source_catalog()


@app.post("/api/calendar/risk-check", response_model=EventRiskResult, tags=["Экономический календарь"])
async def economic_event_risk_check(request: EventRiskRequest) -> EventRiskResult:
    """Evaluate time windows for explicitly supplied, source-attributed events."""
    return assess_event_risk(request)


@app.post("/api/calendar/surprise", response_model=EventIntelligenceResult, tags=["Экономический календарь"])
async def economic_event_surprise(request: EventIntelligenceRequest) -> EventIntelligenceResult:
    """Compare verified published actual with supplied consensus; never infer market direction."""
    return analyze_event_surprise(request)


@app.post("/api/calendar/reaction", response_model=MarketReactionResult, tags=["Экономический календарь"])
async def economic_event_market_reaction(request: MarketReactionRequest) -> MarketReactionResult:
    """Measure an observed price change after an event without asserting causality."""
    return measure_market_reaction(request)


@app.post("/api/calendar/event-study", response_model=EventStudyResult, tags=["Макроисследования"])
async def macro_event_study(request: EventStudyRequest) -> EventStudyResult:
    """Calculate multi-horizon observed returns; no causal attribution is made."""
    return run_event_study(request)


@app.post("/api/macro/history/observations", response_model=MacroObservationIngestResult, tags=["Историческая макробаза"])
async def ingest_macro_history(request: MacroObservationBatch) -> MacroObservationIngestResult:
    """Persist source-attributed macro vintages; requires PostgreSQL migration."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL не настроен; исторические данные не сохранены.",
        )
    try:
        return persist_macro_observations(request, database_url)
    except Exception as exc:
        # Never expose connection strings, SQL parameters or credentials in API errors.
        raise HTTPException(
            status_code=503,
            detail="Хранилище макроданных недоступно или миграция не применена; данные не сохранены.",
        ) from exc


@app.get("/api/macro/history/observations", response_model=list[MacroObservation], tags=["Историческая макробаза"])
async def get_macro_history(
    series_id: str | None = Query(default=None, min_length=1, max_length=80),
    start_period: str | None = Query(default=None, min_length=7, max_length=10),
    end_period: str | None = Query(default=None, min_length=7, max_length=10),
    limit: int = Query(default=500, ge=1, le=1000),
) -> list[MacroObservation]:
    """Read stored macro vintages; empty database configuration is never treated as live data."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL не настроен; историческая макробаза недоступна.",
        )
    try:
        return read_macro_observations(
            database_url,
            series_id=series_id,
            start_period=start_period,
            end_period=end_period,
            limit=limit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Хранилище макроданных недоступно или миграция не применена.",
        ) from exc


@app.get(
    "/api/macro/history/dataset",
    response_model=PointInTimeMacroDataset,
    tags=["Макроисследования"],
)
async def get_point_in_time_macro_dataset(
    as_of: Annotated[datetime, Query(description="Момент среза в ISO 8601 с часовым поясом")],
    series_ids: Annotated[list[str], Query(min_length=1, max_length=50)],
    limit: Annotated[int, Query(ge=1, le=5000)] = 5000,
) -> PointInTimeMacroDataset:
    """Build a point-in-time macro snapshot; later revisions are excluded."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL не настроен; point-in-time dataset недоступен.",
        )
    try:
        return read_point_in_time_macro_dataset(
            database_url, as_of=as_of, series_ids=series_ids, limit=limit
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Хранилище макроданных недоступно или миграция не применена.",
        ) from exc


@app.post(
    "/api/macro/history/quality",
    response_model=MacroCoverageReport,
    tags=["Контроль качества данных"],
)
async def macro_history_quality(request: MacroCoverageRequest) -> MacroCoverageReport:
    """Audit expected calendar coverage before historical research."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL не настроен; аудит исторического покрытия недоступен.",
        )
    try:
        return assess_macro_coverage(database_url, request=request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Хранилище макроданных недоступно или миграция не применена.",
        ) from exc


@app.post(
    "/api/macro/history/fred/{series_key}",
    response_model=MacroObservationIngestResult,
    tags=["Историческая макробаза"],
)
async def ingest_fred_macro_vintages(
    series_key: str,
    observation_start: Annotated[date, Query()],
    observation_end: Annotated[date, Query()],
) -> MacroObservationIngestResult:
    """Fetch FRED/ALFRED new and revised observations and persist dated vintages."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL не настроен; версии FRED не сохранены.",
        )
    api_key = os.getenv("FRED_API_KEY", "").strip()
    if not api_key:
        raise HTTPException(
            status_code=503,
            detail="FRED_API_KEY не настроен; загрузка FRED недоступна.",
        )
    try:
        return await ingest_fred_vintage_history(
            series_key,
            api_key,
            database_url,
            observation_start,
            observation_end,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except FredVintageError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Загрузка FRED завершилась без подтверждения сохранения; проверьте PostgreSQL и миграцию.",
        ) from exc


@app.get("/api/macro/transatlantic/overview", response_model=TransatlanticMacroOverview, tags=["Макроаналитика"])
async def transatlantic_macro_overview() -> TransatlanticMacroOverview:
    """Compare official US and euro-area macro snapshots with explicit date caveats."""
    fred, ecb = await asyncio.gather(
        fetch_fred_macro_overview(),
        fetch_ecb_macro_overview(),
    )
    return build_transatlantic_macro_overview(fred, ecb)


@app.get("/api/macro/ecb/overview", response_model=EcbMacroOverview, tags=["Макроаналитика"])
async def ecb_macro_overview() -> EcbMacroOverview:
    """Fetch recent official ECB Data Portal observations."""
    return await fetch_ecb_macro_overview()


@app.get("/api/macro/fred/overview", response_model=FredMacroOverview, tags=["Макроаналитика"])
async def fred_macro_overview() -> FredMacroOverview:
    """Fetch recent official FRED macro observations using server-side credentials."""
    return await fetch_fred_macro_overview()



@app.post(
    "/api/macro/research",
    response_model=MacroResearchReport,
    tags=["Макроисследования"],
)
async def macro_research(request: MacroResearchRequest) -> MacroResearchReport:
    """Build transparent US/euro-area differentials from a point-in-time macro dataset."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL не настроен; макроисследование недоступно.",
        )
    series_ids = [request.us_policy_series, request.euro_policy_series]
    if request.us_inflation_series and request.euro_inflation_series:
        series_ids.extend([request.us_inflation_series, request.euro_inflation_series])
    try:
        dataset = read_point_in_time_macro_dataset(
            database_url,
            as_of=request.as_of,
            series_ids=series_ids,
            limit=5000,
        )
        return build_macro_research_report(
            as_of=dataset.as_of,
            observations=dataset.observations,
            us_policy_series=request.us_policy_series,
            euro_policy_series=request.euro_policy_series,
            us_inflation_series=request.us_inflation_series,
            euro_inflation_series=request.euro_inflation_series,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Хранилище макроданных недоступно или миграция не применена.",
        ) from exc


@app.post(
    "/api/macro/history/dataset/quality",
    response_model=MacroDatasetQualityReport,
    tags=["Макроаналитика"],
)
async def macro_dataset_quality(
    request: MacroDatasetQualityRequest,
    as_of: Annotated[datetime, Query()],
    series_ids: Annotated[list[str], Query(min_length=1, max_length=50)],
    limit: Annotated[int, Query(ge=1, le=5000)] = 5000,
) -> MacroDatasetQualityReport:
    """Validate requested macro series against an explicitly supplied PIT snapshot."""
    database_url = os.getenv("DATABASE_URL", "")
    try:
        dataset = read_point_in_time_macro_dataset(
            database_url,
            as_of=as_of,
            series_ids=series_ids,
            limit=limit,
        )
        report = assess_macro_dataset_quality(dataset, request)
        if dataset.truncated:
            report.ready = False
            report.caveat += " Dataset обрезан лимитом; набор нельзя считать полным."
        return report
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Хранилище макроданных недоступно или миграция не применена.",
        ) from exc


@app.get(
    "/api/macro/series-registry",
    response_model=list[MacroSeriesDefinition],
    tags=["Реестр макроданных"],
)
async def macro_series_registry(
    region: Literal["US", "EURO_AREA"] | None = Query(default=None),
    provider: Literal["FRED", "ECB_DATA_PORTAL"] | None = Query(default=None),
) -> list[MacroSeriesDefinition]:
    """Return candidate official macro series and their native semantics."""
    return list_macro_series_registry(region=region, provider=provider)


@app.post(
    "/api/macro/regime/quantitative",
    response_model=MacroQuantRegimeResult,
    tags=["Макроаналитика"],
)
async def quantitative_macro_regime(
    request: MacroQuantRegimeRequest,
) -> MacroQuantRegimeResult:
    """Classify a quality-gated point-in-time macro snapshot; never emit trade signals."""
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        raise HTTPException(
            status_code=503,
            detail="DATABASE_URL не настроен; количественный макрорежим недоступен.",
        )
    series_ids = [
        item.series_id
        for item in request.growth_indicators + request.inflation_indicators
    ]
    try:
        dataset = read_point_in_time_macro_dataset(
            database_url,
            as_of=request.as_of,
            series_ids=series_ids,
            limit=5000,
        )
        return classify_quantitative_macro_regime(dataset, request)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Хранилище макроданных недоступно или миграция не применена.",
        ) from exc


@app.post("/api/macro/regime", response_model=MacroRegimeResult, tags=["Макроаналитика"])
async def macro_regime(request: MacroRegimeRequest) -> MacroRegimeResult:
    """Classify an explicitly supplied qualitative macro snapshot."""
    return classify_macro_regime(request)


@app.post("/api/risk/correlation", response_model=CorrelationResult, tags=["Управление риском"])
async def portfolio_correlation(request: CorrelationRequest) -> CorrelationResult:
    """Calculate sample Pearson correlations from aligned user-supplied returns."""
    return calculate_correlation(request)


@app.post("/api/risk/portfolio/stress", response_model=PortfolioStressResult, tags=["Управление риском"])
async def portfolio_stress(request: PortfolioStressRequest) -> PortfolioStressResult:
    """Run user-defined what-if market shocks against declared positions."""
    return run_portfolio_stress_test(request)


@app.post("/api/risk/portfolio", response_model=PortfolioRiskResult, tags=["Управление риском"])
async def portfolio_risk(request: PortfolioRiskRequest) -> PortfolioRiskResult:
    """Aggregate portfolio stop risk and gross/net exposure against explicit limits."""
    return assess_portfolio_risk(request)


@app.post("/api/risk/position-size", response_model=PositionRiskResult, tags=["Управление риском"])
async def position_size(request: PositionRiskRequest) -> PositionRiskResult:
    """Calculate position size from equity, risk, entry, stop and contract value."""
    return calculate_position_risk(request)


@app.get("/health", response_model=HealthResponse, tags=["Система"])
async def health_check() -> HealthResponse:
    """Проверить доступность API."""
    return HealthResponse()


@app.get("/api/jarvis/status", response_model=JarvisStatusResponse, tags=["Jarvis"])
async def jarvis_status() -> JarvisStatusResponse:
    """Показать фактическое состояние подключения ИИ-помощника."""
    return JarvisStatusResponse()


@app.post("/api/jarvis/chat", tags=["Jarvis"])
async def jarvis_chat(request: JarvisChatRequest) -> None:
    """Не имитировать ответ ИИ, пока провайдер модели не настроен."""
    del request
    raise HTTPException(
        status_code=503,
        detail=(
            "Jarvis пока не подключён к модели ИИ. "
            "Запрос не анализировался; настройте провайдера модели."
        ),
    )


@app.get("/", tags=["Система"])
async def root() -> dict[str, str]:
    """Вернуть название API и путь к документации."""
    return {
        "name": "JOHN ALPHA API",
        "status": "initial-foundation",
        "docs": "/docs",
    }
