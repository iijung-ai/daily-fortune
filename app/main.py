from datetime import date
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Form, Request
from fastapi.responses import Response
from fastapi.templating import Jinja2Templates

from app.services import constellations
from app.services.cssscope import scope_css
from app.services.fortune import get_fortune
from app.services.pdf import html_to_pdf

app = FastAPI(title="오늘의 운세")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
templates.env.filters["scope"] = scope_css

THEMES = {"1", "2"}  # 1: 미니멀 한지, 2: 새벽 별자리


def _result_ctx(name: str, birth: date, theme: str = "1", **extra) -> dict:
    f = get_fortune(name.strip(), birth)
    return {"f": f, "sky": constellations.get(f["sign"]), "theme": theme, **extra}


@app.get("/")
def index(request: Request):
    ctx = {
        "today": date.today().isoformat(),
        "sky": {"field": constellations.starfield("home")},
        "theme": "1",
    }
    return templates.TemplateResponse(request, "index.html", ctx)


# 이름·생년월일은 개인정보라 저장/로깅하지 않는다. POST 본문으로만 받는다.
# 결과 화면에는 두 시안의 마크업이 모두 들어 있고, 어느 쪽을 보여줄지는 브라우저(JS)가 정한다.
@app.post("/result")
def result(request: Request, name: str = Form(..., max_length=50), birth: date = Form(...)):
    return templates.TemplateResponse(request, "result.html", _result_ctx(name, birth))


# 같은 입력이면 같은 날 같은 결과가 나오므로 PDF 요청 때 다시 계산한다.
# PDF는 사용자가 보고 있는 시안(theme)으로 같은 템플릿을 pdf=True 로 렌더링해 Chromium으로 변환한다.
@app.post("/pdf")
def pdf(
    name: str = Form(..., max_length=50),
    birth: date = Form(...),
    theme: str = Form("1"),
):
    theme = theme if theme in THEMES else "1"
    html = templates.get_template("result.html").render(**_result_ctx(name, birth, theme, pdf=True))
    filename = quote("오늘의운세.pdf")
    return Response(
        html_to_pdf(html),
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename*=UTF-8''{filename}"},
    )
