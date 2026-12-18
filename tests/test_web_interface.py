from pathlib import Path


def test_web_interface_is_russian_and_contains_jarvis_panel() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert '<html lang="ru">' in html
    assert "ГЛОБАЛЬНЫЙ МАКРОМОНИТОР" in html
    assert "JARVIS · ИНТЕЛЛЕКТУАЛЬНЫЙ ПОМОЩНИК" in html
    assert 'fetch("/api/jarvis/status")' in html
    assert 'fetch("/api/jarvis/chat"' in html
    assert "МОДЕЛЬ ИИ НЕ ПОДКЛЮЧЕНА" in html



def test_web_interface_exposes_all_nine_timeframes() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    tabs = html.split('<div class="tabs" aria-label="Выбор таймфрейма">', 1)[1].split("</div>", 1)[0]
    for timeframe in ("M1", "M5", "M15", "M30", "H1", "H4", "D1", "W1", "MN1"):
        assert f">{timeframe}</button>" in tabs



def test_web_interface_exposes_risk_calculator_and_portfolio_risk_api() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert "КАЛЬКУЛЯТОР РИСКА И РАЗМЕРА ПОЗИЦИИ" in html
    assert 'fetch("/api/risk/position-size"' in html
    assert 'id="risk-contract"' in html
    assert "Стоимость контракта" in html


def test_web_interface_exposes_russian_drawdown_guard() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert "КОНТРОЛЬ ПРОСАДКИ И ЛИМИТОВ СЧЁТА" in html
    assert 'fetch("/api/risk/drawdown-guard"' in html
    assert "ТОРГОВЛЯ ЗАБЛОКИРОВАНА ПО ЛИМИТАМ" in html
    assert "Автоматического подключения к счёту пока нет" in html


def test_web_interface_loads_real_provider_readiness_from_api() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert 'fetch("/market-data/status")' in html
    assert "НАСТРОЕН, НО НЕ ПРОВЕРЕН" in html
    assert "ИСТОЧНИКИ:" in html
    assert "НЕТ СВЯЗИ С API ИСТОЧНИКОВ" in html


def test_web_interface_exposes_portfolio_stress_testing() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert "СЦЕНАРНОЕ СТРЕСС-ТЕСТИРОВАНИЕ ПОРТФЕЛЯ" in html
    assert 'fetch("/api/risk/portfolio/stress"' in html
    assert "ХУДШИЙ СЦЕНАРИЙ:" in html
    assert "Не является прогнозом" in html


def test_web_interface_exposes_russian_correlation_analysis() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert "КОРРЕЛЯЦИОННЫЙ АНАЛИЗ ПОРТФЕЛЯ" in html
    assert 'fetch("/api/risk/correlation"' in html
    assert "МАТРИЦА PEARSON CORRELATION" in html
    assert "Не является прогнозом" in html



def test_web_interface_exposes_fred_macro_data_panel() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert "МАКРОЭКОНОМИЧЕСКИЕ ДАННЫЕ · FRED" in html
    assert 'fetch("/api/macro/fred/overview")' in html
    assert "DTWEXBGS" in html
    assert "не DXY" in html


def test_web_interface_exposes_ecb_macro_data_panel() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert "МАКРОЭКОНОМИКА ЕВРОЗОНЫ · ECB" in html
    assert 'fetch("/api/macro/ecb/overview")' in html
    assert "USD per EUR" in html
    assert "HICP" in html


def test_web_interface_exposes_transatlantic_macro_differentials() -> None:
    html = (
        Path(__file__).resolve().parents[1] / "web" / "index.html"
    ).read_text(encoding="utf-8")

    assert "МАКРОРАЗНИЦА · США VS ЕВРОЗОНА" in html
    assert 'fetch("/api/macro/transatlantic/overview")' in html
    assert "США минус еврозона" in html
    assert "не является самостоятельным сигналом BUY/SELL EUR/USD" in html
