"""Transparent US-versus-euro-area macro differentials from official source snapshots."""
from decimal import Decimal

from pydantic import BaseModel

from john_alpha.ecb_macro import EcbMacroOverview, EcbSeriesResult
from john_alpha.fred_macro import FredMacroOverview, FredSeriesResult


class MacroDifferential(BaseModel):
    metric: str
    united_states_label: str
    united_states_value: Decimal | None
    united_states_date: str | None
    euro_area_label: str
    euro_area_value: Decimal | None
    euro_area_date: str | None
    united_states_minus_euro_area: Decimal | None
    units: str
    interpretation: str


class TransatlanticMacroOverview(BaseModel):
    status: str
    fred_retrieved_at_utc: str
    ecb_retrieved_at_utc: str
    differentials: list[MacroDifferential]
    caveats: list[str]


def _find_fred(snapshot: FredMacroOverview, key: str) -> FredSeriesResult | None:
    return next((item for item in snapshot.series if item.key == key), None)


def _find_ecb(snapshot: EcbMacroOverview, key: str) -> EcbSeriesResult | None:
    return next((item for item in snapshot.series if item.key == key), None)


def _difference(
    *,
    metric: str,
    us_label: str,
    us_value: Decimal | None,
    us_date: str | None,
    euro_label: str,
    euro_value: Decimal | None,
    euro_date: str | None,
    units: str,
    interpretation: str,
) -> MacroDifferential:
    return MacroDifferential(
        metric=metric,
        united_states_label=us_label,
        united_states_value=us_value,
        united_states_date=us_date,
        euro_area_label=euro_label,
        euro_area_value=euro_value,
        euro_area_date=euro_date,
        united_states_minus_euro_area=(
            us_value - euro_value if us_value is not None and euro_value is not None else None
        ),
        units=units,
        interpretation=interpretation,
    )


def build_transatlantic_macro_overview(
    fred: FredMacroOverview,
    ecb: EcbMacroOverview,
) -> TransatlanticMacroOverview:
    """Compare explicitly defined pairs; do not infer a directional FX signal."""
    fed_funds = _find_fred(fred, "FED_FUNDS")
    ecb_deposit = _find_ecb(ecb, "ECB_DEPOSIT_RATE")
    us_cpi = _find_fred(fred, "CPI")
    euro_hicp = _find_ecb(ecb, "EURO_AREA_HICP_YOY")

    differentials = [
        _difference(
            metric="policy_rate_spread",
            us_label="Effective Federal Funds Rate",
            us_value=fed_funds.latest_value if fed_funds else None,
            us_date=fed_funds.latest_date if fed_funds else None,
            euro_label="ECB deposit facility rate",
            euro_value=ecb_deposit.latest_value if ecb_deposit else None,
            euro_date=ecb_deposit.latest_date if ecb_deposit else None,
            units="percentage points",
            interpretation=(
                "Положительное значение означает, что эффективная ставка Fed выше ставки депозитного механизма ECB. "
                "Это сравнение разных операционных ставок, а не самостоятельный сигнал по EUR/USD."
            ),
        ),
        _difference(
            metric="inflation_yoy_spread",
            us_label="US CPI, calculated year-over-year from index",
            us_value=us_cpi.yoy_change_percent if us_cpi else None,
            us_date=us_cpi.latest_date if us_cpi else None,
            euro_label="Euro area HICP annual rate",
            euro_value=euro_hicp.latest_value if euro_hicp else None,
            euro_date=euro_hicp.latest_date if euro_hicp else None,
            units="percentage points",
            interpretation=(
                "Разность годовых темпов инфляции. CPI и HICP имеют разные методологии и календарь публикаций; "
                "сравнение требует учёта дат и методологических различий."
            ),
        ),
    ]
    complete = all(item.united_states_minus_euro_area is not None for item in differentials)
    return TransatlanticMacroOverview(
        status="complete" if complete else "partial",
        fred_retrieved_at_utc=fred.retrieved_at_utc.isoformat(),
        ecb_retrieved_at_utc=ecb.retrieved_at_utc.isoformat(),
        differentials=differentials,
        caveats=[
            "Разность рассчитывается как показатель США минус показатель еврозоны.",
            "Источники могут публиковать наблюдения в разные даты; сравнивайте обе даты рядом со значениями.",
            "CPI и HICP не идентичны по методологии и охвату; разность является аналитическим ориентиром, не точной эквивалентностью.",
            "Effective Federal Funds Rate и ставка депозитного механизма ECB — разные операционные ставки.",
            "В расчёт не включены ожидания будущих ставок, OIS, реальные доходности, риск-премии и позиционирование.",
            "Положительная или отрицательная разность не превращается автоматически в BUY/SELL EUR/USD.",
            "Если FRED API key отсутствует или источник недоступен, полный сравнительный endpoint не сможет вернуть снимок обеих экономик.",
        ],
    )
