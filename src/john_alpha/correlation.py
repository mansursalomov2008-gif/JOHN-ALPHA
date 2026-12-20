"""Sample Pearson correlation from user-supplied aligned return observations."""
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class CorrelationRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    # Each list must contain aligned periodic returns, expressed in percent or decimals consistently.
    returns: dict[str, list[Decimal]] = Field(min_length=2, max_length=50)
    high_correlation_threshold: Decimal = Field(default=Decimal("0.80"), gt=0, le=1)

    @model_validator(mode="after")
    def validate_aligned_observations(self) -> "CorrelationRequest":
        normalized = {symbol.strip().upper(): values for symbol, values in self.returns.items()}
        if any(not symbol for symbol in normalized):
            raise ValueError("symbols must not be empty")
        if len(normalized) != len(self.returns):
            raise ValueError("duplicate symbols after normalization")
        lengths = {len(values) for values in normalized.values()}
        if len(lengths) != 1 or not lengths or next(iter(lengths)) < 3:
            raise ValueError("all return series must have the same length of at least 3 observations")
        if any(len(values) > 10000 for values in normalized.values()):
            raise ValueError("each return series is limited to 10000 observations")
        object.__setattr__(self, "returns", normalized)
        return self


class HighCorrelationPair(BaseModel):
    symbol_a: str
    symbol_b: str
    correlation: Decimal


class CorrelationResult(BaseModel):
    observations: int
    symbols: list[str]
    correlation_matrix: dict[str, dict[str, Decimal]]
    high_correlation_threshold: Decimal
    high_correlation_pairs: list[HighCorrelationPair]
    warnings: list[str]


def _pearson(left: list[Decimal], right: list[Decimal]) -> Decimal:
    mean_left = sum(left, Decimal(0)) / Decimal(len(left))
    mean_right = sum(right, Decimal(0)) / Decimal(len(right))
    centered_left = [value - mean_left for value in left]
    centered_right = [value - mean_right for value in right]
    sum_left_sq = sum((value * value for value in centered_left), Decimal(0))
    sum_right_sq = sum((value * value for value in centered_right), Decimal(0))
    if sum_left_sq == 0 or sum_right_sq == 0:
        raise ValueError("correlation is undefined for a constant return series")
    cross = sum(
        (a * b for a, b in zip(centered_left, centered_right, strict=True)),
        Decimal(0),
    )
    correlation = cross / (sum_left_sq * sum_right_sq).sqrt()
    return max(Decimal(-1), min(Decimal(1), correlation))


def calculate_correlation(request: CorrelationRequest) -> CorrelationResult:
    symbols = sorted(request.returns)
    matrix: dict[str, dict[str, Decimal]] = {symbol: {} for symbol in symbols}
    high_pairs: list[HighCorrelationPair] = []
    for index, symbol_a in enumerate(symbols):
        for symbol_b in symbols[index:]:
            correlation = (
                Decimal(1)
                if symbol_a == symbol_b
                else _pearson(request.returns[symbol_a], request.returns[symbol_b])
            )
            matrix[symbol_a][symbol_b] = correlation
            matrix[symbol_b][symbol_a] = correlation
            if symbol_a != symbol_b and abs(correlation) >= request.high_correlation_threshold:
                high_pairs.append(HighCorrelationPair(
                    symbol_a=symbol_a,
                    symbol_b=symbol_b,
                    correlation=correlation,
                ))

    warnings = [
        "Расчёт использует только переданные пользователем синхронизированные наблюдения доходностей.",
        "Периодичность, валюта, источник и временное выравнивание рядов должны быть одинаковыми и проверенными.",
        (
            "Корреляция не доказывает причинность и не гарантирует сохранение зависимости в будущем; "
            "в стресс-периоды корреляции могут резко изменяться."
        ),
        (
            "Это выборочная Pearson correlation, не полноценная оценка факторного риска, ковариационной "
            "матрицы с поправкой на режимы или риск-паритета."
        ),
    ]
    return CorrelationResult(
        observations=len(next(iter(request.returns.values()))),
        symbols=symbols,
        correlation_matrix=matrix,
        high_correlation_threshold=request.high_correlation_threshold,
        high_correlation_pairs=high_pairs,
        warnings=warnings,
    )
