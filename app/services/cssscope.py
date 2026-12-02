"""CSS 규칙을 prefix 아래로 한정한다 (두 디자인 시안을 한 페이지에 함께 담기 위함).

`:root`/`html` 은 prefix 자체로, 나머지 선택자는 `prefix 선택자` 로 바꾼다.
@media 안쪽은 재귀로 처리하고, @page/@keyframes 는 그대로 둔다.
"""
import re

from markupsafe import Markup


def _scope(css: str, prefix: str) -> str:
    out, i, n = [], 0, len(css)
    while i < n:
        j = css.find("{", i)
        if j == -1:
            break
        head = css[i:j].strip()
        depth, k = 1, j + 1
        while k < n and depth:
            depth += {"{": 1, "}": -1}.get(css[k], 0)
            k += 1
        body = css[j + 1 : k - 1]
        i = k
        if head.startswith(("@media", "@supports")):
            out.append(f"{head}{{{_scope(body, prefix)}}}")
        elif head.startswith("@"):
            out.append(f"{head}{{{body}}}")
        else:
            sels = []
            for s in (x.strip() for x in head.split(",")):
                sels.append(prefix if s in (":root", "html") else f"{prefix} {s}")
            out.append(f"{','.join(sels)}{{{body}}}")
    return "".join(out)


def scope_css(css: str, prefix: str) -> Markup:
    """Jinja 필터. 결과는 CSS이므로 자동 이스케이프되지 않게 Markup 으로 돌려준다."""
    css = re.sub(r"/\*.*?\*/", "", str(css), flags=re.S)
    return Markup(_scope(css, prefix))
