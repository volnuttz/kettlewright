"""Cleaning HTML in text people write, and links for the web addresses in it.

nh3 (ammonia, in Rust) decides what is safe: every function here that returns HTML passes it through nh3, or adds to
what nh3 returned. The patterns read text anyone can send, so each one goes through it once: nothing they read is
tried again from a later start (possessive quantifiers, and lookbehinds that refuse to start in the middle of a run).
Keep it that way: a pattern that starts over at every letter takes minutes on a long description."""

from __future__ import annotations

import re
from collections.abc import Set
from html import escape, unescape

import nh3

# Where a removed tag leaves a line break, so that the words on either side stay apart.
BLOCK_TAGS = {
    'address', 'article', 'aside', 'blockquote', 'details', 'dialog', 'dd', 'div', 'dl', 'dt', 'fieldset',
    'figcaption', 'figure', 'footer', 'form', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'header', 'hgroup', 'hr', 'li',
    'main', 'nav', 'ol', 'p', 'pre', 'section', 'table', 'ul',
}  # fmt: skip

# What short fields and notes may hold.
TEXT_TAGS = {'a', 'abbr', 'acronym', 'b', 'blockquote', 'code', 'em', 'i', 'li', 'ol', 'strong', 'ul'}
NO_ATTRIBUTES: dict[str, set[str]] = {'*': set()}  # nh3 allows title and lang on every tag unless told otherwise
TEXT_ATTRIBUTES = {**NO_ATTRIBUTES, 'a': {'href', 'title'}, 'abbr': {'title'}, 'acronym': {'title'}}

# A link's address: http, https, mailto, or within the site. A colon before any slash is another scheme, also one with
# invisible characters in its name, which nh3 would take for a page's name.
SAFE_ADDRESS = re.compile(r'https?:|mailto:|[^:/?#]*+(?:[/?#]|\Z)', re.I)

# A comment, a tag, or a tag that never ends, as the HTML tokenizer reads them: quoted attribute values may hold ">".
# The last one takes the rest of the text, since no later "<" can start a tag then.
MARKUP = re.compile(
    r'''(?P<comment><!--.*?(?:-->|\Z))'''
    r'''|<(?P<close>/?)(?P<name>[a-z][^\s/>]*+)'''
    r'''(?:[^>=]++|=\s*+(?:"[^"]*+"|'[^']*+'|[^\s>"'][^\s>]*+|(?=>)))*+>'''
    r'''|(?P<unfinished></?[a-z].*+)''',
    re.I | re.S,
)


def drop_tags(html: str, allowed: Set[str]) -> str:
    """Take out the tags cleaning would remove: a line break for a block tag (a <div> in old rich text, say),
    nothing for the others, and their text stays.

    nh3 builds the whole tree first, and by HTML's rules a <div> or <dialog> closes the paragraph it is in, so the
    words after it would fall out of the paragraph onto a line of their own. nh3 still cleans what this returns."""

    def replace(match: re.Match[str]) -> str:
        if match['comment']:
            return ''
        if match['unfinished']:
            return '&lt;' + match['unfinished'][1:]
        name = match['name'].lower()
        if name in allowed:
            return match[0]
        return '\n' if match.start() and not match['close'] and name in BLOCK_TAGS else ''

    return MARKUP.sub(replace, html)


def strip_tags(html: str, allowed: Set[str] = frozenset()) -> str:
    """The HTML with only the allowed tags, without attributes. The text of the others stays."""
    cleaned = nh3.clean(drop_tags(html, allowed), tags=set(allowed), attributes=NO_ATTRIBUTES, clean_content_tags=set())
    return cleaned.replace('&nbsp;', '\xa0')


def clean_text(text: str) -> str:
    """A field's text, safe as HTML: simple formatting stays, and any other tag shows as it was typed."""

    def replace(match: re.Match[str]) -> str:
        if match['comment']:
            return ''
        if match['unfinished']:
            return '&lt;' + match['unfinished'][1:]
        return match[0] if match['name'].lower() in TEXT_TAGS else escape_brackets(match[0])

    cleaned = nh3.clean(
        MARKUP.sub(replace, text),
        tags=TEXT_TAGS,
        attributes=TEXT_ATTRIBUTES,
        attribute_filter=lambda tag, name, value: value if name != 'href' or SAFE_ADDRESS.match(value) else None,
        url_schemes={'http', 'https', 'mailto'},
        link_rel=None,
        clean_content_tags=set(),
    )
    return cleaned.replace('&nbsp;', '\xa0')


def escape_brackets(text: str) -> str:
    return text.replace('<', '&lt;').replace('>', '&gt;')


# The endings that make a word with dots in it a web address (example.com, but not "and.then").
TLDS = frozenset(
    """ac ad ae aero af ag ai al am an ao aq ar arpa as asia at au aw ax az ba bb bd be bf bg bh bi biz bj bm bn bo br
    bs bt bv bw by bz ca cat cc cd cf cg ch ci ck cl cm cn co com coop cr cu cv cx cy cz de dj dk dm do dz ec edu ee
    eg er es et eu fi fj fk fm fo fr ga gb gd ge gf gg gh gi gl gm gn gov gp gq gr gs gt gu gw gy hk hm hn hr ht hu id
    ie il im in info int io iq ir is it je jm jo jobs jp ke kg kh ki km kn kp kr kw ky kz la lb lc li lk lr ls lt lu
    lv ly ma mc md me mg mh mil mk ml mm mn mo mobi mp mq mr ms mt mu museum mv mw mx my mz na name nc ne net nf ng ni
    nl no np nr nu nz om org pa pe pf pg ph pk pl pm pn post pr pro ps pt pw py qa re ro rs ru rw sa sb sc sd se sg sh
    si sj sk sl sm sn so sr ss st su sv sx sy sz tc td tel tf tg th tj tk tl tm tn to tp tr travel tt tv tw tz ua ug
    uk us uy uz va vc ve vg vi vn vu wf ws xxx ye yt yu za zm zw""".split()
)

# Not after "@" (an email address) or "://" (another kind of address, such as ftp).
ADDRESS = re.compile(
    r'''(?<![\w.@-])(?<!://)-*+(?P<url>(?P<scheme>https?://)?+(?P<host>\w[\w-]*+(?:\.[\w-]++)++)'''
    r'''(?::\d++)?+(?:[/?][^\s{}|\\^`<>"]*+)?+)''',
    re.I,
)


def link_addresses(html: str) -> str:
    """Make links of the bare web addresses (example.com, https://example.com/page) in clean HTML, except in links,
    code and preformatted text."""
    if '.' not in html:
        return html
    parts = []
    end = 0
    skipping = 0  # how many links, <pre> or <code> we are in
    for match in MARKUP.finditer(html):
        text = html[end : match.start()]
        parts += [text if skipping else _link_text(text), match[0]]
        if (match['name'] or '').lower() in {'a', 'pre', 'code'}:
            skipping += -1 if match['close'] else 1
        end = match.end()
    text = html[end:]
    return ''.join([*parts, text if skipping else _link_text(text)])


def _link_text(html: str) -> str:
    """link_addresses for the text between two tags."""
    text = unescape(html)
    parts = []
    end = 0
    for match in ADDRESS.finditer(text):
        if match['host'].rpartition('.')[2].lower() not in TLDS:
            continue
        url = _without_punctuation(match['url'])
        start = match.start('url')
        href = escape(url if match['scheme'] else 'http://' + url)
        parts += [escape(text[end:start], quote=False), f'<a href="{href}">{escape(url, quote=False)}</a>']
        end = start + len(url)
    return ''.join([*parts, escape(text[end:], quote=False)]) if parts else html


def _without_punctuation(url: str) -> str:
    """The address without the sentence's punctuation after it: a period, a comma, or a parenthesis it didn't open."""
    unopened = url.count(')') - url.count('(')
    end = len(url)
    while url[end - 1] in '.,' or (url[end - 1] == ')' and unopened > 0):
        unopened -= url[end - 1] == ')'
        end -= 1
    return url[:end]
