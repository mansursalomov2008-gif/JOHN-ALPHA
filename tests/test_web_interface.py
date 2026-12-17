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
