"""Cleaning the HTML in people's text, and links for the web addresses in it."""

import time

import pytest

from app.lib.rich_content import RICH_PREFIX, render_content, render_inline
from app.lib.sanitize import clean_text, link_addresses, strip_tags


def test_clean_text_keeps_simple_formatting_and_shows_other_tags_as_typed():
    assert clean_text('<b>Bold</b> & <em>more</em>') == '<b>Bold</b> &amp; <em>more</em>'
    assert clean_text('<script>alert(1)</script>') == '&lt;script&gt;alert(1)&lt;/script&gt;'
    assert clean_text('<img src=x onerror=alert(1)>') == '&lt;img src=x onerror=alert(1)&gt;'
    assert clean_text('<Custom> name <!-- note -->') == '&lt;Custom&gt; name '
    assert clean_text('<b>open') == '<b>open</b>'


def test_clean_text_only_keeps_safe_attributes_and_addresses():
    assert clean_text('<a href="https://a.com" title="t" onclick="x()">y</a>') == (
        '<a href="https://a.com" title="t">y</a>'
    )
    assert clean_text('<a href="javascript:x()">y</a>') == '<a>y</a>'
    assert clean_text('<a href="java\u200bscript:x()">y</a>') == '<a>y</a>'
    assert clean_text('<a href="/users/ada?x=1:2">y</a>') == '<a href="/users/ada?x=1:2">y</a>'
    assert clean_text('<b title="t" lang="en">y</b>') == '<b>y</b>'


def test_plain_characters_are_not_taken_for_tags():
    assert clean_text('x < 5, <3, 5<x and y > 3') == 'x &lt; 5, &lt;3, 5&lt;x and y &gt; 3'
    assert clean_text('a <b c d') == 'a &lt;b c d'
    assert clean_text('one\u00a0two') == 'one\u00a0two'


def test_cleaning_twice_changes_nothing_more():
    for text in ('Tom & Jerry', '<Custom>', '<b>x</b> < y', 'a <b c', '&lt;script&gt;'):
        assert clean_text(clean_text(text)) == clean_text(text)


def test_strip_tags_keeps_the_words():
    assert strip_tags('<p title="a>b">One <u>two</u></p><script>three</script>', {'p'}) == '<p>One two</p>three'
    assert strip_tags('<div>One</div><div>Two</div>') == 'One\nTwo'


@pytest.mark.parametrize(
    'text, address, shown',
    [
        ('Visit example.com today', 'http://example.com', 'example.com'),
        ('At https://example.org/x.', 'https://example.org/x', 'https://example.org/x'),
        ('(see example.com/a_(b)), ok', 'http://example.com/a_(b)', 'example.com/a_(b)'),
        ('example.com:8080/x?a=1&amp;b=2', 'http://example.com:8080/x?a=1&amp;b=2', 'example.com:8080/x?a=1&amp;b=2'),
        ('&lt;example.com/x&gt;', 'http://example.com/x', 'example.com/x'),
    ],
)
def test_web_addresses_become_links(text, address, shown):
    assert link_addresses(text) == text.replace(shown, f'<a href="{address}">{shown}</a>')


@pytest.mark.parametrize(
    'html',
    [
        'me@example.com',
        'ftp://example.com',
        'Yes...no, and.then',
        '<a href="https://a.com">b.com</a>',
        '<pre>a.com</pre> <code>b.com</code>',
        '<img src="https://a.com/b.png" alt="c.com">',
    ],
)
def test_other_text_with_dots_does_not(html):
    assert link_addresses(html) == html


def test_an_address_cannot_break_out_of_its_link():
    rendered = str(render_content(RICH_PREFIX + 'example.com/&quot;onmouseover=x() example.com/&lt;script&gt;'))
    assert '<script' not in rendered and rendered.count('<a href="http://example.com/"') == 2


@pytest.mark.parametrize(
    'unit',
    ['a.b-', 'a-', 'a.', 'a@', '(', 'a.com)', 'example.com/(', 'http://', '-', '<a ', '</a ', '<', '<a b="', "<a b='",
     '<a b=" c=\' ', '<a =', '<!--', '<!', '<b>', '<a>', '<div>', '&lt;', 'a='],
)  # fmt: skip
def test_hostile_text_takes_no_longer_than_its_length(unit):
    """40 KB that patterns with backtracking read again from every letter: they took from 10 seconds to minutes."""
    text = unit * (40_000 // len(unit))
    start = time.process_time()
    clean_text(text)
    strip_tags(text)
    link_addresses(text)
    assert time.process_time() - start < 2


@pytest.mark.parametrize('unit', ['a.b-', '<a '])
def test_a_hostile_description_renders_quickly(unit):
    text = unit * (40_000 // len(unit))
    start = time.process_time()
    render_content(RICH_PREFIX + text)
    render_inline(text)
    assert time.process_time() - start < 2
