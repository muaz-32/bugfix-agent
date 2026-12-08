"""Render user comments to HTML. Comments are plain text plus [label](url) links."""
import re
from html import escape

LINK = re.compile(r'\[([^\]]+)\]\(([^)\s]+)(?:\s+"([^"]*)")?\)')


def render_inline(text: str) -> str:
    out, pos = [], 0
    for m in LINK.finditer(text):
        out.append(escape(text[pos:m.start()], quote=False))
        label, url, title = m.group(1), m.group(2), m.group(3)
        attrs = f'href="{url}"'
        if title:
            attrs += f' title="{title}"'
        out.append(f'<a {attrs} rel="nofollow">{escape(label, quote=False)}</a>')
        pos = m.end()
    out.append(escape(text[pos:], quote=False))
    return "".join(out)


def render_comment(text: str) -> str:
    paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
    return "".join(f"<p>{render_inline(p)}</p>" for p in paragraphs)
