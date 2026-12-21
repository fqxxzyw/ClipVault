import html

from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import get_lexer_by_name

from clipvault.core.languages import CODE_TYPES, LEXER_ALIASES

PREVIEW_LIMIT = 20_000


def render_preview(text: str, content_type: str, theme: str, font_size: int) -> str:
    sample = text[:PREVIEW_LIMIT]
    dark = theme == "dark"
    foreground, background = ("#ecf1fa", "#2b2f36") if dark else ("#293246", "#ffffff")
    if content_type in CODE_TYPES:
        lexer = get_lexer_by_name(LEXER_ALIASES.get(content_type, content_type))
        formatter = HtmlFormatter(noclasses=True, style="native" if dark else "friendly")
        body = highlight(sample, lexer, formatter)
        family = "Cascadia Mono,Consolas,monospace"
    else:
        family = "Segoe UI Variable Text,Microsoft YaHei UI,sans-serif"
        body = "<pre>" + html.escape(sample) + "</pre>"
    if len(text) > PREVIEW_LIMIT:
        body += (
            f"<p>Preview: first {PREVIEW_LIMIT:,} characters. Use Details for the full text.</p>"
        )
    return (
        "<html><head><style>"
        f"body {{ color:{foreground}; background:{background}; }}"
        f"pre {{ white-space:pre-wrap; font-family:{family}; font-size:{font_size}px; }}"
        f"p {{ color:{foreground}; font-size:10pt; }}"
        "</style></head><body>" + body + "</body></html>"
    )
