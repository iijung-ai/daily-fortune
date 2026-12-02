import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)
DATA = {"name": "홍길동", "birth": "1990-05-17"}


def test_index():
    assert client.get("/").status_code == 200


def test_result_is_deterministic():
    a = client.post("/result", data=DATA)
    b = client.post("/result", data=DATA)
    assert a.status_code == 200 and "홍길동" in a.text
    assert a.text == b.text


def test_pdf_download():
    r = client.post("/pdf", data=DATA)
    assert r.status_code == 200
    assert r.headers["content-type"] == "application/pdf"
    assert r.content.startswith(b"%PDF")


def test_invalid_birth_rejected():
    assert client.post("/result", data={"name": "a", "birth": "nope"}).status_code == 422


def test_result_contains_both_themes_and_switch():
    r = client.post("/result", data=DATA)
    assert "황소자리" in r.text
    assert "only-1" in r.text and "only-2" in r.text
    assert 'data-set-theme="1"' in r.text and 'data-set-theme="2"' in r.text
    assert 'name="theme"' in r.text


def test_css_is_scoped_per_theme():
    html = client.get("/").text
    assert 'html[data-theme="1"] .sheet' in html and 'html[data-theme="2"] .sheet' in html
    assert "&gt;" not in html and "&#34;" not in html  # CSS가 이스케이프되지 않았는지


@pytest.mark.parametrize("theme", ["1", "2", "bogus"])
def test_pdf_for_each_theme(theme):
    p = client.post("/pdf", data={**DATA, "theme": theme})
    assert p.status_code == 200 and p.content.startswith(b"%PDF")


def test_pdf_has_no_switch_or_actions(monkeypatch):
    from app import main

    seen = {}
    monkeypatch.setattr(main, "html_to_pdf", lambda html: seen.setdefault("html", html).encode())
    client.post("/pdf", data={**DATA, "theme": "2"})
    assert 'data-theme="2"' in seen["html"]
    assert 'class="tm' not in seen["html"] and "PDF 다운로드" not in seen["html"]


def test_scope_css_rules():
    from app.services.cssscope import scope_css

    out = str(scope_css(":root{--a:1} body{margin:0} .x, .y > p{color:red} @media (max-width:5px){.x{top:0}} @keyframes k{to{opacity:1}}", "P"))
    assert "P{--a:1}" in out and "P body{margin:0}" in out
    assert "P .x,P .y > p{color:red}" in out
    assert "@media (max-width:5px){P .x{top:0}}" in out
    assert "@keyframes k{to{opacity:1}}" in out


def test_all_signs_have_constellation():
    from app.services import constellations, fortune

    for _, _, key, _ in fortune._SIGNS:
        d = constellations.get(key)
        assert d["paths"] and 0 <= d["bright"] < len(d["points"])
