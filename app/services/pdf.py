"""결과 HTML을 헤드리스 Chromium(Playwright)으로 PDF로 변환한다.

화면(result.html)과 같은 템플릿/CSS를 쓰므로 화면과 PDF 디자인이 일치한다.
최초 1회 `python -m playwright install chromium` 이 필요하다.
"""
from playwright.sync_api import sync_playwright


def html_to_pdf(html: str) -> bytes:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        try:
            page = browser.new_page()
            page.set_content(html, wait_until="networkidle")
            page.evaluate("document.fonts.ready")
            return page.pdf(format="A4", print_background=True, prefer_css_page_size=True)
        finally:
            browser.close()
