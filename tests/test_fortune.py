from datetime import date

import pytest

from app.services import fortune

D = date(2026, 12, 2)


@pytest.mark.parametrize(
    "birth,sign",
    [
        (date(1990, 3, 21), "aries"),
        (date(1990, 3, 20), "pisces"),
        (date(1990, 1, 19), "capricorn"),
        (date(1990, 1, 20), "aquarius"),
        (date(1990, 12, 21), "sagittarius"),
        (date(1990, 12, 22), "capricorn"),
        (date(1990, 1, 1), "capricorn"),
        (date(1990, 7, 22), "cancer"),
        (date(1990, 7, 23), "leo"),
    ],
)
def test_zodiac_boundaries(birth, sign):
    assert fortune.zodiac_sign(birth)[0] == sign


def test_uses_translated_api_text():
    f = fortune.get_fortune("홍길동", date(1990, 5, 17), D)
    assert f["sign"] == "taurus" and f["sign_ko"] == "황소자리"
    assert f["message"] == "번역: English text for taurus."


def test_api_called_once_per_sign_per_day(monkeypatch):
    calls = []
    monkeypatch.setattr(fortune, "_fetch_horoscope", lambda s: calls.append(s) or "Hi.")
    fortune.get_fortune("가", date(1990, 5, 17), D)
    fortune.get_fortune("나", date(1985, 5, 1), D)  # 같은 황소자리
    assert calls == ["taurus"]


def test_falls_back_to_local_when_api_fails(monkeypatch):
    monkeypatch.setattr(fortune, "_fetch_horoscope", lambda s: None)
    f = fortune.get_fortune("홍길동", date(1990, 5, 17), D)
    assert f["message"] in fortune._MESSAGES


def test_returns_english_when_translation_fails(monkeypatch):
    monkeypatch.setattr(fortune, "_translate", lambda t: None)
    f = fortune.get_fortune("홍길동", date(1990, 5, 17), D)
    assert f["message"] == "English text for taurus."


def test_failure_is_cached_briefly(monkeypatch):
    calls = []
    monkeypatch.setattr(fortune, "_fetch_horoscope", lambda s: calls.append(s))
    fortune.get_fortune("홍길동", date(1990, 5, 17), D)
    fortune.get_fortune("홍길동", date(1990, 5, 17), D)
    assert len(calls) == 1


def test_chunks_respect_limit():
    text = " ".join(["This is a sentence."] * 60)
    chunks = fortune._chunks(text)
    assert len(chunks) > 1 and all(len(c) <= fortune.MAX_CHUNK for c in chunks)
