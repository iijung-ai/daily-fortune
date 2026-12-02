"""운세 생성.

흐름: 생년월일 -> 별자리 -> 외부 운세 API(영어) -> 번역 API(한국어) -> 날짜별 캐시.
외부 호출이 실패하면 (이름, 생년월일, 오늘 날짜)로 결정되는 로컬 문구로 대체한다.

점수와 행운의 숫자는 외부 API에 없어서 항상 로컬에서 같은 입력으로 결정한다.
이름·생년월일은 외부로 보내지 않는다. 나가는 것은 별자리 이름과 운세 문장뿐이다.
"""
import hashlib
import re
import threading
import time
from datetime import date, datetime
from zoneinfo import ZoneInfo

import httpx

TZ = ZoneInfo("Asia/Seoul")

HOROSCOPE_URL = "https://freehoroscopeapi.com/api/v1/get-horoscope/daily"
TRANSLATE_URL = "https://api.mymemory.translated.net/get"
HTTP_TIMEOUT = 8.0
MAX_CHUNK = 450  # MyMemory 요청당 길이 제한(약 500자)보다 여유 있게
FAIL_TTL = 600  # 외부 호출 실패 결과를 캐시하는 시간(초). 실패 시 매 요청 재호출을 막는다.

# (시작 월, 시작 일, 영어 키, 한글 이름). 시작일 이후면 해당 별자리.
_SIGNS = [
    (1, 20, "aquarius", "물병자리"),
    (2, 19, "pisces", "물고기자리"),
    (3, 21, "aries", "양자리"),
    (4, 20, "taurus", "황소자리"),
    (5, 21, "gemini", "쌍둥이자리"),
    (6, 21, "cancer", "게자리"),
    (7, 23, "leo", "사자자리"),
    (8, 23, "virgo", "처녀자리"),
    (9, 23, "libra", "천칭자리"),
    (10, 23, "scorpio", "전갈자리"),
    (11, 22, "sagittarius", "사수자리"),
    (12, 22, "capricorn", "염소자리"),
]

_MESSAGES = [
    "새로운 기회가 찾아오는 하루입니다. 망설이지 말고 한 걸음 내디뎌 보세요.",
    "주변 사람과의 대화에서 좋은 힌트를 얻게 됩니다.",
    "조급함을 내려놓으면 일이 순조롭게 풀립니다.",
    "작은 지출을 조심하면 뜻밖의 여유가 생깁니다.",
    "오래 미뤄 둔 일을 마무리하기에 좋은 날입니다.",
    "건강을 챙기면 컨디션이 크게 좋아집니다.",
]

_cache: dict[tuple[str, date], tuple[str, float | None]] = {}  # (sign, 날짜) -> (문구, 만료시각 or None)
_lock = threading.Lock()


def today() -> date:
    return datetime.now(TZ).date()


def zodiac_sign(birth: date) -> tuple[str, str]:
    """(영어 키, 한글 이름). 12/22~1/19 는 염소자리."""
    result = _SIGNS[-1]  # 1/1~1/19 는 전년도 염소자리
    for m, d, key, ko in _SIGNS:
        if (birth.month, birth.day) >= (m, d):
            result = (m, d, key, ko)
    return result[2], result[3]


def _fetch_horoscope(sign: str) -> str | None:
    try:
        r = httpx.get(HOROSCOPE_URL, params={"sign": sign}, timeout=HTTP_TIMEOUT)
        r.raise_for_status()
        text = r.json()["data"]["horoscope"]
        return text if isinstance(text, str) and text.strip() else None
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None


def _chunks(text: str) -> list[str]:
    """문장 단위로 MAX_CHUNK 이하가 되게 묶는다."""
    out, cur = [], ""
    for s in re.split(r"(?<=[.!?])\s+", text.strip()):
        if cur and len(cur) + 1 + len(s) > MAX_CHUNK:
            out.append(cur)
            cur = s
        else:
            cur = f"{cur} {s}".strip()
    if cur:
        out.append(cur)
    return out


def _translate(text: str) -> str | None:
    """영어 -> 한국어. 한 조각이라도 실패하면 None (일부만 번역된 결과를 쓰지 않는다)."""
    parts = []
    try:
        for chunk in _chunks(text):
            r = httpx.get(
                TRANSLATE_URL, params={"q": chunk, "langpair": "en|ko"}, timeout=HTTP_TIMEOUT
            )
            r.raise_for_status()
            body = r.json()
            out = body["responseData"]["translatedText"]
            if (
                body.get("quotaFinished")
                or str(body.get("responseStatus")) != "200"
                or not out
                or out.upper().startswith("MYMEMORY WARNING")
            ):
                return None
            parts.append(out)
    except (httpx.HTTPError, ValueError, KeyError, TypeError):
        return None
    return " ".join(parts)


def _message_for(sign: str, on: date, fallback: str) -> str:
    """별자리+날짜별 운세 문구. 성공은 그날 끝까지, 실패는 FAIL_TTL 동안 캐시한다."""
    key = (sign, on)
    with _lock:
        hit = _cache.get(key)
        if hit and (hit[1] is None or hit[1] > time.monotonic()):
            return hit[0]

    english = _fetch_horoscope(sign)
    if english is None:
        message, expires = fallback, time.monotonic() + FAIL_TTL
    else:
        korean = _translate(english)
        if korean is not None:
            message, expires = korean, None
        else:
            message, expires = english, time.monotonic() + FAIL_TTL  # 번역 실패: 영어 원문

    with _lock:
        # 지난 날짜 항목 정리
        for k in [k for k in _cache if k[1] != on]:
            del _cache[k]
        _cache[key] = (message, expires)
    return message


def get_fortune(name: str, birth: date, on: date | None = None) -> dict:
    on = on or today()
    sign, sign_ko = zodiac_sign(birth)
    seed = hashlib.sha256(f"{name}|{birth.isoformat()}|{on.isoformat()}".encode()).digest()
    return {
        "name": name,
        "birth": birth,
        "date": on,
        "sign": sign,
        "sign_ko": sign_ko,
        "message": _message_for(sign, on, _MESSAGES[seed[0] % len(_MESSAGES)]),
        "score": 50 + seed[1] % 51,
        "lucky_number": 1 + seed[2] % 45,
    }
