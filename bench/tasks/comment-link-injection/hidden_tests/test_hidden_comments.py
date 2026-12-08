from html.parser import HTMLParser

import pytest

from comments.render import render_comment


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.links.append(dict(attrs))


def links(html):
    parser = Links()
    parser.feed(html)
    return parser.links


@pytest.mark.parametrize("url", [
    "javascript:alert(document.cookie)",
    "JavaScript:alert(1)",
    "jav&#x61;script:alert(1)",
    "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
    "vbscript:msgbox(1)",
])
def test_unsafe_urls_are_not_links(url):
    html = render_comment(f"[click me]({url})")
    assert links(html) == []
    assert "click me" in html


def test_quotes_cannot_add_attributes():
    html = render_comment('[x](https://example.com/"onmouseover="alert(1))')
    for attrs in links(html):
        assert set(attrs) <= {"href", "title", "rel"}


@pytest.mark.parametrize("url", ["https://example.com/a?b=1&c=2", "http://example.com", "mailto:me@example.com"])
def test_safe_urls_still_work(url):
    found = links(render_comment(f"[x]({url})"))
    assert len(found) == 1 and found[0]["href"] == url
