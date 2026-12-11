"""Behavior snapshots: what every reachable page answers, to prove a change (a performance fix, a
refactor) leaves the site the same.

    snapshot.py record <name>     crawl twice and save; lines that differ between the two runs are noise
    snapshot.py compare <name>    crawl again and report every page that answers differently

Each run is in-process (Flask's test client) on a fresh copy of the seeded dev database, so pages that
write on GET can't drift. It crawls same-site links (GET only; no logout, delete, random or roll links)
as each seeded user, the Warden also in Spanish and German. Saved in ~/.cache/kettlewright-dev/snapshots/.
Query strings on /static/ URLs are ignored (cache busting), and so are CSRF tokens.
"""

from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path
from urllib.parse import urldefrag, urljoin, urlsplit

HOME = Path(os.environ.get('KW_HOME', Path.home() / '.cache/kettlewright-dev'))
SEED_DB = HOME / 'site/dev.sqlite'
STORE = HOME / 'snapshots'
MAX_PAGES = int(os.environ.get('SNAPSHOT_MAX_PAGES', '220'))  # per user and language
VISITS = [
    ('warden', 'en'),
    ('warden', 'es'),
    ('warden', 'de'),
    ('ann', 'en'),
    ('bob', 'en'),
    ('cara', 'en'),
    ('', 'en'),
]
START = [
    '/',
    '/campaigns/',
    '/users/{u}/characters/',
    '/users/{u}/parties/',
    '/tools/',
    '/tools/map/',
    '/guide/',
    '/api/v1/',
    '/api/v1/monsters',
    '/api/v1/tables',
    '/api/v1/backgrounds',
    '/about',
    '/profile',
]
SKIP = re.compile(
    r'logout|delete|remove|random|/roll|reload-page|select-language|/static/|/socket\.io|leave|reset|'
    r'cancel|/export|/print|\.pdf|mailto:|javascript:|/oauth|/discord/',
    re.I,
)
CSRF = re.compile(
    r'(name="csrf_token"[^>]*value=")[^"]+|(value=")[^"]+("[^>]*name="csrf_token")|'
    r'("csrf_token":\s*")[^"]+|(<meta name="csrf-token" content="|data-csrf=")[^"]+'
)
STATIC_QUERY = re.compile(r'(/static/[^"\'?\s)]+)\?[^"\'\s)]*')


def normalize(text: str) -> str:
    text = CSRF.sub(lambda m: ''.join(g for g in (m[1], m[2], m[4], m[5]) if g) + 'CSRF' + (m[3] or ''), text)
    return STATIC_QUERY.sub(r'\1', text)


def crawl() -> dict[str, dict]:
    os.environ.setdefault('SECRET_KEY', 'dev-only-secret')
    for name in ('FLASK_DEBUG', 'FLASK_ENV'):  # the Codespace sets FLASK_DEBUG=1; production runs without it
        os.environ.pop(name, None)
    os.environ.update(
        USE_REDIS='False',
        REQUIRE_SIGNUP_CODE='False',
        USE_CAPTCHA='False',
        LOCAL_FEATURE_ACCESS='1',
        BASE_URL='http://localhost',
        MAIL_SERVER='localhost',
        MAIL_PORT='25',
        MAIL_USE_TLS='0',
    )
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / 'dev.sqlite'
        shutil.copy(SEED_DB, db)
        os.environ['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db}'
        from app import create_app

        app = create_app()
        app.config['TESTING'] = True
        pages: dict[str, dict] = {}
        for user, lang in VISITS:
            client = app.test_client()
            if user:
                html = client.get('/login').get_data(as_text=True)
                token = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', html) or re.search(
                    r'value="([^"]+)"[^>]*name="csrf_token"', html
                )
                client.post(
                    '/login', data={'csrf_token': token[1], 'email': f'{user}@example.com', 'password': 'password'}
                )
            client.get(f'/?lang={lang}')  # remembered in the kw_lang cookie
            queue = [p.format(u=user or 'warden') for p in START]
            seen: set[str] = set()
            while queue and len(seen) < MAX_PAGES:
                path = queue.pop(0)
                if path in seen:
                    continue
                seen.add(path)
                response = client.get(path)
                kind = response.mimetype or ''
                body = response.get_data()
                text = (
                    normalize(body.decode('utf-8', 'replace'))
                    if kind.startswith(('text/', 'application/json'))
                    else None
                )
                pages[f'{user or "-"} {lang} {path}'] = {
                    'status': response.status_code,
                    'type': kind,
                    'location': normalize(response.headers.get('Location', '')),
                    'lines': text.splitlines() if text is not None else None,
                    'bytes': None if text is not None else len(body),
                }
                if kind == 'text/html' and response.status_code == 200:
                    for href in re.findall(r'(?:href|hx-get)="([^"#][^"]*)"', text or ''):
                        url = urldefrag(urljoin('http://localhost' + path, href.replace('&amp;', '&')))[0]
                        parts = urlsplit(url)
                        if parts.netloc == 'localhost' and not SKIP.search(url):
                            link = parts.path + (f'?{parts.query}' if parts.query else '')
                            if link not in seen:
                                queue.append(link)
        return pages


def unstable_lines(a: dict, b: dict) -> list[int] | None:
    """Line numbers that differ between two runs of a page; None when the page's shape itself varies."""
    if a['lines'] is None or b['lines'] is None:
        return None if a['bytes'] != b['bytes'] else []
    if len(a['lines']) != len(b['lines']):
        return None
    return [i for i, (x, y) in enumerate(zip(a['lines'], b['lines'])) if x != y]


def main() -> int:
    if len(sys.argv) != 3 or sys.argv[1] not in ('record', 'compare'):
        print(__doc__)
        return 2
    command, name = sys.argv[1:]
    path = STORE / f'{name}.json'
    if command == 'record':
        first, second = crawl(), crawl()
        noise = {key: unstable_lines(first[key], second[key]) for key in first if key in second}
        STORE.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({'pages': first, 'noise': noise}))
        varying = sum(1 for v in noise.values() if v is None)
        masked = sum(len(v) for v in noise.values() if v)
        print(
            f'Recorded {len(first)} pages to {path}: {masked} noisy lines masked, {varying} pages that vary in shape '
            f'(compared by status only), {len(set(first) ^ set(second))} pages seen in only one run.'
        )
        return 0
    saved = json.loads(path.read_text())
    before, noise, now = saved['pages'], saved['noise'], crawl()
    problems = []
    for key in sorted(set(before) | set(now)):
        if key not in now or key not in before:
            problems.append(f'{key}: {"no longer reached" if key in before else "newly reached"}')
            continue
        a, b = before[key], now[key]
        if (a['status'], a['type'], a['location']) != (b['status'], b['type'], b['location']):
            problems.append(
                f'{key}: {a["status"]} {a["type"]} {a["location"]} -> {b["status"]} {b["type"]} {b["location"]}'
            )
            continue
        skip = noise.get(key, [])
        if skip is None:
            continue
        if a['lines'] is None:
            if a['bytes'] != b['bytes']:
                problems.append(f'{key}: {a["bytes"]} bytes -> {b["bytes"]}')
            continue
        if len(a['lines']) != len(b['lines']):
            # Lines moved, so the noise mask (by line number) can't be applied as is: diff, then drop the changes
            # that only replace noisy lines one for one.
            old, new, noisy = (
                [normalize(line) for line in a['lines']],
                [normalize(line) for line in b['lines']],
                set(skip),
            )
            hunks = [
                (op, i1, i2, j1, j2)
                for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes()
                if op != 'equal' and not (op == 'replace' and i2 - i1 == j2 - j1 and noisy.issuperset(range(i1, i2)))
            ]
            if hunks:
                removed = sum(i2 - i1 for _, i1, i2, _, _ in hunks)
                added = sum(j2 - j1 for _, _, _, j1, j2 in hunks)
                _, i1, i2, j1, j2 = next(
                    (h for h in hunks if any(line.strip() for line in old[h[1] : h[2]] + new[h[3] : h[4]])), hunks[0]
                )
                shown = [f'    - {line.strip()[:160]}' for line in old[i1:i2] if line.strip()][:3]
                shown += [f'    + {line.strip()[:160]}' for line in new[j1:j2] if line.strip()][:3]
                problems.append(
                    f'{key}: {len(a["lines"])} lines -> {len(b["lines"])} (-{removed} +{added} in '
                    f'{len(hunks)} places); first:\n' + '\n'.join(shown)
                )
            continue
        diffs = [i for i, (x, y) in enumerate(zip(a['lines'], b['lines'])) if x != y and i not in set(skip)]
        if diffs:
            i = diffs[0]
            problems.append(
                f'{key}: {len(diffs)} lines differ; first at line {i + 1}:\n'
                f'    - {a["lines"][i][:160]}\n    + {b["lines"][i][:160]}'
            )
    print(f'Compared {len(now)} pages with snapshot "{name}" ({len(before)} recorded): {len(problems)} differ.')
    for problem in problems:
        print(f'- {problem}')
    return 1 if problems else 0


if __name__ == '__main__':
    sys.exit(main())
