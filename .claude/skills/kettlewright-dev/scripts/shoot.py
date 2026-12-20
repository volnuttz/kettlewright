"""Visit pages of the local dev site as a seeded user: screenshots plus problems found.

python shoot.py [--user warden] [--out DIR] [--phone] [--dark] [--full | --element SEL] [--base URL] PATH [PATH ...]

For each path it saves DIR/<slug>[-m][-dark].png and prints: HTTP status, console errors,
failed requests, and horizontal overflow (page wider than the viewport). Exit code 1 if
any page had a problem, so it doubles as a smoke test. Desktop is 1280x900; --phone is
390x844 touch. Run with the kettlewright venv's python (venv.sh prints it).
"""

import argparse
import re
import os
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument('paths', nargs='+')
ap.add_argument('--user', default='warden')
ap.add_argument('--out', default='.')
ap.add_argument('--phone', action='store_true')
ap.add_argument('--dark', action='store_true')
ap.add_argument('--full', action='store_true', help='full-page screenshots')
ap.add_argument('--element', help='screenshot only the first element matching this CSS selector (e.g. .navbar)')
ap.add_argument('--base', default='http://127.0.0.1:8000')
a = ap.parse_args()
out = Path(a.out)
out.mkdir(parents=True, exist_ok=True)
suffix = ('-m' if a.phone else '') + ('-dark' if a.dark else '')
bad = False
with sync_playwright() as p:
    # Claude Code on the web: its preinstalled Chrome (Playwright's own browsers can't be downloaded there).
    browser = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
    opts = (
        dict(viewport={'width': 390, 'height': 844}, is_mobile=True, has_touch=True, device_scale_factor=2)
        if a.phone
        else dict(viewport={'width': 1280, 'height': 900})
    )
    ctx = browser.new_context(color_scheme='dark' if a.dark else 'light', **opts)
    if a.dark:  # The site's own switch: localStorage darkMode -> body.dark-mode (base.html).
        ctx.add_init_script("localStorage.setItem('darkMode', 'true')")
    page = ctx.new_page()
    problems = []
    # flask run (werkzeug) cannot upgrade Socket.IO to a WebSocket; it falls back to polling. Not a bug.
    noise = ('socket.io/?EIO', 'Invalid frame header')
    page.on(
        'console',
        lambda m: (
            problems.append(f'console: {m.text[:200]}')
            if m.type == 'error' and not any(n in m.text for n in noise)
            else None
        ),
    )
    page.on('pageerror', lambda e: problems.append(f'js error: {str(e)[:200]}'))
    page.on('requestfailed', lambda r: problems.append(f'failed: {r.url[:120]}'))
    if a.user:
        page.goto(a.base + '/login')
        page.fill('input[name="email"]', f'{a.user}@example.com')
        page.fill('input[name="password"]', 'password')
        page.click('form [type="submit"]')
        page.wait_for_load_state('networkidle')
        if '/login' in page.url:
            sys.exit(f'login as {a.user} failed (is the dev site seeded? devsite.sh reset)')
    for path in a.paths:
        problems.clear()
        resp = page.goto(a.base + path)
        page.wait_for_load_state('networkidle')
        page.wait_for_timeout(300)
        wide = page.evaluate('document.documentElement.scrollWidth - window.innerWidth')
        if wide > 1:
            problems.append(f'overflow: page is {wide}px wider than the viewport')
        if resp and resp.status >= 400:
            problems.append(f'HTTP {resp.status}')
        slug = re.sub(r'[^a-z0-9]+', '-', path.lower()).strip('-') or 'home'
        file = out / f'{slug}{suffix}.png'
        if a.element:
            page.locator(a.element).first.screenshot(path=str(file))
        else:
            page.screenshot(path=str(file), full_page=a.full)
        bad |= bool(problems)
        print(f'{"FAIL" if problems else "ok  "} {path} -> {file}')
        for pr in problems:
            print('     ', pr)
    browser.close()
sys.exit(1 if bad else 0)
