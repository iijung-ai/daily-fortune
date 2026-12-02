import pytest

from app.services import fortune


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    """테스트가 실제 외부 API를 호출하지 않게 기본으로 막고 캐시를 비운다."""
    fortune._cache.clear()
    monkeypatch.setattr(fortune, "_fetch_horoscope", lambda sign: f"English text for {sign}.")
    monkeypatch.setattr(fortune, "_translate", lambda text: f"번역: {text}")
    yield
    fortune._cache.clear()
