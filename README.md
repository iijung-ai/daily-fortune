# daily-fortune

이름과 생년월일을 입력하면 오늘의 별자리 운세를 한국어로 보여주고, 결과를 PDF로 내려받을 수 있는 웹앱입니다.

> **이 저장소의 코드는 [Claude Code](https://claude.com/claude-code)로 작성한 결과물입니다.** AI와 함께 웹앱을 만들어 보는 학습 과정에서 나왔습니다.

| 시안1 · 미니멀 한지 | 시안2 · 새벽 별자리 |
|---|---|
| ![시안1](docs/screenshots/theme1-hanji.png) | ![시안2](docs/screenshots/theme2-constellation.png) |

## 기능

- 생년월일로 별자리를 계산해 그날의 운세를 보여줍니다. 점수와 행운의 숫자도 함께 나옵니다.
- 오른쪽 위 **테마** 버튼으로 두 가지 디자인을 새로고침 없이 바꿀 수 있습니다. 선택은 브라우저에 저장됩니다.
- 지금 보고 있는 화면 그대로 **PDF**로 내려받을 수 있습니다 (A4 1쪽).
- 이름과 생년월일은 서버에 저장하지 않고 외부 서비스로도 보내지 않습니다.

## 실행

[uv](https://docs.astral.sh/uv/)로 실행합니다. Python 3.15에서 개발했고, `uv`가 고른 Python 3.12에서도 설치부터 테스트까지 통과하는 것을 확인했습니다 (Windows 11). 다른 버전은 확인하지 않았습니다 (`X | None` 타입 표기를 써서 3.10 이상은 필요합니다).

```bash
uv venv                                          # .venv 가상환경 생성
uv pip install -r requirements.txt
uv run python -m playwright install chromium     # 최초 1회. PDF 생성에 쓰는 브라우저
uv run uvicorn app.main:app --reload
```

`uv run` 은 `.venv` 를 알아서 쓰므로 가상환경을 직접 활성화할 필요가 없습니다.

브라우저에서 http://127.0.0.1:8000 을 엽니다. API 키나 `.env` 설정은 필요 없습니다.

같은 네트워크의 다른 기기에서 보려면 `--host 0.0.0.0` 으로 실행하세요. Windows 방화벽이 외부 접속을 막고 있다면 허용해야 합니다. 로그인이 없는 앱이므로 인터넷에 공개하지 마세요.

### 테스트

```bash
uv run python -m pytest
```

`pytest` 만 실행하면 프로젝트 폴더가 import 경로에 없어 `No module named 'app'` 오류가 납니다. 반드시 `python -m pytest` 로 실행하세요.

테스트는 외부 API를 호출하지 않습니다 (`tests/conftest.py` 가 막아 둡니다).

## 동작 방식

```
생년월일 → 별자리 계산 → 운세 API(영어) → 번역 API(한국어) → (별자리, 날짜)별 캐시 → 화면
                                                                  └→ 실패하면 로컬 문구 / 영어 원문
```

- 점수와 행운의 숫자는 외부 API에 없어서 (이름, 생년월일, 날짜)로 앱이 직접 정합니다. 같은 입력이면 같은 날 같은 값이 나옵니다.
- PDF는 결과 HTML을 헤드리스 Chromium([Playwright](https://playwright.dev/python/))으로 변환합니다. 화면과 PDF가 같은 템플릿과 CSS를 씁니다.
- 두 디자인의 CSS는 `html[data-theme]` 아래로 범위를 한정해 한 페이지에 함께 싣습니다 (`app/services/cssscope.py`).

```
app/
  main.py                 라우트: / (입력), /result (결과), /pdf (PDF 다운로드)
  services/
    fortune.py            별자리 계산, 운세·번역 호출, 캐시, 폴백
    constellations.py     시안2의 별자리 선화 데이터
    cssscope.py           CSS 범위 한정 (Jinja 필터)
    pdf.py                HTML → PDF
  templates/              index/result 와 테마별 CSS (themes/)
tests/
```

## 외부 서비스

모두 키 없이 쓰는 무료 서비스라 **언제든 바뀌거나 중단될 수 있습니다.**

| 용도 | 서비스 | 비고 |
|---|---|---|
| 운세 문장 (영어) | [Free Horoscope API](https://freehoroscopeapi.com) | 별자리별로 하루 한 문장 |
| 한국어 번역 | [MyMemory](https://mymemory.translated.net) | 익명 사용량 한도가 있습니다 |
| 폰트 | Google Fonts | 실패하면 시스템 폰트로 대체됩니다 |

- 운세 API가 실패하면 앱 안의 한국어 문구를, 번역이 실패하면 영어 원문을 보여줍니다.
- 같은 별자리는 같은 날 같은 운세 문장이 나옵니다. 번역 한도를 아끼려고 별자리·날짜별로 캐싱합니다 (서버 메모리).
- 별자리 선화는 알아볼 수 있게 단순화한 모양이며 실제 천문 좌표가 아닙니다.

## 알아둘 점

- PDF를 만들 때마다 Chromium을 실행하므로 한 번에 1~2초 걸리고, 동시 요청이 많으면 느려집니다.
- 캐시가 프로세스 메모리에 있어서 서버를 다시 시작하거나 여러 대 띄우면 문장 표현이 조금 달라질 수 있습니다.
- 개발 서버에서 템플릿·CSS 변경까지 자동 반영하려면 `--reload-include "*.html" --reload-include "*.css"` 를 추가하세요.

## 라이선스

아직 정하지 않았습니다.
