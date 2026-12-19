"""Measure page loads (Chrome via Playwright; CDN hosts answered from local npm copies in ./cdn/node_modules): requests (first-party vs CDN), transferred bytes, timings. Cold and warm visits.

python measure.py --base http://127.0.0.1:8100 [--user warden] [--json out.json] PATH ...
"""
import argparse
import json
import os
import sys
from collections import defaultdict
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ap = argparse.ArgumentParser()
ap.add_argument('paths', nargs='+')
ap.add_argument('--user', default='warden')
ap.add_argument('--base', default='http://127.0.0.1:8100')
ap.add_argument('--json')
ap.add_argument('--runs', type=int, default=3)
ap.add_argument('--rtt', type=int, default=0, help='emulated round-trip latency in ms (0: none)')
ap.add_argument('--mbps', type=float, default=20)
a = ap.parse_args()
first_host = urlparse(a.base).netloc

results = {}
NM = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'cdn/node_modules')
CDN = {
    'https://unpkg.com/htmx.org@2.0.3': 'htmx.org/dist/htmx.min.js',
    'https://cdn.jsdelivr.net/npm/alpinejs@3.17.4/dist/module.esm.js': 'alpinejs/dist/module.esm.js',
    'https://cdnjs.cloudflare.com/ajax/libs/socket.io/4.0.1/socket.io.js': 'socket.io-client/dist/socket.io.js',
    'https://cdn.jsdelivr.net/npm/sweetalert2@11': 'sweetalert2/dist/sweetalert2.all.min.js',
    'https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.2/css/all.min.css': '@fortawesome/fontawesome-free/css/all.min.css',
    'https://cdnjs.cloudflare.com/ajax/libs/github-fork-ribbon-css/0.2.3/gh-fork-ribbon.min.css': 'github-fork-ribbon-css/gh-fork-ribbon.css',
}
TYPES = {'.js': 'text/javascript', '.css': 'text/css', '.woff2': 'font/woff2', '.ttf': 'font/ttf'}


def cdn_fulfill_data(url):
    rel = CDN.get(url)
    if rel is None and '/font-awesome/6.4.2/webfonts/' in url:
        rel = '@fortawesome/fontawesome-free/webfonts/' + url.rsplit('/', 1)[1]
    if rel is None:
        return None
    path = os.path.join(NM, rel)
    ext = os.path.splitext(path)[1] if not url.endswith('sweetalert2@11') else '.js'
    return path, TYPES.get(ext, 'text/javascript')


import base64


def cdp_fulfill(session, ev):
    found = cdn_fulfill_data(ev['request']['url'])
    if found is None:
        session.send('Fetch.failRequest', {'requestId': ev['requestId'], 'errorReason': 'BlockedByClient'})
        return
    path, ctype = found
    with open(path, 'rb') as f:
        body = base64.b64encode(f.read()).decode()
    session.send('Fetch.fulfillRequest', {'requestId': ev['requestId'], 'responseCode': 200, 'body': body,
                 'responseHeaders': [{'name': 'content-type', 'value': ctype},
                                     {'name': 'access-control-allow-origin', 'value': '*'},
                                     {'name': 'cache-control', 'value': 'public, max-age=31536000'}]})


def login(page):
    page.goto(a.base + '/login')
    page.fill('input[name="email"]', f'{a.user}@example.com')
    page.fill('input[name="password"]', 'password')
    page.click('form [type="submit"]')
    page.wait_for_load_state('networkidle')
    if '/login' in page.url:
        sys.exit('login failed')


def visit(page, path):
    reqs = []
    failed = []

    def on_finished(r):
        try:
            s = r.sizes()
        except Exception:
            s = {'responseBodySize': 0, 'responseHeadersSize': 0}
        resp = r.response()
        reqs.append({
            'url': r.url, 'type': r.resource_type, 'host': urlparse(r.url).netloc,
            'status': resp.status if resp else 0,
            'body': s.get('responseBodySize', 0), 'headers': s.get('responseHeadersSize', 0),
            'cached': bool(resp and resp.from_service_worker) ,
        })

    page.on('requestfinished', on_finished)
    page.on('requestfailed', lambda r: failed.append(r.url))
    page.goto(a.base + path, wait_until='load')
    try:
        page.wait_for_load_state('networkidle', timeout=8000)
    except Exception:
        pass
    timing = page.evaluate("""() => {
        const n = performance.getEntriesByType('navigation')[0];
        const fcp = performance.getEntriesByName('first-contentful-paint')[0];
        return {ttfb: n.responseStart - n.startTime, dcl: n.domContentLoadedEventEnd - n.startTime,
                load: n.loadEventEnd - n.startTime, fcp: fcp ? fcp.startTime : null,
                html_bytes: n.transferSize, html_decoded: n.decodedBodySize,
                modules: document.querySelectorAll('script[type=module]').length,
                scripts: document.scripts.length}
    }""")
    res = page.evaluate("""() => performance.getEntriesByType('resource').map(r => ({
        url: r.name, transfer: r.transferSize, decoded: r.decodedBodySize, dur: r.duration}))""")
    page.remove_listener('requestfinished', on_finished)
    by_host = defaultdict(lambda: {'n': 0, 'body': 0})
    for r in reqs:
        h = 'first-party' if r['host'] == first_host else r['host']
        by_host[h]['n'] += 1
        by_host[h]['body'] += r['body']
    fp = [r for r in res if urlparse(r['url']).netloc == first_host]
    return {
        'timing': timing,
        'requests_total': len(reqs),
        'by_host': dict(by_host),
        'failed': failed,
        'first_party_resources': len(fp),
        'first_party_transfer': sum(r['transfer'] for r in fp),
        'first_party_decoded': sum(r['decoded'] for r in fp),
        'first_party_revalidated': sum(1 for r in fp if 0 < r['transfer'] < 600),
        'first_party_from_cache': sum(1 for r in fp if r['transfer'] == 0),
        'fp_js': sum(1 for r in fp if r['url'].split('?')[0].endswith(('.js', '.mjs'))),
    }


with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=os.environ.get('CHROME_PATH') or None)
    for path in a.paths:
        runs = []
        for _ in range(a.runs):
            ctx = browser.new_context(viewport={'width': 1280, 'height': 900}, ignore_https_errors=True)
            page = ctx.new_page()
            # CDN hosts answered from local npm copies through CDP Fetch (Playwright's route() would turn the
            # HTTP cache off, and warm visits need it).
            fetch = ctx.new_cdp_session(page)
            fetch.on('Fetch.requestPaused', lambda ev, fetch=fetch: cdp_fulfill(fetch, ev))
            fetch.send('Fetch.enable', {'patterns': [{'urlPattern': f'https://{h}/*'} for h in
                       ('unpkg.com', 'cdn.jsdelivr.net', 'cdnjs.cloudflare.com', 'cairnrpg.com', 'esm.sh')]})
            if a.user:
                login(page)
                # login loaded the base page: clear the cache so the first visit is cold
                cdp = ctx.new_cdp_session(page)
                cdp.send('Network.clearBrowserCache')
            if a.rtt:
                cdp = ctx.new_cdp_session(page)
                cdp.send('Network.enable')
                bps = a.mbps * 1e6 / 8
                cdp.send('Network.emulateNetworkConditions', {'offline': False, 'latency': a.rtt,
                         'downloadThroughput': bps, 'uploadThroughput': bps / 4})
            cold = visit(page, path)
            errs = page.evaluate('window.__errs || []')
            warm = visit(page, path)
            runs.append({'cold': cold, 'warm': warm})
            ctx.close()
        results[path] = runs
        c = runs[-1]['cold']
        w = runs[-1]['warm']
        med = lambda k, phase: sorted(r[phase]['timing'][k] for r in runs)[len(runs) // 2]
        print(f"{path}")
        print(f"  cold: reqs={c['requests_total']} fp_res={c['first_party_resources']} (js {c['fp_js']}) "
              f"fp_transfer={c['first_party_transfer']/1024:.0f}KB decoded={c['first_party_decoded']/1024:.0f}KB "
              f"html={c['timing']['html_bytes']/1024:.1f}KB ttfb={med('ttfb','cold'):.0f} dcl={med('dcl','cold'):.0f} load={med('load','cold'):.0f}ms")
        print(f"  warm: reqs={w['requests_total']} fp_revalidated={w['first_party_revalidated']} from_cache={w['first_party_from_cache']} "
              f"fp_transfer={w['first_party_transfer']/1024:.0f}KB dcl={med('dcl','warm'):.0f} load={med('load','warm'):.0f}ms")
        print(f"  hosts: {json.dumps({k: v['n'] for k, v in c['by_host'].items()})}  failed={len(c['failed'])}")
        for f in sorted(set(urlparse(u).netloc for u in c['failed'])):
            print(f"    failed host: {f}")
    browser.close()

if a.json:
    with open(a.json, 'w') as f:
        json.dump(results, f, indent=1)
