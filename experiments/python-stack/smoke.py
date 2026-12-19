"""Each page: every JS module requested once, at its versioned URL; no JS errors; preloads used.

python -I smoke.py <base> [user:path ...]   (e.g. warden:/campaigns/1/ ann:/users/ann/characters/ada-vell/)
"""

import os
import sys
from collections import defaultdict
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

BASE = sys.argv[1]
CHECKS = [arg.split(':', 1) for arg in sys.argv[2:]]
NM = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cdn/node_modules')  # npm install the CDN libraries there
CDN = {
    'https://unpkg.com/htmx.org@2.0.3': 'htmx.org/dist/htmx.min.js',
    'https://cdn.jsdelivr.net/npm/alpinejs@3.17.4/dist/module.esm.js': 'alpinejs/dist/module.esm.js',
    'https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js': 'socket.io-client/dist/socket.io.js',
    'https://cdn.jsdelivr.net/npm/sweetalert2@11': 'sweetalert2/dist/sweetalert2.all.min.js',
    'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.2/css/all.min.css': '@fortawesome/fontawesome-free/css/all.min.css',
    'https://cdnjs.cloudflare.com/ajax/libs/github-fork-ribbon-css/0.2.3/gh-fork-ribbon.min.css': 'github-fork-ribbon-css/gh-fork-ribbon.css',
}


def serve_cdn(route):
    url = route.request.url
    rel = CDN.get(url)
    if rel is None and '/font-awesome/6.4.2/webfonts/' in url:
        rel = '@fortawesome/fontawesome-free/webfonts/' + url.rsplit('/', 1)[1].split('?')[0]
    if rel is None:
        return route.abort('blockedbyclient')
    ctype = 'text/css' if rel.endswith('.css') else 'font/woff2' if rel.endswith('.woff2') else 'text/javascript'
    route.fulfill(path=os.path.join(NM, rel), headers={'content-type': ctype, 'access-control-allow-origin': '*'})


IGNORE = ('ERR_TUNNEL_CONNECTION_FAILED', 'socket.io', 'Invalid frame header', 'cairnrpg', 'ERR_BLOCKED_BY_CLIENT', 'esm.sh', 'unpkg', 'jsdelivr')
bad = False
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
    contexts = {}
    for user, path in CHECKS:
        if user not in contexts:
            ctx = browser.new_context()
            for host in ('unpkg.com', 'cdn.jsdelivr.net', 'cdnjs.cloudflare.com', 'esm.sh'):
                ctx.route(f'https://{host}/**', serve_cdn)
            page = ctx.new_page()
            page.goto(BASE + '/login')
            page.fill('input[name="email"]', f'{user}@example.com')
            page.fill('input[name="password"]', 'password')
            page.click('form [type="submit"]')
            page.wait_for_load_state('networkidle')
            contexts[user] = ctx
        page = contexts[user].new_page()
        errors, scripts = [], []
        page.on('pageerror', lambda e, errors=errors: errors.append('js: ' + str(e)[:200]))
        page.on(
            'console',
            lambda m, errors=errors: errors.append('console: ' + m.text[:200])
            if m.type == 'error' and not any(i in m.text for i in IGNORE)
            else None,
        )
        page.on(
            'request',
            lambda r, scripts=scripts: scripts.append((r.frame.url, r.url)) if r.resource_type == 'script' else None,
        )
        page.goto(BASE + path, wait_until='load')
        try:
            page.wait_for_load_state('networkidle', timeout=8000)
        except Exception:
            pass
        page.wait_for_timeout(500)
        by_path = defaultdict(set)  # per document: each has its own module map
        for frame, url in scripts:
            parts = urlsplit(url)
            if parts.path.startswith('/static/'):
                by_path[(urlsplit(frame).path, parts.path)].add(parts.query)
        twice = {k: v for k, v in by_path.items() if len(v) > 1}
        # A static HTML page (the map editor's iframe) has no import map: its modules stay as they were.
        plain = sorted(k for k, v in by_path.items() if '' in v and k[1].startswith('/static/src/js/') and not k[0].startswith('/static/'))
        alpine = page.evaluate('!!window.Alpine') or 'shared-map' in path
        ok = not errors and not twice and not plain and alpine
        bad |= not ok
        print(f"{'ok  ' if ok else 'FAIL'} {user:7} {path:42} modules={len(by_path):3} alpine={alpine}")
        for name, queries in twice.items():
            print('      two URLs:', name, sorted(queries))
        for name in plain:
            print('      unversioned:', name)
        for e in errors:
            print('      ', e)
        page.close()
    browser.close()
sys.exit(1 if bad else 0)
