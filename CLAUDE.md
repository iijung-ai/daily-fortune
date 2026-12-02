# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 프로젝트

FastAPI 기반 "오늘의 운세" 웹 페이지. 운세 문장은 외부 무료 API(영어)에서 가져와 무료 번역 API로 한국어로 바꿔 보여준다. 확정되지 않은 내용은 추측해서 적지 않는다.

## 기능 흐름

1. 사용자가 이름과 생년월일을 입력한다.
2. 서버가 운세를 생성해 결과 화면에 보여준다.
3. 사용자가 결과를 PDF로 다운로드할 수 있다.

- 이름과 생년월일은 개인정보다. 로그에 남기거나 저장하지 않고, 요청 처리 중에만 사용한다 (저장이 필요해지면 먼저 사용자에게 확인한다).
- 앱이 런타임에 PDF를 만드는 기능이다. `.claude/skills/pdf/` 는 Claude Code용 스킬이라 앱 코드가 import하지 않는다. 앱은 화면 HTML을 Playwright(헤드리스 Chromium)로 PDF로 변환한다.

## 명령어

```
uv venv && uv pip install -r requirements.txt       # 의존성은 requirements.txt 하나 (pyproject 없음)
uv run python -m playwright install chromium        # 최초 1회, PDF 생성에 필요
uv run uvicorn app.main:app --reload --reload-include "*.html" --reload-include "*.css"   # http://127.0.0.1:8000 (기본 --reload 는 .py 만 감시)
uv run python -m pytest                             # 전체 테스트
uv run python -m pytest tests/test_app.py::test_pdf_download   # 단일 테스트
```

- `pytest` 를 직접 실행하면 `No module named 'app'` 으로 실패한다 (루트가 import 경로에 없다). 항상 `python -m pytest`.
- `uv run` 은 `.venv` 를 자동으로 쓰므로 활성화가 필요 없다.

린트 도구는 아직 없다.

## 아키텍처

- `app/main.py`: 라우트 3개. `GET /` 입력 폼, `POST /result` 결과 화면, `POST /pdf` PDF 다운로드 (Jinja2 서버 렌더링).
- 디자인 시안이 2개(1: 미니멀 한지, 2: 새벽 별자리)이고 사용자가 오른쪽 위 "테마" 버튼으로 새로고침 없이 바꾼다. 구조는 이렇다.
  - `index.html`/`result.html` 은 두 시안의 마크업을 모두 담고, 시안 전용 요소에 `only-1`/`only-2` 클래스를 붙인다. `<html data-theme="1|2">` 값에 따라 CSS가 반대쪽을 숨긴다 (`themes/common.css`). 공통 요소(`.message`, `.actions` 등)는 하나만 두고 시안별 CSS가 다르게 꾸민다.
  - 시안별 CSS는 `themes/t1.css`, `themes/t2.css` 이고 `_head.html` 이 `scope` 필터(`app/services/cssscope.py`)로 `html[data-theme="N"]` 아래로 한정해 인라인 include 한다. 그래서 두 파일의 클래스 이름이 겹쳐도(`.sheet`, `.btn`, `--line` 등) 충돌하지 않는다. 새 CSS는 이 두 파일에 `:root`, `body`, 일반 선택자로 쓰면 자동으로 한정된다.
  - 선택한 시안은 `localStorage["theme"]` 에 저장된다. `_head.html` 의 인라인 스크립트가 페이지가 그려지기 전에 속성을 정해 깜빡임이 없고, 버튼 로직은 `_switch.html` 에 있다.
  - `/pdf` 는 폼의 `theme` 값(버튼을 누를 때마다 JS가 갱신)으로 PDF를 그 시안으로 만든다. 알 수 없는 값은 `1`.
- 시안2는 사용자의 별자리를 선화로 그린다. 별자리 좌표는 `app/services/constellations.py` 에 있고 실제 천문 좌표가 아니라 단순화한 모양이다. 시안2로 바꾸면 선이 그려지는 애니메이션이 재생되고, PDF 렌더링일 때(`pdf=True` -> `.static`)는 꺼서 반쯤 그려진 상태가 찍히지 않게 한다.
- `app/services/fortune.py`: `get_fortune(name, birth)` 가 운세 dict를 만든다. 생년월일 -> 별자리 -> 운세 API -> 번역 -> (별자리, 날짜) 인메모리 캐시 순이다. 점수와 행운의 숫자는 외부 API에 없어서 (이름, 생년월일, 날짜) 해시로 항상 로컬에서 정한다. `/pdf` 는 저장된 결과가 아니라 이 함수를 다시 호출해 화면과 일치시키므로, 같은 날 문구가 바뀌지 않도록 캐시가 필수다.
- CSS가 `<style>` 로 인라인 include 되므로 화면과 PDF가 같은 스타일을 쓴다. PDF는 `set_content` 로 렌더링되어 상대 경로 `<link>` 를 못 읽기 때문에 CSS를 외부 파일로 분리하면 PDF에서 스타일이 사라진다.
- `/pdf` 는 `result.html` 을 `pdf=True` 로 렌더링한다 (이때 버튼 영역과 테마 버튼 `{% if not pdf %}` 이 빠진다). 변환은 `app/services/pdf.py` 의 `html_to_pdf` 가 요청마다 Chromium을 띄워 처리한다.
- 폰트는 Google Fonts의 Noto Serif KR(시안1), Hahmlet·IBM Plex Sans KR(시안2)을 `<link>` 로 불러오고, 실패하면 시스템 바탕체·맑은 고딕으로 대체된다. PDF 생성 시 이 요청이 나가므로 오프라인 환경에서는 시스템 폰트로 나온다.
- Windows에서는 `zoneinfo` 가 `tzdata` 패키지 없이 `Asia/Seoul` 을 못 찾는다 (`requirements.txt` 에 포함).

## 외부 API

둘 다 키가 필요 없다 (2026-12 기준 확인). 제3자 무료 서비스라 언제든 사라질 수 있다 (비슷한 aztro API는 이미 종료됐다).

- 운세: `GET https://freehoroscopeapi.com/api/v1/get-horoscope/daily?sign=<소문자 영어 별자리>` -> `{"data": {"horoscope": "<영어>"}}`. 잘못된 별자리는 HTTP 400. 공개된 호출 제한 정책은 없다.
- 번역: MyMemory `GET https://api.mymemory.translated.net/get?q=...&langpair=en|ko`. 요청당 약 500자 제한이라 문장 단위로 450자 이하로 나눠 보낸다. 익명 일일 한도는 자료마다 달라(약 5천자) 확인하지 못했고, 한도 초과 시 `quotaFinished` 또는 `MYMEMORY WARNING` 문구가 온다.
- 폴백: 운세 API 실패 -> 로컬 한국어 문구, 번역 실패(일부 조각만 실패해도) -> 영어 원문. 성공은 그날 끝까지, 실패는 10분(`FAIL_TTL`)만 캐시한다. 그래서 실패 직후 `/pdf` 가 늦게 성공하면 화면과 문구가 달라질 수 있다.
- 외부로 나가는 것은 별자리 이름과 운세 문장뿐이다. 이름·생년월일은 보내지 않는다.
- 캐시는 프로세스 메모리라 서버를 여러 개 띄우면 서버마다 따로 호출한다. 날짜 기준 시간대는 `Asia/Seoul`.
- 테스트는 `tests/conftest.py` 가 외부 호출을 자동으로 막는다. 실제 API를 때리는 테스트는 없다.

## 기타

- `.claude/skills/pdf/` 는 `anthropics/skills` 에서 가져온 외부 스킬이다. 직접 수정하지 않는다 (`skills-lock.json` 에 해시가 고정되어 있다).
