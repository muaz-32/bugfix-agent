import pytest

from comments.moderation import Rejected, check
from comments.render import render_comment


def test_text_is_escaped():
    assert render_comment("<b>hi</b> & bye") == "<p>&lt;b&gt;hi&lt;/b&gt; &amp; bye</p>"


def test_paragraphs():
    assert render_comment("one\n\ntwo") == "<p>one</p><p>two</p>"


def test_link():
    assert render_comment("See [docs](https://example.com/docs)") == (
        '<p>See <a href="https://example.com/docs" rel="nofollow">docs</a></p>')


def test_link_with_title():
    html = render_comment('[site](http://example.com "Our site")')
    assert html == '<p><a href="http://example.com" title="Our site" rel="nofollow">site</a></p>'


def test_mailto():
    assert 'href="mailto:me@example.com"' in render_comment("[mail](mailto:me@example.com)")


def test_moderation():
    with pytest.raises(Rejected):
        check("   ")
